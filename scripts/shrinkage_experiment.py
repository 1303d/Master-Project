"""Shrinkage experiment for task group -> skill links (plan: reports/integration/shrinkage_plan.md, committed before
this run). Report only: the serving DB, the API and the link rule in use do not change. Free, local, no API.

  python scripts/shrinkage_experiment.py     # -> reports/integration/shrinkage_results.json

Variants: (a) lift (current), (b) hyper-lift (Hahsler & Hornik, delta 0.99), (c) Gamma-Poisson shrinker EB05
(DuMouchel & Pregibon). Only the score inside task_taxonomy.full_v1.pair_stats_fast changes (it serves both the
role-level and the cross-role code), plus the ranking key for (c); shown = support >= 5, score > 1, stable (score > 1
in >= 90% of 200 bootstraps). The metrics reuse scripts/map_stability.py and scripts/skill_level_experiment.py.
O*NET check inputs (public, O*NET 31.0 CSVs, put in data/external/onet/31.0/):
  https://www.onetcenter.org/dl_files/database/db_31_0_csv/essential_skills_to_work_activities.csv
  https://www.onetcenter.org/dl_files/database/db_31_0_csv/transferable_skills_to_work_activities.csv
"""
from __future__ import annotations

import json
import math
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, special, stats

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
import map_stability as MS  # noqa: E402
import skill_level_experiment as X  # noqa: E402
import task_taxonomy_slice as S  # noqa: E402
from app import rules  # noqa: E402
from task_taxonomy import full_v1 as FV  # noqa: E402

OUT = ROOT / "reports/integration"
ONET = ROOT / "data/external/onet/31.0"
DELTA = 0.99
START = (0.2, 0.1, 2.0, 4.0, 1 / 3)          # alpha1, beta1, alpha2, beta2, pi (openEBGM defaults)
COVERAGE_MAX_DROP = 0.10
ORIG_PSF, ORIG_NFT = FV.pair_stats_fast, rules.needed_for_tasks


# ------------------------------------------------------------------ scores
def nb_logpmf(N, E, a, b):
    return (special.gammaln(a + N) - special.gammaln(a) - special.gammaln(N + 1)
            + a * np.log(b / (b + E)) + N * np.log(E / (b + E)))


def fit_prior(N, E):
    """Zero-truncated ML fit of the two-gamma mixture prior on pairs with N >= 1."""
    N, E = np.asarray(N, float), np.asarray(E, float)

    def unpack(t):
        return np.exp(t[0]), np.exp(t[1]), np.exp(t[2]), np.exp(t[3]), special.expit(t[4])

    def nll(t):
        a1, b1, a2, b2, p = unpack(t)
        f = p * np.exp(nb_logpmf(N, E, a1, b1)) + (1 - p) * np.exp(nb_logpmf(N, E, a2, b2))
        p0 = p * (b1 / (b1 + E)) ** a1 + (1 - p) * (b2 / (b2 + E)) ** a2
        return -np.sum(np.log(np.maximum(f, 1e-300)) - np.log(np.maximum(1 - p0, 1e-300)))

    a1, b1, a2, b2, p = START
    t0 = np.array([math.log(a1), math.log(b1), math.log(a2), math.log(b2), special.logit(p)])
    r = optimize.minimize(nll, t0, method="L-BFGS-B", bounds=[(-8, 8)] * 4 + [(-8, 8)])
    return unpack(r.x)


def eb05(N, E, prior, q=0.05):
    """5th percentile of the posterior of lambda (mixture of two gammas), by bisection in log space."""
    a1, b1, a2, b2, p = prior
    N, E = np.asarray(N, float), np.asarray(E, float)
    l1, l2 = np.log(p) + nb_logpmf(N, E, a1, b1), np.log(1 - p) + nb_logpmf(N, E, a2, b2)
    w = 1 / (1 + np.exp(np.clip(l2 - l1, -700, 700)))                    # posterior weight of component 1
    cdf = lambda x: w * special.gammainc(a1 + N, x * (b1 + E)) + (1 - w) * special.gammainc(a2 + N, x * (b2 + E))  # noqa
    lo, hi = np.full(N.shape, -12.0), np.full(N.shape, 8.0)
    for _ in range(60):
        mid = (lo + hi) / 2
        below = cdf(np.exp(mid)) < q
        lo, hi = np.where(below, mid, lo), np.where(below, hi, mid)
    return np.exp((lo + hi) / 2)


