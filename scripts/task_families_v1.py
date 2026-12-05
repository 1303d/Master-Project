"""Task families v1 (2026-12-05). Free, local, no API. Reads the full task taxonomy v1 outputs (data/processed/tasks_v1/).

  python scripts/task_families_v1.py             # all steps, then the summary
  python scripts/task_families_v1.py --summary   # summary.md from metrics.json only

1 families: bge-small embeddings of the 16,777 unique tasks (representative wording), UMAP 10-D (seed 42, numba pinned
  to 1 thread), HDBSCAN min_cluster_size 5 and 10, min_samples 1. Noise = one-task families (never shown as a group).
2 selection: 80% subset test (B = 20) + role-group coverage rule (src/task_taxonomy/families.py).
3 family O*NET: score-weighted vote of the members' top-1 IWA (frozen V8), + the same vote under the embedding swap.
4 task "also common" cut-off (0.10 / 0.15 / 0.25, flip test, provisional). 5 seniority fallback (families + skills).
6 family x skill stats. 7 GWA check. Outputs: data/processed/tasks_v1/ (gitignored) and
reports/task_taxonomy/tasks_v1_families/ (metrics.json + summary.md: IDs and numbers only).
"""
from __future__ import annotations

import os

os.environ.setdefault("NUMBA_NUM_THREADS", "1")         # thread pin for UMAP (set before numba loads)

import json, sys  # noqa: E401,E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import task_taxonomy_full_v1 as TF  # noqa: E402
import task_taxonomy_onet_v3 as OT  # noqa: E402
import task_taxonomy_slice as S  # noqa: E402
from task_taxonomy import families as FA, full_v1 as FV, onet_map as O, onet_v3 as V3, task_skill as TS  # noqa: E402
from task_taxonomy.embed import MODELS, encoder  # noqa: E402

DATA = TF.DATA
REPORT = ROOT / "reports/task_taxonomy/tasks_v1_families"
GWA_CHECK = {"drafting": "Drafting, Laying Out, and Specifying Technical Devices", "creative": "Thinking Creatively"}
CHECK_SEED = 20261205
VERDICT = {            # Claude, 2026-12-05, after reading the 10 examples per GWA (gwa_check_examples.csv)
    "drafting": "plausible at GWA level, weak at task level: the top DWAs are 'Develop ... procedures / policies / "
                "systems' (IT and data work, 97% IT + AI/Data mentions); the GWA name is O*NET's broad label. 4 of 10 "
                "examples fit their DWA, 6 are loose fits (e.g. generic teamwork or monitoring tasks)",
    "creative": "plausible: the top DWAs are 'Design software applications' and 'Create databases' (97% IT + AI/Data); "
                "8 of 10 examples fit, 1 is loose, 1 is mis-mapped (a survey-management task)"}


def reduce(vec, seed=FV.CLUSTER_SEED):
    import umap
    return umap.UMAP(n_components=FV.UMAP_DIM, n_neighbors=FV.UMAP_NEIGHBOURS, min_dist=0.0, metric="cosine",
                     random_state=seed).fit_transform(vec)


def hdb(red, mcs):
    from sklearn.cluster import HDBSCAN
    return HDBSCAN(min_cluster_size=mcs, min_samples=FA.MIN_SAMPLES, copy=True).fit(red).labels_


