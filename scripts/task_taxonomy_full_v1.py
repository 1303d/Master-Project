"""Full task taxonomy v1 (2026-12-05) on the usable rows of the full v3.1 run (row policy v1.1). Free, local, no API.

  python scripts/task_taxonomy_full_v1.py

Steps (brief Part 2): 4 canonical + dedup (as in the slice) -> 5 O*NET mapping, frozen V8 config, per unique task and
role group; emerging candidates = bottom 10% of top-1 scores, clustered (skill pipeline HDBSCAN settings) -> 6 task ->
skill links within each posting + task_skill_stats -> 7 role_task_stats / role_skill_stats per role_group x seniority
(+ flip test; with and without the needs_review postings) -> 8 stability (embedding swap, cluster seeds).
Inputs: data/processed/tasks_v1/task_rows_policy.csv (usable == True; E14-E25 are sealed and never read), the run's
posting_status.csv, the skill pipeline (read only), O*NET 31.0 + config/role_onet_map_v2.csv (frozen O*NET v3 manifest
verified first), seniority = postings.csv formatted_experience_level (empty -> "unknown").
Outputs: data/processed/tasks_v1/*.csv (gitignored: task text / evidence). Committed: reports/task_taxonomy/tasks_v1/
metrics.json + summary.md (IDs and numbers only).
"""
from __future__ import annotations

import json, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import extract_full_v3_1 as F  # noqa: E402
import task_taxonomy_onet_v3 as OT  # noqa: E402
import task_taxonomy_slice as S  # noqa: E402
from task_taxonomy import canonical as C, dedup as D, full_v1 as FV, onet_map as O, onet_v3 as V3  # noqa: E402
from task_taxonomy import task_skill as TS  # noqa: E402
from task_taxonomy.embed import MODELS, encoder  # noqa: E402

DATA = ROOT / "data/processed/tasks_v1"
REPORT = ROOT / "reports/task_taxonomy/tasks_v1"
ROWS = DATA / "task_rows_policy.csv"
RAW = Path(r"C:\master\data\raw\linkedin\postings.csv")
CHUNK = 1000
OTHER_SEEDS = (1, 2, 3, 4, 5)
q = lambda s: [round(float(x), 4) for x in s.quantile([0, .1, .25, .5, .75, .9, 1])]  # noqa: E731


def rel(p):
    return str(Path(p).relative_to(ROOT)).replace("\\", "/") if str(p).startswith(str(ROOT)) else str(p)


def seniority(ids) -> pd.Series:
    r = pd.read_csv(RAW, usecols=["job_id", "formatted_experience_level"], dtype=str, keep_default_na=False)
    s = pd.Series(r.formatted_experience_level.values, index="li_" + r.job_id)
    return s.reindex(list(ids)).fillna("").replace("", "unknown")


def onet_scores(texts: list[str], onet: dict, model: str) -> np.ndarray:
    """onet_variants.score_matrix in chunks (same function: onet_map.dwa_scores), O*NET texts embedded once."""
    emb = encoder(model)
    d, st, links = onet["dwas"], onet["statements"], onet["links"]
    pos_d = {k: i for i, k in enumerate(d.dwa_id)}
    pos_s = {k: i for i, k in enumerate(st.task_id)}
    lk = links[links.task_id.isin(pos_s) & links.dwa_id.isin(pos_d)].drop_duplicates(["task_id", "dwa_id"])
    tv, sv = emb(list(d.dwa)), emb(list(st.statement))
    ls, ld = lk.task_id.map(pos_s).to_numpy(), lk.dwa_id.map(pos_d).to_numpy()
    return np.vstack([O.dwa_scores(emb(texts[i:i + CHUNK]), tv, sv, ls, ld).astype(np.float32)
                      for i in range(0, len(texts), CHUNK)])