def score(variant, both, gp, sp, n, prior=None):
    with np.errstate(divide="ignore", invalid="ignore"):
        ok = (gp > 0) & (sp > 0)
        if variant == "a":
            return np.where(ok, (both / gp) / (sp / n), 0.0)
        if variant == "b":
            Q = stats.hypergeom.ppf(DELTA, n, np.minimum(sp, n), np.minimum(gp, n))
            return np.where(ok, np.where(Q > 0, both / np.maximum(Q, 1e-12), np.inf), 0.0)
        E = np.where(ok, gp * sp / n, 1e-9)
        return np.where(ok, eb05(both, E, prior), 0.0)


def make_psf(variant, log):
    """pair_stats_fast with the variant's score in the 'lift' column (same columns, same stable rule)."""
    def psf(links, tasks, mentions, min_support, resamples, seed, stable_share):
        if variant == "a":
            return ORIG_PSF(links, tasks, mentions, min_support, resamples, seed, stable_share)
        ex = links[links.link_type == "explicit"].merge(tasks[["task_id", "group_id"]], on="task_id")
        posts = sorted(set(tasks.posting_id))
        n = len(posts)
        pidx = {p: i for i, p in enumerate(posts)}
        pp = ex[["group_id", "skill_id", "posting_id"]].drop_duplicates()
        sup = pp.groupby(["group_id", "skill_id"]).size().rename("support").reset_index()
        sup = sup.sort_values(["group_id", "skill_id"]).reset_index(drop=True)
        rng = np.random.default_rng(seed)
        draws = [rng.choice(posts, n, replace=True) for _ in range(resamples)] if n else []
        big = sup[sup.support >= min_support].reset_index(drop=True)
        sup["lift"], sup["stable"] = FV.PENDING, FV.PENDING
        prior = None
        if variant == "c" and len(sup):
            ng = tasks[tasks.posting_id.isin(pidx)].groupby("group_id").posting_id.nunique()
            ns = mentions[mentions.posting_id.isin(pidx)].drop_duplicates(["posting_id", "skill_id"]).skill_id.value_counts()
            E = sup.group_id.map(ng).to_numpy(float) * sup.skill_id.map(ns).fillna(0).to_numpy(float) / n
            keep = E > 0
            prior = fit_prior(sup.support.to_numpy(float)[keep], E[keep])
        if len(big):
            W = np.stack([np.bincount([pidx[p] for p in d], minlength=n) for d in draws] + [np.ones(n)])
            groups, skills = sorted(set(big.group_id)), sorted(set(big.skill_id))
            G = FV._indicator(pidx, tasks, "group_id", groups)
            Sm = FV._indicator(pidx, mentions, "skill_id", skills)
            key = big.group_id + "\x00" + big.skill_id.astype(str)
            P = FV._indicator(pidx, pp.assign(_key=pp.group_id + "\x00" + pp.skill_id.astype(str)), "_key", list(key))
            gp = (G.T @ W.T).T[:, big.group_id.map({g: i for i, g in enumerate(groups)})]
            sp = (Sm.T @ W.T).T[:, big.skill_id.map({s: i for i, s in enumerate(skills)})]
            both = np.asarray((P.T @ W.T).T)
            sc = score(variant, both, np.asarray(gp), np.asarray(sp), n, prior)
            m = sup.support >= min_support
            sup.loc[m, "lift"] = list(np.round(sc[-1], 4))
            sup.loc[m, "stable"] = list((sc[:-1] > 1).mean(axis=0) >= stable_share)
        return sup[["group_id", "skill_id", "support", "lift", "stable"]]
    return psf


def nft_by_score(role_links, cross_links, role_counts, iwa_ids, min_role_postings):
    """rules.needed_for_tasks with the (c) ranking: score (desc), then support (desc). Same filters."""
    out = ORIG_NFT(role_links, cross_links, role_counts, iwa_ids, min_role_postings)
    if out.empty:
        return out
    out["_s"] = (out.link_scope != "role").astype(int)
    return out.sort_values(["iwa_id", "_s", "lift", "support", "skill_id"],
                           ascending=[True, True, False, False, True]).drop(columns="_s").reset_index(drop=True)