def role_level(posts):
    return posts.assign(seniority="all")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    bad = OT.verify()
    if bad:
        sys.exit("STOP: O*NET v3 manifest: " + "; ".join(bad))
    REPORT.mkdir(parents=True, exist_ok=True)
    tasks = pd.read_csv(DATA / "tasks.csv", keep_default_na=False).sort_values("group_id").reset_index(drop=True)
    ment = pd.read_csv(DATA / "task_mentions.csv", keep_default_na=False)
    posts = pd.read_csv(DATA / "postings.csv", keep_default_na=False)
    M = {"unique_tasks": len(tasks), "open_postings": len(posts)}

    # 1 + 2. families and selection
    vec = encoder("bge")(list(tasks.task))
    red = reduce(vec)
    rng = np.random.default_rng(FA.SUBSET_SEED)
    idxs = [np.sort(rng.choice(len(vec), int(FA.FRAC * len(vec)), replace=False)) for _ in range(FA.SUBSETS)]
    reds = []
    for k, i in enumerate(idxs):
        reds.append(reduce(vec[i]))
        print("subset", k + 1, flush=True)
    rows, labels, jac = [], {}, {}
    for v, mcs in FA.VARIANTS.items():
        lab = hdb(red, mcs)
        tj = FA.subset_jaccard(lab, [(i, hdb(r, mcs)) for i, r in zip(idxs, reds)])
        fam = pd.Series(lab, index=tasks.group_id)
        found = ment.assign(family_id=ment.group_id.map(fam))[["posting_id", "family_id"]]
        per = FA.families_per_role(found[found.family_id >= 0], posts)
        rows.append({"variant": v, "min_cluster_size": mcs, "families": int(lab.max() + 1),
                     "noise_tasks": int((lab < 0).sum()), "noise_share": round(float((lab < 0).mean()), 4),
                     "jaccard_median": round(float(tj.median()), 4),
                     **{f"band_{b}": round(float((tj.map(FA.band) == b).mean()), 4) for _, b in FA.BANDS},
                     "median_role_families": float(per.median()), "role_families": per.to_dict()})
        labels[v], jac[v] = lab, tj
    table = pd.DataFrame(rows)
    chosen = FA.select_variant(table)
    M["variants"] = rows
    M["selection_rule"] = ("higher median family Jaccard among variants whose median role group (13 role groups, all "
                           "open postings) has >= 10 families each found in >= 10% of the group's postings")
    M["chosen"] = chosen
    print(table.drop(columns="role_families").to_string(index=False), "\nchosen:", chosen, flush=True)
    if chosen is None:
        (REPORT / "metrics.json").write_text(json.dumps(M, indent=1, default=str), encoding="utf-8")
        sys.exit("STOP: no variant meets the role-group rule; both reported in metrics.json")
    lab, tj = labels[chosen], jac[chosen]
    n_fam = int(lab.max() + 1)
    fid = [f"F{c:04d}" if c >= 0 else f"S{k:05d}" for k, c in enumerate(lab)]
    tasks["family_id"], tasks["is_singleton"] = fid, lab < 0
    gfam = tasks.set_index("group_id").family_id
    ment["family_id"] = ment.group_id.map(gfam)

    # 3. family O*NET: vote of the members' top-1 IWA (main) and under the embedding swap
    onet = O.load_onet(S.ONET)
    dwas, links = onet["dwas"], onet["links"]
    sets = {k: set(d.soc) for k, d in pd.read_csv(OT.ROLE_MAP_V2, dtype=str).groupby("role_group")}
    sc = {m: TF.onet_scores(list(tasks.task), onet, m) for m in ("bge", "minilm")}
    ens = (sc["bge"] + sc["minilm"]) / 2
    idx = np.arange(len(tasks))
    B = V3.bonus_matrix(list(tasks.primary_role_group), sets, links, list(dwas.dwa_id)).astype(np.float32)
    runs = {"main": TF.rank_chunked(ens, idx, B, dwas), "minilm_only": TF.rank_chunked(sc["minilm"], idx, B, dwas),
            "bge_only": TF.rank_chunked(sc["bge"], idx, B, dwas)}
    M["onet_rerun_matches_saved_top1_iwa"] = round(float(np.mean(runs["main"].iwa_id.to_numpy() ==
                                                                  tasks.iwa_id.to_numpy())), 4)
    info = dwas.set_index("dwa_id")
    iw = dwas.drop_duplicates("iwa_id").set_index("iwa_id")
    votes = {}
    for name, r in runs.items():
        mem = pd.DataFrame({"family_id": fid, "iwa_id": r.iwa_id, "iwa_score": r.score, "dwa_id": r.dwa_id})
        votes[name] = pd.DataFrame([{"family_id": f, **FA.vote(d)} for f, d in mem.groupby("family_id")]).set_index("family_id")
    fo = votes["main"].copy()
    fo["iwa"], fo["gwa_id"] = fo.iwa_id.map(iw.iwa), fo.iwa_id.map(iw.gwa_id)
    fo["gwa"], fo["dwa"] = fo.iwa_id.map(iw.gwa), fo.dwa_id.map(info.dwa)
    for name in ("minilm_only", "bge_only"):
        fo[f"iwa_{name}"] = votes[name].iwa_id
    fo.reset_index().to_csv(DATA / "family_onet_map.csv", index=False)
    real = fo[fo.index.str.startswith("F")]
    keep = {n: round(float((real.iwa_id == real[f"iwa_{n}"]).mean()), 4) for n in ("minilm_only", "bge_only")}
    keep_t = {n: round(float(np.mean(runs["main"].iwa_id.to_numpy() == runs[n].iwa_id.to_numpy())), 4)
              for n in ("minilm_only", "bge_only")}
    M["family_onet"] = {"families": len(real), "vote_share_quantiles_0_10_25_50_75_90_100": TF.q(real.vote_share),
                        "families_vote_share_ge_0_5": int((real.vote_share >= 0.5).sum()),
                        "distinct_family_iwas": int(real.iwa_id.nunique()), "distinct_family_gwas": int(real.gwa_id.nunique()),
                        "gwa_share_families": {f"{k} {iw.drop_duplicates('gwa_id').set_index('gwa_id').gwa[k]}":
                                               round(float(v), 4) for k, v in real.gwa_id.value_counts(normalize=True).head(10).items()},
                        "swap_same_iwa_share": keep, "swap_same_iwa_lower": min(keep.values()),
                        "task_level_same_iwa_this_rerun": keep_t, "task_level_reference": 0.6326}
    print("family onet", M["family_onet"]["swap_same_iwa_share"], keep_t, flush=True)

    # families table (label = medoid task wording; top verb|object = most frequent canonical key among mentions)
    fams = []
    for f, d in tasks.groupby("family_id"):
        rows_i = d.index.to_numpy()
        med = rows_i[FA.medoid(vec[rows_i])]
        mk = ment[ment.family_id == f].canonical_key.value_counts()
        mk = mk[mk == mk.max()].sort_index()
        fams.append({"family_id": f, "kind": "singleton" if f.startswith("S") else "family", "size": len(d),
                     "n_mentions": int(d.n_mentions.sum()),
                     "n_postings": int(ment[ment.family_id == f].posting_id.nunique()),
                     "label": tasks.task[med], "medoid_group_id": tasks.group_id[med], "top_verb_object": mk.index[0],
                     "jaccard": round(float(tj[int(f[1:])]), 4) if f.startswith("F") else np.nan,
                     "band": FA.band(tj[int(f[1:])]) if f.startswith("F") else ""})
    fams = pd.DataFrame(fams).merge(fo.reset_index(), on="family_id", how="left")
    fams.to_csv(DATA / "families.csv", index=False)
    tasks[["group_id", "family_id", "is_singleton"]].to_csv(DATA / "task_family_map.csv", index=False)
    rf = fams[fams.kind == "family"]
    M["families"] = {"variant": chosen, "families": n_fam, "singletons": int((fams.kind == "singleton").sum()),
                     "tasks_in_families": int(rf["size"].sum()), "mentions_in_families": int(rf.n_mentions.sum()),
                     "mention_share_in_families": round(float(rf.n_mentions.sum() / fams.n_mentions.sum()), 4),
                     "size_quantiles_0_25_50_75_100": [int(x) for x in rf["size"].quantile([0, .25, .5, .75, 1])],
                     "bands": rf.band.value_counts().to_dict()}

    # 4. cut-off for "also common" (role group level, flip test), provisional
    found = ment[ment.family_id.str.startswith("F")][["posting_id", "family_id"]]
    rl = role_level(posts)
    cut_rows, per_cut = [], {}
    for cut in FA.CUTOFFS:
        r = FV.role_stats(found, rl, "family_id", line=cut)
        r = r[r.group_size == "ok"]
        g = r.groupby("role_group")
        above = g.also_common.sum()
        border = g[["also_common", "line_stable"]].apply(lambda d: ((d.also_common == True) & (d.line_stable == False)).sum())  # noqa: E712
        okg = rl.groupby("role_group").size()
        okg = okg[okg >= FV.MIN_POSTINGS].index
        above, border = above.reindex(okg, fill_value=0), border.reindex(okg, fill_value=0)
        bs = (border[above > 0] / above[above > 0])
        cut_rows.append({"cutoff": cut, "median_families": float(above.median()),
                         "median_borderline_share": round(float(bs.median()), 4) if len(bs) else np.nan,
                         "families_per_role": above.astype(int).to_dict(),
                         "borderline_per_role": border.astype(int).to_dict()})
        per_cut[cut] = r
    cut = FA.choose_cutoff(pd.DataFrame(cut_rows))
    M["cutoff"] = {"candidates": cut_rows, "chosen": cut, "status": "provisional, pending the user's confirmation",
                   "role_groups_counted": f"role groups with >= {FV.MIN_POSTINGS} open postings",
                   "borderline": "also_common AND the line flips in > 10% of 1,000 resamples; share = borderline / "
                                 "families above the cut-off, per role group"}
    print("cutoffs", pd.DataFrame(cut_rows).drop(columns=["families_per_role", "borderline_per_role"]).to_string(), "->", cut, flush=True)

    # 5. seniority fallback: families (chosen cut-off) and skills (0.25)
    line = cut if cut == cut else FV.LINE
    rfs = FA.with_fallback(FV.role_stats(found, posts, "family_id", line=line),
                           FV.role_stats(found, rl, "family_id", line=line), posts, FV.MIN_POSTINGS)
    rfs.to_csv(DATA / "role_family_stats.csv", index=False)
    ments = S.skill_mentions(set(posts.posting_id))
    fs = ments[["posting_id", "skill_id"]]
    cell_s, role_s = FV.role_stats(fs, posts, "skill_id"), FV.role_stats(fs, rl, "skill_id")
    rss = FA.with_fallback(cell_s, role_s, posts, FV.MIN_POSTINGS)
    rss.merge(ments.drop_duplicates("skill_id")[["skill_id", "skill_name"]], on="skill_id", how="left").to_csv(
        DATA / "role_skill_stats_fallback.csv", index=False)

    def unstable(x):
        blocks = x.assign(_cell=np.where(x.level == "role", "all", x.seniority)).drop_duplicates(
            ["level", "role_group", "_cell", x.columns[2]])
        ac = blocks.also_common == True  # noqa: E712
        return {"rows_with_line": int(blocks.also_common.notna().sum()), "also_common": int(ac.sum()),
                "also_common_unstable": int((ac & (blocks.line_stable == False)).sum()),  # noqa: E712
                "below_line_unstable": int(((blocks.also_common == False) & (blocks.line_stable == False)).sum())}  # noqa: E712
    before = cell_s[cell_s.group_size == "ok"]
    M["fallback"] = {"cells": int(posts.groupby(["role_group", "seniority"]).ngroups),
                     "cells_own_stats": int((posts.groupby(["role_group", "seniority"]).size() >= FV.MIN_POSTINGS).sum()),
                     "postings_in_fallback_cells": int(posts.groupby(["role_group", "seniority"]).size()
                                                       .loc[lambda s: s < FV.MIN_POSTINGS].sum()),
                     "role_groups_below_30": sorted(rl.groupby("role_group").size().loc[lambda s: s < FV.MIN_POSTINGS].index),
                     "skills_before": {"also_common": int((before.also_common == True).sum()),  # noqa: E712
                                       "also_common_unstable": int(((before.also_common == True) &  # noqa: E712
                                                                    (before.line_stable == False)).sum())},  # noqa: E712
                     "skills_after_distinct_blocks": unstable(rss), "families_after_distinct_blocks": unstable(rfs),
                     "count_rule": "distinct (level, role group, seniority or 'all', item): a role block reused by "
                                   "several small cells counts once"}
    print("fallback", json.dumps(M["fallback"]), flush=True)

    # 6. family x skill stats
    lk = pd.read_csv(DATA / "task_skill_links.csv", keep_default_na=False, dtype={"skill_id": str})
    tk = ment.rename(columns={"task_statement_id": "task_id"})[["task_id", "posting_id", "family_id"]].rename(
        columns={"family_id": "group_id"})
    lk = lk.drop(columns="group_id")
    ments["skill_id"] = ments.skill_id.astype(str)
    st = FV.pair_stats_fast(lk, tk, ments, TS.MIN_SUPPORT, TS.STABLE_RESAMPLES, TS.STABLE_SEED, TS.STABLE_SHARE)
    st = st.rename(columns={"group_id": "family_id"})
    num = st.lift != FV.PENDING
    st["shown"] = num & (pd.to_numeric(st.lift.where(num), errors="coerce") > 1) & (st.stable == True)  # noqa: E712
    st.merge(ments.drop_duplicates("skill_id")[["skill_id", "skill_name", "esco_id"]], on="skill_id", how="left").to_csv(
        DATA / "family_skill_stats.csv", index=False)
    sf = st[st.family_id.str.startswith("F")]
    M["family_skill"] = {"pairs": len(st), "pairs_families_only": len(sf), "support_ge_5": int(num.sum()),
                         "shown": int(st.shown.sum()), "shown_families_only": int(sf.shown.sum()),
                         "families_with_shown_skill": int(sf[sf.shown].family_id.nunique()),
                         "families_with_shown_skill_share": round(float(sf[sf.shown].family_id.nunique() / n_fam), 4),
                         "task_level_reference": {"pairs_shown": 118, "unique_tasks_with_shown_link": 84}}
    print("family_skill", M["family_skill"], flush=True)

    # 7. GWA check
    gwa_ids = {k: tasks.gwa_id[tasks.gwa.str.startswith(n)].iloc[0] for k, n in GWA_CHECK.items()}
    mt = ment.merge(tasks[["group_id", "gwa_id"]], on="group_id")
    overall = mt.sector.value_counts(normalize=True).round(4).to_dict()
    chk, ex = {}, []
    r7 = np.random.default_rng(CHECK_SEED)
    for k, g in gwa_ids.items():
        d = tasks[tasks.gwa_id == g]
        pick = sorted(r7.choice(len(d), min(10, len(d)), replace=False))
        for j in pick:
            row = d.iloc[j]
            ex.append({"gwa": k, "group_id": row.group_id, "task": row.task, "dwa": row.dwa, "iwa": row.iwa,
                       "score": row.iwa_score})
        chk[k] = {"gwa_id": g, "unique_tasks": len(d), "share_of_unique_tasks": round(len(d) / len(tasks), 4),
                  "top10_dwas": {f"{a} {info.dwa[a]}": int(n) for a, n in d.dwa_id.value_counts().head(10).items()},
                  "sector_split_mentions": mt[mt.gwa_id == g].sector.value_counts(normalize=True).round(4).to_dict(),
                  "median_score": round(float(d.iwa_score.median()), 4)}
    pd.DataFrame(ex).to_csv(DATA / "gwa_check_examples.csv", index=False)
    M["gwa_check"] = {"checks": chk, "overall_sector_split_mentions": overall, "seed": CHECK_SEED}
    print(json.dumps(M["gwa_check"], indent=1), flush=True)

    M["inputs"] = {f: {"path": f"data/processed/tasks_v1/{f}", "sha256": S.sha(DATA / f)} for f in
                   ("tasks.csv", "task_mentions.csv", "postings.csv", "task_skill_links.csv")}
    M["inputs"]["onet_manifest"] = "data/task_extraction/onet_mapping_v3_manifest.json (verify OK)"
    M["settings"] = {"model": {"id": MODELS["bge"][0], "revision": MODELS["bge"][1]}, "umap_dim": FV.UMAP_DIM,
                     "neighbours": FV.UMAP_NEIGHBOURS, "seed": FV.CLUSTER_SEED, "numba_threads": os.environ["NUMBA_NUM_THREADS"],
                     "min_samples": FA.MIN_SAMPLES, "subsets": FA.SUBSETS, "frac": FA.FRAC, "subset_seed": FA.SUBSET_SEED}
    (REPORT / "metrics.json").write_text(json.dumps(M, indent=1, default=str), encoding="utf-8")
    print("done", flush=True)


