"""Skill-level experiment for the task group -> skill map (plan: reports/integration/skill_level_plan.md, committed
before this run). Report only: nothing in the serving DB, the API or the display rules changes. Free, local, no API.

  python scripts/skill_level_experiment.py --coverage   # mapping coverage only (an input fact, used by the plan)
  python scripts/skill_level_experiment.py              # -> reports/integration/skill_level_results.json

Levels: (a) individual skills (current); (b) the vendor-family tools layer (tool skills -> their vendor family);
(c) the ESCO skill hierarchy at level 3 (skill -> nearest ESCO skill group -> its level-3 group). A skill with no
mapping at a level stays as itself. The link rule is unchanged for all three (support >= 5, lift > 1, stable in >= 90%
of 200 bootstraps, role-level first): scripts/map_stability.py's code runs on mentions and links whose skill IDs are
replaced by the level's unit IDs.
"""
from __future__ import annotations

import collections
import json
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
import map_followups as MF  # noqa: E402
import map_stability as MS  # noqa: E402
import task_taxonomy_slice as S  # noqa: E402
from app import rules  # noqa: E402

OUT = ROOT / "reports/integration"
SERVING = ROOT / "data/serving/serving_v1.sqlite"
TOOLS = S.RUN / "sprint4_er_final"                       # tool layer v2 (scripts/tool_layer_v2.py), read only
ESCO = S.MAIN / "data/reference/esco_lochan"              # ESCO v1.2 CSVs (skills hierarchy + broader relations)
ESCO_LEVEL = 3                                            # chosen in the plan, from coverage only
VENDOR = "Tools: vendor family"
COVERAGE_MAX_DROP = 0.10
DEMO_ROLES = ["systems / network admin", "paralegal / legal assistant", "data scientist"]


# ------------------------------------------------------------------ unit maps
def esco_tree():
    h = pd.read_csv(ESCO / "skillsHierarchy_en.csv", dtype=str, keep_default_na=False)
    lvl, anc, label = {}, {}, {}
    for r in h.itertuples(index=False):
        uris, terms = [r[0], r[2], r[4], r[6]], [r[1], r[3], r[5], r[7]]
        d = max(i for i, u in enumerate(uris) if u)
        lvl[uris[d]], anc[uris[d]], label[uris[d]] = d, uris[:d + 1], terms[d]
    up = collections.defaultdict(list)
    br = pd.read_csv(ESCO / "broaderRelationsSkillPillar_en.csv", dtype=str, keep_default_na=False)
    for r in br.itertuples(index=False):
        up[r.conceptUri].append(r.broaderUri)
    return lvl, anc, label, up


def nearest_group(u, lvl, up):
    """Breadth-first up the broader relations; at the first distance that reaches a skill group, the deepest one."""
    seen, frontier = {u}, [u]
    while frontier:
        hits = sorted(x for x in frontier if x in lvl and x != u)
        if hits:
            return max(hits, key=lambda g: (lvl[g], g))
        nxt = []
        for x in frontier:
            for b in sorted(up.get(x, [])):
                if b not in seen:
                    seen.add(b)
                    nxt.append(b)
        frontier = nxt
    return None


def unit_maps(m_all):
    """skill_id -> unit ID for levels b and c (unmapped skills absent: they stay themselves), plus unit names."""
    sk = m_all.drop_duplicates("skill_id").set_index("skill_id")
    mem = pd.read_csv(TOOLS / "skill_membership.csv", keep_default_na=False)
    vf = mem[mem.L2 == VENDOR].drop_duplicates("skill_key").set_index("skill_key").topic_id
    tn = pd.read_csv(TOOLS / "topic_names.csv", keep_default_na=False).set_index("topic_id").name
    b = {s: f"VF:{vf[c]}" for s, c in sk.canonical.items() if c in vf.index}
    lvl, anc, label, up = esco_tree()
    c = {}
    for s, u in sk.esco_id.items():
        g = nearest_group(u, lvl, up) if u else None
        if g and lvl[g] >= ESCO_LEVEL:
            c[s] = "E3:" + anc[g][ESCO_LEVEL]
    names = dict(sk.skill_name)
    names.update({f"VF:{t}": f"{tn.get(t, t)} (vendor family)" for t in set(vf)})
    names.update({"E3:" + g: f"{label[g]} (ESCO group)" for g in lvl if lvl[g] == ESCO_LEVEL})
    return {"a": {}, "b": b, "c": c}, names