def use(variant, log):
    FV.pair_stats_fast = make_psf(variant, log)
    rules.needed_for_tasks = nft_by_score if variant == "c" else ORIG_NFT


# ------------------------------------------------------------------ one variant
def evaluate(variant, posts, tk, lk, m, disp, pairs, log):
    t0 = time.time()
    use(variant, log)
    pids = sorted(posts.posting_id)
    full = MS.build(pids, posts, tk, lk, m)
    runs = []
    for i in range(MS.N_RESAMPLES):
        rng = np.random.default_rng(MS.SEED0 + i)
        runs.append(MS.build(sorted(rng.choice(pids, size=int(round(MS.FRACTION * len(pids))), replace=False)),
                             posts, tk, lk, m))
    units = []
    for rg in sorted(posts.role_group.unique()):
        for g, top in full[rg]["a"].items():
            js = [MS.jac(top, r[rg]["a"].get(g, []) if rg in r else []) for r in runs]
            units.append({"role_group": rg, "iwa_id": g, "mean_jaccard": float(np.mean(js)), "displayed": (rg, g) in disp})
    u = pd.DataFrame(units)
    fl = X.full_lists(full, posts, m)
    n_links = [len(fl.get(rg, {}).get(g, [])) for rg, g in sorted(disp)]
    js = []
    for p in pairs:
        a, b = (set(fl.get(p["role_group"], {}).get(t, [])) for t in (p["ta"], p["tb"]))
        if a or b:
            js.append(MS.jac(a, b))
    use("a", log)
    log(f"variant {variant} done in {round(time.time() - t0)} s")
    res = {"median_top5_jaccard_all_groups": round(float(u.mean_jaccard.median()), 4), "units_all": len(u),
           "median_top5_jaccard_displayed": round(float(u.mean_jaccard[u.displayed].median()), 4),
           "displayed_groups": len(disp), "displayed_groups_with_link": int(sum(k > 0 for k in n_links)),
           "median_links_per_displayed_group": float(np.median(n_links)),
           "links_total_full_data": int(sum(len(v) for d in fl.values() for v in d.values())),
           "paraphrase_needed_only_jaccard_dev": round(float(np.mean(js)), 4), "paraphrase_pairs_nonempty": len(js)}
    return res, full, fl


# ------------------------------------------------------------------ O*NET check (substitute, plan section 5)
def onet_check(fl, m_all):
    sl = pd.read_csv(S.SKILL_INPUTS["skill_links_esco"], keep_default_na=False)
    sl = sl[sl.source.isin(["O*NET Essential Skills", "O*NET Transferable Skills"])].drop_duplicates("skill")
    canon = m_all.drop_duplicates("skill_id").set_index("skill_id").canonical
    onet_of = {s: ref for s, c in canon.items() for ref in [dict(zip(sl.skill, sl.ref_id)).get(c)] if ref}
    links = set()
    for f, col in (("essential_skills_to_work_activities.csv", "Essential Skills Element ID"),
                   ("transferable_skills_to_work_activities.csv", "Transferable Skills Element ID")):
        d = pd.read_csv(ONET / f, dtype=str)
        links |= set(zip(d[col], d["Work Activities Element ID"]))
    con = sqlite3.connect(ROOT / "data/serving/serving_v1.sqlite")
    gwa = dict(con.execute("select iwa_id, gwa_id from iwas").fetchall())
    con.close()
    n_all = n_eval = n_hit = 0
    for d in fl.values():
        for g, sk in d.items():
            for s in sk:
                n_all += 1
                if s in onet_of:
                    n_eval += 1
                    n_hit += (onet_of[s], gwa.get(g)) in links
    return {"links": n_all, "evaluable": n_eval, "under_onet": n_hit,
            "share_of_evaluable": round(n_hit / n_eval, 4) if n_eval else None,
            "onet_level": "Essential 2.A.x.x / Transferable 2.B.x.x skills -> GWA 4.A.x.x.x (Skills to Work Activities, "
                          "O*NET 31.0); the Skills-Task Library is not published as a file"}


# ------------------------------------------------------------------ examples
def pair_info(full, rg):
    """(iwa, skill) -> support, score, scope for the shown links of one role (full data)."""
    out = {}
    for x in full["_cross_shown"].itertuples():
        out[(x.iwa_id, x.skill_id)] = (int(x.support), float(x.lift), "all_roles")
    for x in full[rg]["_role_shown"].itertuples():
        out[(x.iwa_id, x.skill_id)] = (int(x.support), float(x.lift), "role")
    return out