def rank_chunked(sc: np.ndarray, rows: np.ndarray, B: np.ndarray, dwas: pd.DataFrame) -> pd.DataFrame:
    """V3.rank(scores[rows] + B, 'mean3') in chunks."""
    return pd.concat([V3.rank(sc[rows[i:i + CHUNK]].astype(np.float64) + B[i:i + CHUNK], dwas, "mean3")
                      for i in range(0, len(rows), CHUNK)], ignore_index=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    bad = OT.verify() + F.verify(F.MANIFEST_3_1_1, ROOT, "v3.1.1")
    if bad:
        sys.exit("STOP: frozen config differs: " + "; ".join(bad))
    M = {"inputs": {}}
    run_dir = F.runner(1).run_dir
    sd = pd.read_csv(run_dir / "posting_status.csv", dtype=str, keep_default_na=False)
    rows = pd.read_csv(ROWS, dtype=str, keep_default_na=False)
    held = F.held_ids()
    if rows.posting_id.isin(held).any() or sd.posting_id.isin(held).any():
        sys.exit("STOP: held-out E14-E25 postings found")
    pol = rows.policy_version.unique().tolist()
    if pol != ["task_row_policy_v1_1"]:
        sys.exit(f"STOP: task rows are not policy v1.1: {pol}")
    use = rows[rows.usable == "True"].reset_index(drop=True)
    b = pd.read_csv(S.CLI.MAIN_POSTINGS, dtype=str, keep_default_na=False).set_index("posting_id")
    posts = pd.DataFrame({"posting_id": sorted(sd.posting_id)})
    posts["sector"] = posts.posting_id.map(b.sector)
    posts["role_group"] = posts.posting_id.map(b.role_group)
    posts["seniority"] = seniority(posts.posting_id).values
    posts["needs_review"] = posts.posting_id.map(sd.set_index("posting_id").status).eq("needs_review")
    posts["n_usable_tasks"] = posts.posting_id.map(use.posting_id.value_counts()).fillna(0).astype(int)
    M["postings"] = {"open": len(posts), "needs_review": int(posts.needs_review.sum()),
                     "with_no_usable_task": int((posts.n_usable_tasks == 0).sum()),
                     "seniority": posts.seniority.value_counts().to_dict(),
                     "role_group": posts.role_group.value_counts().to_dict()}
    M["rows"] = {"all": len(rows), "usable": len(use), "blocked": int(len(rows) - len(use))}
    print("rows", M["rows"], "postings", M["postings"]["open"], flush=True)

    # 4. canonical + dedup
    can = pd.DataFrame([C.canonical(t, e) for t, e in zip(use.task, use.evidence_text)])
    use = pd.concat([use, can], axis=1)
    use, merges = D.dedup(use, encoder("bge"))
    rep = FV.representative(use)
    g = use.groupby("group_id")
    vc = use.verb.value_counts()
    M["dedup"] = {"usable_rows": len(use), "unique_tasks": int(use.group_id.nunique()),
                  "distinct_canonical_keys": int(use.canonical_key.nunique()),
                  "exact_duplicate_rows": int(len(use) - use.canonical_key.nunique()),
                  "near_merge_pairs": len(merges),
                  "keys_merged_by_near": int((use.drop_duplicates("canonical_key").merge_step == "near").sum()),
                  "rows_by_merge_step": use.merge_step.value_counts().to_dict(),
                  "unique_tasks_seen_in_2plus_postings": int((g.posting_id.nunique() >= 2).sum()),
                  "canonical_status_rows": use.canonical_status.value_counts().to_dict(),
                  "frame_only_rows": int((use.canonical_status == "frame_only").sum()),
                  "frame_only_unique_tasks": int((g.canonical_status.agg(lambda s: (s == "frame_only").all())).sum()),
                  "distinct_verbs": int(len(vc)), "top_verbs": vc.head(20).to_dict(), "empty_verb_rows": int((use.verb == "").sum()),
                  "object_cosine": D.OBJECT_COSINE}
    pd.DataFrame(merges, columns=["verb", "a", "b", "cosine"]).to_csv(DATA / "dedup_near_merges.csv", index=False)
    print("dedup", {k: v for k, v in M["dedup"].items() if k != "top_verbs"}, flush=True)

    # 5. O*NET mapping (frozen V8) per (unique task, role group)
    onet = O.load_onet(S.ONET)
    dwas, links = onet["dwas"], onet["links"]
    v2 = pd.read_csv(OT.ROLE_MAP_V2, dtype=str)
    sets = {k: set(d.soc) for k, d in v2.groupby("role_group")}
    use["role_group"] = use.posting_id.map(b.role_group)
    groups = sorted(rep.index)
    gi = {k: i for i, k in enumerate(groups)}
    texts = [rep[k] for k in groups]
    sc = {m: onet_scores(texts, onet, m) for m in ("bge", "minilm")}
    ens = (sc["bge"] + sc["minilm"]) / 2
    pairs = (use.groupby(["group_id", "role_group"]).posting_id.nunique().rename("n_postings").reset_index()
             .sort_values(["group_id", "n_postings", "role_group"], ascending=[True, False, True]))
    pairs["primary"] = ~pairs.group_id.duplicated()
    pairs = pairs.reset_index(drop=True)
    idx = pairs.group_id.map(gi).to_numpy()
    B = V3.bonus_matrix(list(pairs.role_group), sets, links, list(dwas.dwa_id)).astype(np.float32)
    print("ranking", len(pairs), "task x role-group rows", flush=True)
    main_r = rank_chunked(ens, idx, B, dwas)
    swaps = [rank_chunked(sc["minilm"], idx, B, dwas), rank_chunked(sc["bge"], idx, B, dwas)]
    info = dwas.set_index("dwa_id")
    iwa_gwa = dwas.drop_duplicates("iwa_id").set_index("iwa_id")
    long = []
    for k, r in enumerate(main_r.itertuples()):
        for j, (iw, isc, dw) in enumerate(zip(r.top3_iwa, r.top3_iwa_scores, r.top3_dwa)):
            long.append({"group_id": pairs.group_id[k], "role_group": pairs.role_group[k], "primary": pairs.primary[k],
                         "rank": j + 1, "iwa_id": iw, "iwa": iwa_gwa.iwa[iw], "iwa_score": isc, "dwa_id": dw,
                         "dwa": info.dwa[dw], "gwa_id": iwa_gwa.gwa_id[iw], "gwa": iwa_gwa.gwa[iw]})
    tmap = pd.DataFrame(long)
    tmap.to_csv(DATA / "task_onet_map.csv", index=False)
    top1 = tmap[tmap["rank"] == 1]
    prim = top1[top1.primary].set_index("group_id")
    # GWA share over unique tasks (primary row) and over task mentions (the row's own role group)
    t1 = top1.set_index(["group_id", "role_group"])
    ment_gwa = t1.gwa_id.reindex(pd.MultiIndex.from_arrays([use.group_id, use.role_group])).to_numpy()
    gname = dwas.drop_duplicates("gwa_id").set_index("gwa_id").gwa
    M["onet"] = {"config": "frozen O*NET mapping v3 V8 (data/task_extraction/onet_mapping_v3_manifest.json)",
                 "unique_tasks": len(groups), "task_role_group_rows": len(pairs),
                 "unique_tasks_in_2plus_role_groups": int((pairs.groupby("group_id").size() > 1).sum()),
                 "top1_iwa_score_quantiles_0_10_25_50_75_90_100": q(prim.iwa_score),
                 "top1_iwa_score_mean": round(float(prim.iwa_score.mean()), 4),
                 "distinct_top1_iwas": int(prim.iwa_id.nunique()), "distinct_top1_dwas": int(prim.dwa_id.nunique()),
                 "distinct_top1_gwas": int(prim.gwa_id.nunique()),
                 "gwa_share_unique_tasks": {f"{k} {gname[k]}": round(float(v), 4) for k, v in
                                            prim.gwa_id.value_counts(normalize=True).items()},
                 "gwa_share_task_mentions": {f"{k} {gname[k]}": round(float(v), 4) for k, v in
                                             pd.Series(ment_gwa).value_counts(normalize=True).items()}}
    # 8a. stability: embedding swap (drop one model in turn; the lower agreement counts), chance-corrected
    si, sdw = V3.stability(main_r, swaps, "iwa"), V3.stability(main_r, swaps, "dwa")
    pm = pairs.primary.to_numpy()
    M["stability_onet"] = {"rows": "all task x role-group rows", "iwa": si, "dwa": sdw,
                           "each_swap_iwa_raw": {n: round(float(np.mean(main_r.iwa_id.to_numpy() == s.iwa_id.to_numpy())), 4)
                                                 for n, s in zip(("minilm_only", "bge_only"), swaps)},
                           "primary_rows_iwa_raw": round(min(float(np.mean(main_r.iwa_id.to_numpy()[pm] ==
                                                                          s.iwa_id.to_numpy()[pm])) for s in swaps), 4),
                           "eval148_reference": json.loads(OT.MANIFEST.read_text())["chosen_stability"]}
    print("onet", M["onet"]["top1_iwa_score_quantiles_0_10_25_50_75_90_100"], M["stability_onet"]["iwa"], flush=True)

    # 5b. emerging candidates: bottom 10% of top-1 scores (unique tasks), clustered
    em = prim[FV.bottom_share(prim.iwa_score)].reset_index()
    ev = encoder("bge")([rep[k] for k in em.group_id])
    lab, prob = FV.cluster(ev, FV.CLUSTER_SEED)
    em["cluster"], em["probability"] = lab, np.round(prob, 4)
    em["task"] = em.group_id.map(rep)
    em["n_mentions"] = em.group_id.map(use.group_id.value_counts())
    other = {s: FV.cluster(ev, s)[0] for s in OTHER_SEEDS}
    cl = []
    for c, d in em[em.cluster >= 0].groupby("cluster"):
        d = d.sort_values(["probability", "n_mentions", "group_id"], ascending=[False, False, True])
        vcv = use[use.group_id.isin(d.group_id)].verb.value_counts()
        cl.append({"cluster": int(c), "size": len(d), "mentions": int(d.n_mentions.sum()),
                   "top_verbs": vcv.head(3).to_dict(), "top_gwa": d.gwa_id.value_counts().index[0],
                   "median_score": round(float(d.iwa_score.median()), 4), "examples": list(d.group_id.head(5))})
    em.sort_values(["cluster", "probability"], ascending=[True, False]).to_csv(DATA / "emerging_candidates.csv", index=False)
    M["emerging"] = {"rule": "bottom 10% of top-1 IWA scores over unique tasks (primary role group); exploratory, "
                             "not in the product",
                     "cut_off_score": round(float(prim.iwa_score.quantile(FV.EMERGING_SHARE)), 4),
                     "candidates": len(em), "clusters": len(cl), "noise": int((lab < 0).sum()),
                     "noise_share": round(float((lab < 0).mean()), 4),
                     "settings": {"umap_dim": FV.UMAP_DIM, "neighbours": FV.UMAP_NEIGHBOURS, "seed": FV.CLUSTER_SEED,
                                  "min_cluster_size": FV.MIN_CLUSTER, "min_samples": FV.MIN_SAMPLES, "model": "bge"},
                     "cluster_list": cl}
    amis = {s: round(FV.pair_ami(lab, o), 4) for s, o in other.items()}
    M["stability_emerging"] = {"seeds_vs_42_ami": amis, "mean_ami": round(float(np.nanmean(list(amis.values()))), 4),
                               "clusters_per_seed": {s: int(len(set(o)) - (1 if -1 in o else 0)) for s, o in other.items()},
                               "noise_share_per_seed": {s: round(float((o < 0).mean()), 4) for s, o in other.items()},
                               "method": "AMI on points clustered in both runs (src/cluster_stability.py rule)"}
    print("emerging", len(em), "clusters", len(cl), "ami", M["stability_emerging"]["mean_ami"], flush=True)

    # 6. task -> skill links (within the posting) + stats
    ments = S.skill_mentions(set(posts.posting_id))
    p = F.postings()
    texts_p = dict(zip(p.posting_id, p.description))
    tk = use.rename(columns={"task_statement_id": "task_id", "evidence_text": "evidence"})
    tk["spans"] = [[(int(float(a)), int(float(z)))] if a not in ("", "-1") else []
                   for a, z in zip(tk.evidence_start, tk.evidence_end)]
    lk = TS.link_all(texts_p, tk[["task_id", "posting_id", "evidence", "spans"]], ments)
    leaks = int((lk.statement_id.map(ments.set_index("statement_id").posting_id) != lk.posting_id).sum())
    if leaks:
        sys.exit(f"STOP: {leaks} links leave their posting")
    sk = ments.drop_duplicates("skill_id")[["skill_id", "skill_name", "esco_id"]]
    lk = lk.merge(tk[["task_id", "group_id"]], on="task_id").merge(sk, on="skill_id", how="left")
    lk.to_csv(DATA / "task_skill_links.csv", index=False)
    st = FV.pair_stats_fast(lk.drop(columns="group_id"), tk[["task_id", "group_id", "posting_id"]], ments, TS.MIN_SUPPORT,
                            TS.STABLE_RESAMPLES, TS.STABLE_SEED, TS.STABLE_SHARE)
    st = st.merge(sk, on="skill_id", how="left")
    num = st.lift != FV.PENDING
    st["shown"] = num & (st.support >= TS.MIN_SUPPORT) & (pd.to_numeric(st.lift.where(num), errors="coerce") > 1) & \
        (st.stable == True)  # noqa: E712
    st.to_csv(DATA / "task_skill_stats.csv", index=False)
    ex = lk[lk.link_type == TS.EXPLICIT]
    M["task_skill"] = {"mentions_in_open_postings": len(ments), "postings_with_mentions": int(ments.posting_id.nunique()),
                       "links": len(lk), "explicit": len(ex), "posting": int((lk.link_type == TS.POSTING).sum()),
                       "explicit_why": ex.why.value_counts().to_dict(), "links_leaving_posting": leaks,
                       "task_rows_with_explicit": int(ex.task_id.nunique()),
                       "task_rows_with_explicit_share": round(float(ex.task_id.nunique() / len(use)), 4),
                       "pairs_explicit": len(st), "pairs_support_ge_5": int(num.sum()),
                       "pairs_lift_gt_1": int((pd.to_numeric(st.lift.where(num), errors="coerce") > 1).sum()),
                       "pairs_stable": int((st.stable == True).sum()), "pairs_shown": int(st.shown.sum()),  # noqa: E712
                       "unique_tasks_with_shown_link": int(st[st.shown].group_id.nunique()),
                       "rule": "stats over explicit links; shown = support >= 5 AND lift > 1 AND stable (lift > 1 in "
                               ">= 90% of 200 bootstrap resamples of postings, seed 20261203)"}
    print("task_skill", {k: v for k, v in M["task_skill"].items() if k != "rule"}, flush=True)

    # 7. role stats (+ flip test), with and without the needs_review postings
    rt, rs, M["role_stats"] = [], [], {}
    for variant, keep in (("all", posts), ("excl_needs_review", posts[~posts.needs_review])):
        found_t = use[use.posting_id.isin(keep.posting_id)][["posting_id", "group_id"]]
        found_s = ments[ments.posting_id.isin(keep.posting_id)][["posting_id", "skill_id"]]
        a = FV.role_stats(found_t, keep, "group_id").assign(variant=variant)
        c = FV.role_stats(found_s, keep, "skill_id").assign(variant=variant)
        rt.append(a)
        rs.append(c)
        cells = keep.groupby(["role_group", "seniority"]).size()
        M["role_stats"][variant] = {
            "postings": len(keep), "cells": len(cells), "cells_ge_30": int((cells >= FV.MIN_POSTINGS).sum()),
            "postings_in_cells_ge_30": int(cells[cells >= FV.MIN_POSTINGS].sum()),
            **{f"{n}_{k}": v for n, x in (("task", a), ("skill", c)) for k, v in {
                "rows": len(x), "also_common": int((x.also_common == True).sum()),  # noqa: E712
                "also_common_line_unstable": int(((x.also_common == True) & (x.line_stable == False)).sum()),  # noqa: E712
                "below_line_unstable": int(((x.also_common == False) & (x.line_stable == False)).sum())}.items()}}  # noqa: E712
    rt, rs = pd.concat(rt, ignore_index=True), pd.concat(rs, ignore_index=True)
    rs = rs.merge(sk, on="skill_id", how="left")
    rt.to_csv(DATA / "role_task_stats.csv", index=False)
    rs.to_csv(DATA / "role_skill_stats.csv", index=False)
    for name, x, key in (("task", rt, "group_id"), ("skill", rs, "skill_id")):
        w = x.pivot_table(index=["role_group", "seniority", key], columns="variant", values="also_common",
                          aggfunc="first")
        w = w.dropna()
        M["role_stats"][f"{name}_line_changes_without_needs_review"] = {
            "compared": len(w), "changed": int((w["all"] != w["excl_needs_review"]).sum())}
    M["role_stats"]["cells_all"] = {f"{r} | {s}": int(n) for (r, s), n in
                                    posts.groupby(["role_group", "seniority"]).size().items()}
    M["role_stats"]["rule"] = (f"also_common = share >= {FV.LINE} when n_postings >= {FV.MIN_POSTINGS}; flip test = "
                               f"{FV.FLIP_RESAMPLES} bootstrap resamples per cell (seed {FV.FLIP_SEED}); line_stable = "
                               f"same side in >= 90% of resamples")
    print("role", json.dumps({k: v for k, v in M["role_stats"].items() if k != "cells_all"}, indent=0), flush=True)

    # tables
    gstat = use.groupby("group_id").agg(n_mentions=("task_statement_id", "size"), n_postings=("posting_id", "nunique"),
                                        verb=("verb", "first"), canonical_key=("canonical_key", "min"),
                                        canonical_status=("canonical_status", lambda s: s.mode().iloc[0]))
    tasks = gstat.reset_index().assign(task=lambda d: d.group_id.map(rep))
    tasks = tasks.merge(prim[["role_group", "iwa_id", "iwa", "iwa_score", "dwa_id", "dwa", "gwa_id", "gwa"]]
                        .rename(columns={"role_group": "primary_role_group"}).reset_index(), on="group_id", how="left")
    tasks["emerging_candidate"] = tasks.group_id.isin(em.group_id)
    tasks.to_csv(DATA / "tasks.csv", index=False)
    use = use.merge(posts[["posting_id", "seniority", "needs_review"]], on="posting_id", how="left")
    mcols = ["task_statement_id", "posting_id", "sector", "role_group", "seniority", "needs_review", "group_id",
             "canonical_key", "verb", "object", "canonical_status", "merge_step", "task", "evidence_text", "section",
             "responsibility", "policy_category", "informational_flags"]
    use[mcols].to_csv(DATA / "task_mentions.csv", index=False)
    posts.to_csv(DATA / "postings.csv", index=False)

    sha = S.sha
    M["inputs"] = {"task_rows": {"path": rel(ROWS), "sha256": sha(ROWS)},
                   "posting_status": {"path": rel(run_dir / "posting_status.csv"), "sha256": sha(run_dir / "posting_status.csv")},
                   "postings_batch": {"path": str(S.CLI.MAIN_POSTINGS), "sha256": sha(S.CLI.MAIN_POSTINGS)},
                   "seniority": f"{RAW} formatted_experience_level (empty -> unknown)",
                   "skill_pipeline_read_only": {k: {"path": str(v), "sha256": sha(v)} for k, v in S.SKILL_INPUTS.items()},
                   "role_onet_map_v2": {"path": rel(OT.ROLE_MAP_V2), "sha256": sha(OT.ROLE_MAP_V2)},
                   "onet_manifest": {"path": rel(OT.MANIFEST), "verify": "OK"},
                   "extraction_manifest": {"path": rel(F.MANIFEST_3_1_1), "verify": "OK"},
                   "models": {k: {"id": a, "revision": r} for k, (a, r) in MODELS.items() if k in ("bge", "minilm")}}
    M["outputs_gitignored"] = sorted(f.name for f in DATA.glob("*.csv"))
    REPORT.mkdir(parents=True, exist_ok=True)
    (REPORT / "metrics.json").write_text(json.dumps(M, indent=1, default=str), encoding="utf-8")
    print("done", flush=True)


def summary():
    """reports/task_taxonomy/tasks_v1/summary.md from metrics.json (IDs and numbers only)."""
    M = json.loads((REPORT / "metrics.json").read_text(encoding="utf-8"))
    d, o, e, t, r = M["dedup"], M["onet"], M["emerging"], M["task_skill"], M["role_stats"]
    so, se = M["stability_onet"], M["stability_emerging"]
    L = ["# Full task taxonomy v1 (2026-12-05)", "",
         "Source of every number: `metrics.json` in this folder (written by `scripts/task_taxonomy_full_v1.py`).",
         "Input: usable rows of the full v3.1 run under row policy v1.1; E14-E25 sealed and not read. Free, local, "
         "no API.", "",
         "## Inputs",
         f"- Open postings {M['postings']['open']}; needs_review {M['postings']['needs_review']}; with no usable task "
         f"{M['postings']['with_no_usable_task']}.",
         f"- Task rows {M['rows']['all']}: usable {M['rows']['usable']}, blocked {M['rows']['blocked']}.", "",
         "## Step 4: canonical + dedup",
         f"- Unique tasks {d['unique_tasks']} (distinct canonical keys {d['distinct_canonical_keys']}).",
         f"- Exact duplicate rows {d['exact_duplicate_rows']}; near merges (same verb, object cosine >= "
         f"{d['object_cosine']}) {d['near_merge_pairs']} pairs, {d['keys_merged_by_near']} keys in merged groups.",
         f"- Unique tasks seen in 2+ postings: {d['unique_tasks_seen_in_2plus_postings']}.",
         f"- frame_only: {d['frame_only_rows']} rows ({d['frame_only_unique_tasks']} unique tasks).",
         f"- Distinct verbs {d['distinct_verbs']}. Top 10: " +
         ", ".join(f"{k} {v}" for k, v in list(d["top_verbs"].items())[:10]) + ".", "",
         "## Step 5: O*NET mapping (frozen V8)",
         f"- {o['unique_tasks']} unique tasks; {o['task_role_group_rows']} task x role-group rows "
         f"({o['unique_tasks_in_2plus_role_groups']} tasks in 2+ role groups).",
         "- Top-1 IWA score quantiles (0/10/25/50/75/90/100%): " +
         " / ".join(str(x) for x in o["top1_iwa_score_quantiles_0_10_25_50_75_90_100"]) + ".",
         f"- Distinct top-1: IWAs {o['distinct_top1_iwas']}, DWAs {o['distinct_top1_dwas']}, GWAs "
         f"{o['distinct_top1_gwas']}.", "", "| GWA | share of unique tasks |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in list(o["gwa_share_unique_tasks"].items())[:10]]
    L += ["", "## Emerging candidates (exploratory, not in the product)",
          f"- Bottom 10% of top-1 scores (score <= {e['cut_off_score']}): {e['candidates']} unique tasks.",
          f"- HDBSCAN: {e['clusters']} clusters, noise {e['noise']} ({e['noise_share']}).",
          "- Cluster examples (task text) are in `data/processed/tasks_v1/emerging_candidates.csv` (gitignored).", "",
          "| cluster | size | mentions | top verbs | example group IDs |", "|---|---|---|---|---|"]
    L += [f"| {c['cluster']} | {c['size']} | {c['mentions']} | {', '.join(c['top_verbs'])} | "
          f"{len(c['examples'])} in metrics.json |" for c in e["cluster_list"]]
    L += ["", "## Step 6: task -> skill",
          f"- Links {t['links']}: explicit {t['explicit']}, posting {t['posting']}; links leaving their posting "
          f"{t['links_leaving_posting']}.",
          f"- Task rows with >= 1 explicit link: {t['task_rows_with_explicit']} ({t['task_rows_with_explicit_share']}).",
          f"- Pairs (unique task x skill, explicit): {t['pairs_explicit']}; support >= 5: {t['pairs_support_ge_5']}; "
          f"lift > 1: {t['pairs_lift_gt_1']}; stable: {t['pairs_stable']}; shown: {t['pairs_shown']} "
          f"({t['unique_tasks_with_shown_link']} unique tasks).", "",
          "## Step 7: role stats (role_group x seniority)", "",
          "| variant | postings | cells | cells >= 30 | task also_common (unstable) | skill also_common (unstable) |",
          "|---|---|---|---|---|---|"]
    for v in ("all", "excl_needs_review"):
        x = r[v]
        L.append(f"| {v} | {x['postings']} | {x['cells']} | {x['cells_ge_30']} | {x['task_also_common']} "
                 f"({x['task_also_common_line_unstable']}) | {x['skill_also_common']} ({x['skill_also_common_line_unstable']}) |")
    L += ["", f"- Line decisions that change without the needs_review postings: tasks "
          f"{r['task_line_changes_without_needs_review']['changed']} of {r['task_line_changes_without_needs_review']['compared']}, "
          f"skills {r['skill_line_changes_without_needs_review']['changed']} of "
          f"{r['skill_line_changes_without_needs_review']['compared']}.", "",
          "## Step 8: stability",
          f"- O*NET embedding swap, top-1 IWA: raw {so['iwa']['raw']}, chance-corrected {so['iwa']['corrected']} "
          f"(eval-148 reference {so['eval148_reference']['iwa_raw']} / {so['eval148_reference']['iwa_corrected']}); "
          f"DWA raw {so['dwa']['raw']}.",
          f"- Emerging clusters, other seeds vs seed 42: mean AMI {se['mean_ami']} "
          f"({', '.join(f'{k}: {v}' for k, v in se['seeds_vs_42_ami'].items())}).", ""]
    (REPORT / "summary.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    if "--summary" in sys.argv:
        summary()
    else:
        main()
        summary()