def coverage(m_all, maps) -> dict:
    n = m_all.skill_id.nunique()
    return {k: {"skills": n, "mapped": len(v), "mapped_share": round(len(v) / n, 4), "units": len(set(v.values()))}
            for k, v in maps.items() if k != "a"}


# ------------------------------------------------------------------ one level
def remap(df, umap, keys):
    if not umap:
        return df
    d = df.assign(skill_id=df.skill_id.map(lambda s: umap.get(s, s)))
    return d.drop_duplicates(keys).reset_index(drop=True)


def full_lists(full, posts, m):
    """Uncapped combined lists (what the role page would show) per role group and IWA group, full data."""
    out = {}
    for rg, d in posts.groupby("role_group"):
        rp = set(d.posting_id)
        counts = m[m.posting_id.isin(rp)].drop_duplicates(["posting_id", "skill_id"]).skill_id.value_counts().to_dict()
        role = full[rg]["_role_shown"]
        groups = sorted(set(role.iwa_id) | set(full["_cross_shown"].iwa_id))
        comb = rules.needed_for_tasks(role, full["_cross_shown"], counts, groups, MS.MIN_ROLE_POSTINGS)
        out[rg] = {g: list(x.skill_id) for g, x in comb.groupby("iwa_id", sort=True)}
    return out


def evaluate(umap, posts, tk, lk, m, disp, pairs, log):
    t0 = time.time()
    m2 = remap(m, umap, ["posting_id", "skill_id"])
    lk2 = remap(lk, umap, ["posting_id", "task_id", "skill_id", "link_type"])
    pids = sorted(posts.posting_id)
    full = MS.build(pids, posts, tk, lk2, m2)
    runs = []
    for i in range(MS.N_RESAMPLES):
        rng = np.random.default_rng(MS.SEED0 + i)
        runs.append(MS.build(sorted(rng.choice(pids, size=int(round(MS.FRACTION * len(pids))), replace=False)),
                             posts, tk, lk2, m2))
    units = []
    for rg in sorted(posts.role_group.unique()):
        for g, top in full[rg]["a"].items():
            js = [MS.jac(top, r[rg]["a"].get(g, []) if rg in r else []) for r in runs]
            units.append({"role_group": rg, "iwa_id": g, "mean_jaccard": float(np.mean(js)), "displayed": (rg, g) in disp})
    u = pd.DataFrame(units)
    fl = full_lists(full, posts, m2)
    n_links = [len(fl.get(rg, {}).get(g, [])) for rg, g in sorted(disp)]
    js = []
    for p in pairs:
        side = [set(fl.get(p["role_group"], {}).get(t, [])) | {umap.get(s, s) for s in p["common"]} for t in (p["ta"], p["tb"])]
        js.append(MS.jac(*side))
    log(f"level built and scored in {round(time.time() - t0)} s")
    return {"median_top5_jaccard_all_groups": round(float(u.mean_jaccard.median()), 4), "units_all": len(u),
            "median_top5_jaccard_displayed": round(float(u.mean_jaccard[u.displayed].median()), 4),
            "units_displayed_with_list": int(u.displayed.sum()),
            "displayed_groups": len(disp), "displayed_groups_with_link": int(sum(n > 0 for n in n_links)),
            "median_links_per_displayed_group": float(np.median(n_links)),
            "paraphrase_skill_jaccard": round(float(np.mean(js)), 4), "paraphrase_pairs": len(js)}, full


