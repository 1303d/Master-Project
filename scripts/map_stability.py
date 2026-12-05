"""Task group -> skill map: stability under resampling (plan: reports/integration/map_eval_plan.md, section 1).
Free, local, no API. The link rule and thresholds are used unchanged.

  python scripts/map_stability.py   # -> reports/integration/map_stability.json, map_stability_skills.csv

20 subsamples (80% of the 1,988 open postings, without replacement, seeds 20261210 + i); in each, the role-level and
cross-role links are rebuilt with the serving code; per role group x IWA group, Jaccard of the top-5 skills vs the
full-data links, for (a) the combined role-page list, (b) role-level only, (c) cross-role only.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
import task_taxonomy_slice as S  # noqa: E402
from app import rules  # noqa: E402
from task_taxonomy import full_v1 as FV, role_links as RL, task_skill as TS  # noqa: E402

DATA = ROOT / "data/processed/tasks_v1"
OUT = ROOT / "reports/integration"
N_RESAMPLES, FRACTION, SEED0, TOP, BAR = 20, 0.80, 20261210, 5, 0.70
MIN_ROLE_POSTINGS = 3          # config/serving_v1.yaml cross_role_min_role_postings (unchanged)
COLS = ["iwa_id", "skill_id", "support", "lift"]


def load():
    posts = pd.read_csv(DATA / "postings.csv", keep_default_na=False)
    tg = pd.read_csv(DATA / "task_groups.csv", keep_default_na=False)
    lk = pd.read_csv(DATA / "task_skill_links.csv", keep_default_na=False, dtype={"skill_id": str})
    m_all = S.skill_mentions(set(posts.posting_id))
    m_all["skill_id"] = m_all.skill_id.astype(str)
    tk = tg[["task_statement_id", "posting_id", "task_group"]].rename(
        columns={"task_statement_id": "task_id", "task_group": "group_id"})
    tk = tk[tk.group_id != ""]
    lk = lk[lk.task_id.isin(tk.task_id)][["posting_id", "task_id", "skill_id", "link_type"]]
    return posts, tk, lk, m_all


def shown_only(st: pd.DataFrame) -> pd.DataFrame:
    st = st[st.shown == True].rename(columns={"group_id": "iwa_id"}).copy()  # noqa: E712
    st["lift"] = st.lift.astype(float)
    st["support"] = st.support.astype(int)
    return st[COLS]


def build(pids, posts, tk, lk, m) -> dict:
    """Links for one posting set, per role group: combined (role page), role-level only, cross-role only, top-5 each."""
    ids = set(pids)
    tk_, lk_, m_ = tk[tk.posting_id.isin(ids)], lk[lk.posting_id.isin(ids)], m[m.posting_id.isin(ids)]
    cross = FV.pair_stats_fast(lk_, tk_, m_[["posting_id", "skill_id"]], TS.MIN_SUPPORT, TS.STABLE_RESAMPLES,
                               TS.STABLE_SEED, TS.STABLE_SHARE)
    num = cross.lift != FV.PENDING
    cross["shown"] = num & (pd.to_numeric(cross.lift.where(num), errors="coerce") > 1) & (cross.stable == True)  # noqa
    cross = shown_only(cross)
    out = {}
    for rg, d in posts[posts.posting_id.isin(ids)].groupby("role_group"):
        rp = sorted(d.posting_id)
        role = shown_only(RL.stats_for(rp, lk_, tk_, m_[["posting_id", "skill_id"]]))
        counts = m_[m_.posting_id.isin(rp)].drop_duplicates(["posting_id", "skill_id"]).skill_id.value_counts().to_dict()
        groups = sorted(set(role.iwa_id) | set(cross.iwa_id))
        comb = rules.needed_for_tasks(role, cross, counts, groups, MIN_ROLE_POSTINGS)
        cr = cross[pd.to_numeric(cross.skill_id.map(counts), errors="coerce").fillna(0).to_numpy() >= MIN_ROLE_POSTINGS]
        key = ["iwa_id", "support", "lift", "skill_id"]
        asc = [True, False, False, True]
        out[rg] = {
            "a": {g: list(x.skill_id.head(TOP)) for g, x in comb.groupby("iwa_id", sort=True)},
            "a_scope": {g: list(x.link_scope.head(TOP)) for g, x in comb.groupby("iwa_id", sort=True)},
            "b": {g: list(x.skill_id.head(TOP)) for g, x in role.sort_values(key, ascending=asc).groupby("iwa_id")},
            "c": {g: list(x.skill_id.head(TOP)) for g, x in cr.sort_values(key, ascending=asc).groupby("iwa_id")},
            "_role_shown": role, "_group_postings": tk_[tk_.posting_id.isin(rp)].groupby("group_id").posting_id.nunique()}
    out["_cross_shown"] = cross
    return out


def jac(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 1.0


def sanity(full, posts):
    """Full-data rebuild vs the serving DB (role level, seniority all) and group_skill_stats.csv (cross-role)."""
    c = sqlite3.connect(ROOT / "data/serving/serving_v1.sqlite")
    sv = pd.read_sql("select role_group, iwa_id, skill_id from role_group_skill_stats where seniority = 'all' and "
                     "shown in (1, '1', 'True')", c)
    c.close()
    mine = pd.concat([full[r]["_role_shown"].assign(role_group=r) for r in posts.role_group.unique()])
    a = set(zip(sv.role_group, sv.iwa_id, sv.skill_id))
    b = set(zip(mine.role_group, mine.iwa_id, mine.skill_id))
    g = pd.read_csv(DATA / "group_skill_stats.csv", keep_default_na=False, dtype={"skill_id": str})
    gs = set(zip(g.task_group[g.shown.astype(str) == "True"], g.skill_id[g.shown.astype(str) == "True"]))
    cs = set(zip(full["_cross_shown"].iwa_id, full["_cross_shown"].skill_id))
    return {"role_level_pairs_serving": len(a), "role_level_pairs_rebuilt": len(b), "role_level_equal": a == b,
            "cross_role_pairs_file": len(gs), "cross_role_pairs_rebuilt": len(cs), "cross_role_equal": gs == cs}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    posts, tk, lk, m_all = load()
    m = m_all[["posting_id", "skill_id"]]
    pids = sorted(posts.posting_id)
    full = build(pids, posts, tk, lk, m)
    print("full built", round(time.time() - t0), "s", flush=True)
    runs = []
    for i in range(N_RESAMPLES):
        rng = np.random.default_rng(SEED0 + i)
        sub = sorted(rng.choice(pids, size=int(round(FRACTION * len(pids))), replace=False))
        runs.append(build(sub, posts, tk, lk, m))
        print("resample", i, round(time.time() - t0), "s", flush=True)

    con = sqlite3.connect(ROOT / "data/serving/serving_v1.sqlite")
    iwa = dict(con.execute("select iwa_id, iwa from iwas").fetchall())
    con.close()
    sname = m_all.drop_duplicates("skill_id").set_index("skill_id").skill_name
    roles = sorted(posts.role_group.unique())
    units, skill_rows = {k: [] for k in "abc"}, []
    for rg in roles:
        for k in "abc":
            for g, top in full[rg][k].items():
                js = [jac(top, r[rg][k].get(g, []) if rg in r else []) for r in runs]
                units[k].append({"role_group": rg, "iwa_id": g, "iwa": iwa.get(g, g), "mean_jaccard": float(np.mean(js)),
                                 "group_postings": int(full[rg]["_group_postings"].get(g, 0)),
                                 "full_top5": [sname.get(s, s) for s in top]})
                if k == "a":
                    for rank, (s, scope) in enumerate(zip(top, full[rg]["a_scope"][g]), 1):
                        stay = np.mean([s in (r[rg]["a"].get(g, []) if rg in r else []) for r in runs])
                        skill_rows.append({"role_group": rg, "iwa_id": g, "iwa": iwa.get(g, g), "rank": rank,
                                           "skill_id": s, "skill_name": sname.get(s, s), "link_scope": scope,
                                           "stays_in_top5_share": round(float(stay), 4)})

    def summ(k):
        v = np.array([u["mean_jaccard"] for u in units[k]])
        return {"units": len(v), "median": round(float(np.median(v)), 4) if len(v) else None,
                "mean": round(float(v.mean()), 4) if len(v) else None,
                "p25": round(float(np.percentile(v, 25)), 4) if len(v) else None,
                "share_units_ge_0_70": round(float((v >= BAR).mean()), 4) if len(v) else None,
                "pass": bool(len(v) and np.median(v) >= BAR)}

    per_role = {rg: round(float(np.median([u["mean_jaccard"] for u in units["a"] if u["role_group"] == rg])), 4)
                for rg in roles if any(u["role_group"] == rg for u in units["a"])}
    least = sorted(units["a"], key=lambda u: (u["mean_jaccard"], u["group_postings"], u["role_group"], u["iwa_id"]))[:10]
    sk = pd.DataFrame(skill_rows)
    sk.to_csv(OUT / "map_stability_skills.csv", index=False)
    pd.concat([pd.DataFrame(units[k]).assign(list={"a": "combined", "b": "role_level", "c": "cross_role"}[k])
               for k in "abc"], ignore_index=True).assign(
        mean_jaccard=lambda d: d.mean_jaccard.round(4), full_top5=lambda d: d.full_top5.str.join("; ")).to_csv(
        OUT / "map_stability_units.csv", index=False)       # per unit, for reporting (added 2026-12-05)
    M = {"plan": "reports/integration/map_eval_plan.md (committed before this run)",
         "resamples": N_RESAMPLES, "fraction": FRACTION, "seeds": f"{SEED0}..{SEED0 + N_RESAMPLES - 1}",
         "postings": len(pids), "top": TOP, "bar_median_jaccard": BAR,
         "sanity_full_rebuild_vs_serving": sanity(full, posts),
         "b_role_level": summ("b"), "c_cross_role": summ("c"), "a_combined_role_page": summ("a"),
         "a_per_role_median": per_role,
         "least_stable_10_combined": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in u.items()}
                                      for u in least],
         "skill_stays_in_top5": {"skills": len(sk), "median_share": round(float(sk.stays_in_top5_share.median()), 4),
                                 "share_ge_0_80": round(float((sk.stays_in_top5_share >= 0.8).mean()), 4),
                                 "share_le_0_50": round(float((sk.stays_in_top5_share <= 0.5).mean()), 4),
                                 "by_scope_median": sk.groupby("link_scope").stays_in_top5_share.median().round(4).to_dict(),
                                 "by_rank_median": sk.groupby("rank").stays_in_top5_share.median().round(4)
                                 .rename(index=str).to_dict()},
         "seconds": round(time.time() - t0)}
    (OUT / "map_stability.json").write_text(json.dumps(M, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in M.items() if k != "least_stable_10_combined"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