def summary():
    M = json.loads((REPORT / "metrics.json").read_text(encoding="utf-8"))
    f, fo, c, fb, fs, g = M["families"], M["family_onet"], M["cutoff"], M["fallback"], M["family_skill"], M["gwa_check"]
    L = ["# Task families v1 (2026-12-05)", "",
         "Source of every number: `metrics.json` in this folder (`scripts/task_families_v1.py`). Free, local, no API.",
         "Family labels and member tasks are in `data/processed/tasks_v1/families.csv` (gitignored).", "",
         "## 1-2. Families and selection", "",
         "| variant | families | noise share | median Jaccard | stable / pattern / weak / dissolved | median role families |",
         "|---|---|---|---|---|---|"]
    L += [f"| {v['variant']} | {v['families']} | {v['noise_share']} | {v['jaccard_median']} | {v['band_stable']} / "
          f"{v['band_pattern']} / {v['band_weak']} / {v['band_dissolved']} | {v['median_role_families']} |" for v in M["variants"]]
    L += ["", f"- Chosen: **{M['chosen']}**. {f['families']} families hold {f['tasks_in_families']} unique tasks "
          f"({f['mention_share_in_families']} of task mentions); {f['singletons']} one-task families.", "",
          "## 3. Family O*NET (vote of the members' top-1 IWA)",
          f"- Vote share quantiles (0/10/25/50/75/90/100%): {' / '.join(map(str, fo['vote_share_quantiles_0_10_25_50_75_90_100']))}.",
          f"- Embedding swap, same family IWA: {fo['swap_same_iwa_share']} (lower {fo['swap_same_iwa_lower']}); "
          f"task level {fo['task_level_same_iwa_this_rerun']} (reference {fo['task_level_reference']}).", "",
          f"## 4. \"Also common\" cut-off (provisional): **{c['chosen']}**", "",
          "| cut-off | median families per role group | median borderline share |", "|---|---|---|"]
    L += [f"| {r['cutoff']} | {r['median_families']} | {r['median_borderline_share']} |" for r in c["candidates"]]
    a, s = fb["skills_after_distinct_blocks"], fb["skills_before"]
    L += ["", "## 5. Seniority fallback",
          f"- {fb['cells_own_stats']} of {fb['cells']} role x seniority cells keep their own stats; "
          f"{fb['postings_in_fallback_cells']} postings use their role group's stats. Role groups below 30: "
          f"{', '.join(fb['role_groups_below_30'])}.",
          f"- Skills: before {s['also_common']} also common, {s['also_common_unstable']} unstable; after "
          f"{a['also_common']} also common, {a['also_common_unstable']} unstable (distinct blocks).", "",
          "## 6. Family x skill",
          f"- Pairs shown (support >= 5, lift > 1, stable): {fs['shown_families_only']} for families; families with >= 1 "
          f"shown skill {fs['families_with_shown_skill']} ({fs['families_with_shown_skill_share']}). Task level: "
          f"{fs['task_level_reference']['pairs_shown']} pairs.", "", "## 7. GWA check"]
    for k, v in g["checks"].items():
        L.append(f"- {v['gwa_id']}: {v['unique_tasks']} unique tasks, median score {v['median_score']}; sectors "
                 f"{v['sector_split_mentions']} (all tasks: {g['overall_sector_split_mentions']}). Verdict: "
                 f"{VERDICT.get(k, 'pending')}.")
    (REPORT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if "--summary" not in sys.argv:
        main()
    summary()