def examples(fulls, fls, flags, names):
    con = sqlite3.connect(ROOT / "data/serving/serving_v1.sqlite")
    iwa = dict(con.execute("select iwa_id, iwa from iwas").fetchall())
    con.close()
    out = {k: [] for k in fulls}
    for rg in X.DEMO_ROLES:
        f = flags[(flags.role_group == rg) & flags.displayed].sort_values("list_rank")
        g = next((x for x in f.iwa_id if fls["a"][rg].get(x)), None)
        base = fls["a"][rg][g][:5]
        info_a = pair_info(fulls["a"], rg)
        for k in fulls:
            top = fls[k][rg].get(g, [])[:5]
            info = pair_info(fulls[k], rg)
            fmt = lambda s, i: {"skill": names.get(s, s), "support": i[0], "score": (round(i[1], 3) if math.isfinite(i[1]) else "inf"), "scope": i[2]} if i else {"skill": names.get(s, s)}  # noqa
            entered = [s for s in top if s not in base]
            left = [s for s in base if s not in top]
            why_left = []
            for s in left:
                if (g, s) not in info:
                    why_left.append({**fmt(s, info_a.get((g, s))), "why": "not shown: score <= 1 or unstable in the bootstraps"})
                else:
                    why_left.append({**fmt(s, info[(g, s)]), "why": "still shown, ranked below the top 5"})
            out[k].append({"role": rg, "task_group": iwa.get(g, g), "top5": [fmt(s, info.get((g, s))) for s in top],
                           "entered_top5": [{**fmt(s, info.get((g, s))), "lift_a": round(info_a[(g, s)][1], 3) if (g, s) in info_a else None} for s in entered],
                           "left_top5": why_left})
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    log = lambda s: print(f"[{round(time.time() - t0)} s] {s}", flush=True)  # noqa: E731
    posts, tk, lk, m_all = MS.load()
    m = m_all[["posting_id", "skill_id"]]
    disp, flags = X.displayed_set()
    pairs = X.paraphrase_pairs()
    log(f"{len(pairs)} paraphrase pairs ready")
    names = dict(m_all.drop_duplicates("skill_id").set_index("skill_id").skill_name)
    res, fulls, fls = {}, {}, {}
    for k in "abc":
        res[k], fulls[k], fls[k] = evaluate(k, posts, tk, lk, m, disp, pairs, log)
        res[k]["onet_check"] = onet_check(fls[k], m_all)
        log(f"{k}: {res[k]}")
    base = res["a"]["displayed_groups_with_link"]
    for k in "abc":
        res[k]["coverage_drop_vs_a"] = round(1 - res[k]["displayed_groups_with_link"] / base, 4)
        res[k]["eligible"] = res[k]["coverage_drop_vs_a"] <= COVERAGE_MAX_DROP
    elig = [k for k in "abc" if res[k]["eligible"]]
    best = max(elig, key=lambda k: (res[k]["median_top5_jaccard_displayed"], k == "a"))
    prev = json.loads((OUT / "map_stability.json").read_text(encoding="utf-8"))["a_combined_role_page"]["median"]
    M = {"plan": "reports/integration/shrinkage_plan.md (committed before this run)", "report_only": True,
         "variants": {"a": "lift (current); support then lift", "b": f"hyper-lift, delta {DELTA}; support then score",
                      "c": "Gamma-Poisson shrinker EB05; score then support"},
         "results": res,
         "decision_rule": "highest median top-5 Jaccard on displayed groups, provided displayed groups with >= 1 link drop "
                          "by no more than 10% against (a); tie keeps (a); shipping also needs label-sheet precision (E16)",
         "winner_provisional": best,
         "sanity": {"a_all_groups": [res["a"]["median_top5_jaccard_all_groups"], prev],
                    "a_equal_map_stability": res["a"]["median_top5_jaccard_all_groups"] == prev,
                    "a_paraphrase_needed_only_expected": 0.6067},
         "examples_demo_roles": examples(fulls, fls, flags, names), "seconds": round(time.time() - t0)}
    (OUT / "shrinkage_results.json").write_text(json.dumps(M, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in M.items() if k != "examples_demo_roles"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