# ------------------------------------------------------------------ inputs shared by all levels
def paraphrase_pairs():
    """The 200 duty pairs of scripts/serving_checks.py with each side's top-1 IWA group and common_for_role skills
    (from the API, unchanged); the needed list is rebuilt per level."""
    import serving_checks as SC
    c = SC.client()
    pairs, _ = SC.duty_pairs()
    out = []
    for p in pairs:
        rid = SC.role_id(p["role_group"])
        t = [c.post("/tasks/match", json={"text": p[k], "role_id": rid}).json()["data"][0]["iwa_id"] for k in "ab"]
        com = set()
        for g in t:
            d = c.post("/requirements/suggest", json={"role_id": rid, "iwa_ids": [g]}).json()["data"]
            com |= {x["skill_id"] for x in d["common_for_role"]}
        out.append({"role_group": p["role_group"], "ta": t[0], "tb": t[1], "common": sorted(com)})
    return out


def displayed_set():
    con = sqlite3.connect(SERVING)
    cfg = json.loads(dict(con.execute("select key, value from settings").fetchall())["config"])
    f = MF.displayed_flags(con, cfg)
    con.close()
    return {(r.role_group, r.iwa_id) for r in f.itertuples() if r.displayed}, f


def examples(fulls, flags, names):
    """Per demo role: its most common displayed group with a level-(a) list; top 5 at each level."""
    con = sqlite3.connect(SERVING)
    iwa = dict(con.execute("select iwa_id, iwa from iwas").fetchall())
    con.close()
    out = {k: [] for k in fulls}
    for rg in DEMO_ROLES:
        f = flags[(flags.role_group == rg) & flags.displayed].sort_values("list_rank")
        g = next((x for x in f.iwa_id if fulls["a"][rg]["a"].get(x)), None)
        if g is None:
            continue
        for k, full in fulls.items():
            out[k].append({"role": rg, "task_group": iwa.get(g, g),
                           "top5": [names.get(s, s) for s in full[rg]["a"].get(g, [])]})
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    log = lambda s: print(f"[{round(time.time() - t0)} s] {s}", flush=True)  # noqa: E731
    posts, tk, lk, m_all = MS.load()
    maps, names = unit_maps(m_all)
    cov = coverage(m_all, maps)
    if "--coverage" in sys.argv:
        print(json.dumps(cov, indent=1))
        return
    m = m_all[["posting_id", "skill_id"]]
    disp, flags = displayed_set()
    pairs = paraphrase_pairs()
    log(f"{len(pairs)} paraphrase pairs ready")
    res, fulls = {}, {}
    for k in "abc":
        res[k], fulls[k] = evaluate(maps[k], posts, tk, lk, m, disp, pairs, log)
        log(f"level {k}: {res[k]}")
    base = res["a"]["displayed_groups_with_link"]
    for k in "abc":
        res[k]["coverage_drop_vs_a"] = round(1 - res[k]["displayed_groups_with_link"] / base, 4) if base else None
        res[k]["eligible"] = res[k]["coverage_drop_vs_a"] <= COVERAGE_MAX_DROP
    elig = [k for k in "abc" if res[k]["eligible"]]
    best = max(elig, key=lambda k: (res[k]["median_top5_jaccard_displayed"], k == "a"))  # tie: keep (a)
    prev = json.loads((OUT / "map_stability.json").read_text(encoding="utf-8"))["a_combined_role_page"]["median"]
    M = {"plan": "reports/integration/skill_level_plan.md (committed before this run)", "report_only": True,
         "levels": {"a": "individual skills (current)", "b": "vendor-family tools layer",
                    "c": f"ESCO skill hierarchy, level {ESCO_LEVEL}"},
         "mapping_coverage": cov, "results": res,
         "decision_rule": "highest median top-5 Jaccard on displayed groups, provided displayed groups with >= 1 link "
                          f"drop by no more than {int(COVERAGE_MAX_DROP * 100)}% against (a); tie keeps (a)",
         "winner": best,
         "sanity": {"a_all_groups_vs_map_stability_json": [res["a"]["median_top5_jaccard_all_groups"], prev],
                    "a_equal": res["a"]["median_top5_jaccard_all_groups"] == prev},
         "examples_demo_roles": examples(fulls, flags, names), "seconds": round(time.time() - t0)}
    (OUT / "skill_level_results.json").write_text(json.dumps(M, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in M.items() if k != "examples_demo_roles"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
