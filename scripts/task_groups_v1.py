"""Task groups v1 (2026-12-05): Option A (IWA groups) vs Option B (consensus families), fair comparison, then the
chosen option's cut-off, group x skill stats and tables. Free, local, no API. The families outputs stay as they are
("failed stability").

  python scripts/task_groups_v1.py             # all steps, then the summary
  python scripts/task_groups_v1.py --summary   # summary.md from metrics.json only

UMAP/HDBSCAN labels of every subset run are cached in data/processed/tasks_v1/subset_runs/ (gitignored).
The seed-0 bge runs re-make the families' mcs10 subset runs (same seeds, numba pinned to 1 thread); the script stops
when they do not reproduce the families' median Jaccard.
Outputs: data/processed/tasks_v1/{task_groups, role_group_stats, group_skill_stats, group_representatives}.csv
(gitignored) and reports/task_taxonomy/tasks_v1_groups/ (metrics.json + summary.md: IDs and numbers only).
"""
from __future__ import annotations

import os

os.environ.setdefault("NUMBA_NUM_THREADS", "1")

import json, sys  # noqa: E401,E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import task_families_v1 as TFam  # noqa: E402
import task_taxonomy_full_v1 as TF  # noqa: E402
import task_taxonomy_onet_v3 as OT  # noqa: E402
import task_taxonomy_slice as S  # noqa: E402
from task_taxonomy import families as FA, full_v1 as FV, groups as GR, onet_map as O, onet_v3 as V3  # noqa: E402
from task_taxonomy import task_skill as TS  # noqa: E402
from task_taxonomy.embed import MODELS, encoder  # noqa: E402

DATA = TF.DATA
REPORT = ROOT / "reports/task_taxonomy/tasks_v1_groups"
CACHE = DATA / "subset_runs"
MCS = FA.VARIANTS["mcs10"]
FAMILIES_JACCARD = 0.3903          # reports/task_taxonomy/tasks_v1_families/metrics.json, variants[mcs10]


def subsets(n, seed):
    rng = np.random.default_rng(seed)
    return [np.sort(rng.choice(n, int(FA.FRAC * n), replace=False)) for _ in range(FA.SUBSETS)]


def runs(vec, idxs, tag):
    out = []
    for k, i in enumerate(idxs):
        f = CACHE / f"{tag}_{k:02d}.npy"
        if not f.exists():
            np.save(f, TFam.hdb(TFam.reduce(vec[i]), MCS))
        out.append((i, np.load(f)))
        print(tag, k + 1, flush=True)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if OT.verify():
        sys.exit("STOP: O*NET v3 manifest differs")
    REPORT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    tasks = pd.read_csv(DATA / "tasks.csv", keep_default_na=False).sort_values("group_id").reset_index(drop=True)
    ment = pd.read_csv(DATA / "task_mentions.csv", keep_default_na=False)
    posts = pd.read_csv(DATA / "postings.csv", keep_default_na=False)
    tmap = pd.read_csv(DATA / "task_onet_map.csv", keep_default_na=False)
    fam = pd.read_csv(DATA / "task_family_map.csv", keep_default_na=False).set_index("group_id").family_id
    n = len(tasks)
    gi = pd.Series(np.arange(n), index=tasks.group_id)
    M = {"unique_tasks": n, "task_mentions": len(ment), "open_postings": len(posts)}

    # ---- Option B: consensus over the mcs10 subset runs (bge, seed 0 = the families' runs)
    vb = encoder("bge")(list(tasks.task))
    full = np.load(CACHE / "bge_full.npy") if (CACHE / "bge_full.npy").exists() else TFam.hdb(TFam.reduce(vb), MCS)
    np.save(CACHE / "bge_full.npy", full)
    fam_lab = np.array([int(f[1:]) if f.startswith("F") else -1 for f in fam.reindex(tasks.group_id)])
    rb = runs(vb, subsets(n, FA.SUBSET_SEED), "bge_s0")
    repro = round(float(FA.subset_jaccard(full, rb).median()), 4)
    M["reproduce_families"] = {"full_labels_identical": bool((full == fam_lab).all()), "subset_jaccard_median": repro,
                               "families_value": FAMILIES_JACCARD}
    print("reproduce", M["reproduce_families"], flush=True)
    if not M["reproduce_families"]["full_labels_identical"] or repro != FAMILIES_JACCARD:
        (REPORT / "metrics.json").write_text(json.dumps(M, indent=1), encoding="utf-8")
        sys.exit("STOP: the families' subset runs are not reproduced")
    lab_b, info_b = GR.coassoc_groups(n, rb)
    new = runs(vb, subsets(n, GR.NEW_SUBSET_SEED), "bge_s20261206")
    tj = FA.subset_jaccard(lab_b, new)
    vm = encoder("minilm")(list(tasks.task))
    rm = runs(vm, subsets(n, FA.SUBSET_SEED), "minilm_s0")
    lab_bm, info_bm = GR.coassoc_groups(n, rm)
    M["option_B"] = {**info_b, "tasks_in_groups": int((lab_b >= 0).sum()),
                     "size_quantiles_0_25_50_75_100": [int(x) for x in pd.Series(np.bincount(lab_b[lab_b >= 0]))
                                                       .quantile([0, .25, .5, .75, 1])],
                     "new_subset_test": {"seed": GR.NEW_SUBSET_SEED, "runs": FA.SUBSETS,
                                         "jaccard_median": round(float(tj.median()), 4),
                                         "bands": {b: round(float((tj.map(FA.band) == b).mean()), 4) for _, b in FA.BANDS}},
                     "minilm_consensus": info_bm}
    print("B", M["option_B"], flush=True)

    # ---- Option A: per mention, the top-1 IWA of its (unique task, role group) row; swap = re-ranked per model
    t1 = tmap[tmap["rank"] == 1].reset_index(drop=True)
    onet = O.load_onet(S.ONET)
    dwas, links = onet["dwas"], onet["links"]
    sets = {k: set(d.soc) for k, d in pd.read_csv(OT.ROLE_MAP_V2, dtype=str).groupby("role_group")}
    sc = {m: TF.onet_scores(list(tasks.task), onet, m) for m in ("bge", "minilm")}
    idx = t1.group_id.map(gi).to_numpy()
    B = V3.bonus_matrix(list(t1.role_group), sets, links, list(dwas.dwa_id)).astype(np.float32)
    ra = {"main": TF.rank_chunked((sc["bge"] + sc["minilm"]) / 2, idx, B, dwas),
          "minilm_only": TF.rank_chunked(sc["minilm"], idx, B, dwas), "bge_only": TF.rank_chunked(sc["bge"], idx, B, dwas)}
    M["option_A"] = {"rerun_matches_saved_top1": round(float(np.mean(ra["main"].iwa_id.to_numpy() == t1.iwa_id.to_numpy())), 4)}
    key = pd.MultiIndex.from_arrays([t1.group_id, t1.role_group])
    mkey = pd.MultiIndex.from_arrays([ment.group_id, ment.role_group])
    ment["iwa_id"] = pd.Series(t1.iwa_id.values, index=key).reindex(mkey).to_numpy()
    for s in ("minilm_only", "bge_only"):
        ment[f"iwa_{s}"] = pd.Series(ra[s].iwa_id.values, index=key).reindex(mkey).to_numpy()
    ment["cons"] = lab_b[ment.group_id.map(gi).to_numpy()]
    ment["cons_minilm"] = lab_bm[ment.group_id.map(gi).to_numpy()]
    ment["cons_id"] = np.where(ment.cons >= 0, "C" + ment.cons.astype(str).str.zfill(4), "")

    # ---- fair comparison
    def compare(found, item, swap_keep):
        ov = GR.top10_overlap(found, posts, item)
        gp = found.groupby(item).posting_id.nunique()
        cov = float(found[item].map(gp).ge(GR.MIN_GROUP_POSTINGS).sum() / len(ment))
        use = FA.families_per_role(found.rename(columns={item: "family_id"}), posts)
        return {"top10_overlap_median": round(float(ov.median()), 4), "top10_overlap_per_role": ov.round(4).to_dict(),
                "swap_keep_mentions": swap_keep, "coverage_mentions_in_groups_ge_5_postings": round(cov, 4),
                "usefulness": float(use.median()), "groups_ge_10pct_per_role": use.astype(int).to_dict(),
                "groups": int(found[item].nunique())}
    fa = ment[["posting_id", "iwa_id"]]
    keep_a = {s: round(float((ment.iwa_id == ment[f"iwa_{s}"]).mean()), 4) for s in ("minilm_only", "bge_only")}
    cA = compare(fa, "iwa_id", {"per_swap": keep_a, "lower": min(keep_a.values())})
    fb = ment[ment.cons >= 0][["posting_id", "cons_id"]]
    wb = ment.group_id.value_counts().reindex(tasks.group_id).to_numpy()
    kb = round(GR.keep_share(lab_b, lab_bm, wb), 4)
    kb_g = round(GR.keep_share(lab_b[lab_b >= 0], lab_bm[lab_b >= 0], wb[lab_b >= 0]), 4)
    cB = compare(fb, "cons_id", {"all_mentions": kb, "mentions_in_groups_only": kb_g, "lower": kb})
    table = pd.DataFrame([{"option": "A", **cA}, {"option": "B", **cB}])
    chosen = GR.select(table)
    M["comparison"] = {"A": cA, "B": cB, "chosen": chosen,
                       "rule": "higher median role top-10 overlap among options with usefulness >= 10; tie within "
                               "0.02 -> A; none -> STOP"}
    print(table[["option", "top10_overlap_median", "coverage_mentions_in_groups_ge_5_postings", "usefulness",
                 "groups"]].to_string(index=False), "\nswap", cA["swap_keep_mentions"], cB["swap_keep_mentions"],
          "\nchosen", chosen, flush=True)
    if chosen is None:
        (REPORT / "metrics.json").write_text(json.dumps(M, indent=1, default=str), encoding="utf-8")
        sys.exit("STOP: neither option has usefulness >= 10")

    # ---- chosen option: cut-off, fallback stats, group x skill, tables
    col = "iwa_id" if chosen == "A" else "cons_id"
    found = ment[ment[col] != ""][["posting_id", col]].rename(columns={col: "task_group"})
    rl = posts.assign(seniority="all")
    ct = GR.cutoff_table(found, rl, "task_group", FA.CUTOFFS)
    cut = FA.choose_cutoff(ct)
    M["cutoff"] = {"candidates": ct.to_dict("records"), "chosen": cut, "status": "provisional, pending the user's "
                   "confirmation", "rule": "lowest median borderline share among cut-offs with a median of >= 5 groups "
                   "per role group (role groups with >= 30 postings); tie -> higher"}
    print(ct.drop(columns=["above_per_role", "borderline_per_role"]).to_string(), "->", cut, flush=True)
    line = cut if cut == cut else FV.LINE
    rgs = FA.with_fallback(FV.role_stats(found, posts, "task_group", line=line),
                           FV.role_stats(found, rl, "task_group", line=line), posts, FV.MIN_POSTINGS)
    rgs.to_csv(DATA / "role_group_stats.csv", index=False)
    ments = S.skill_mentions(set(posts.posting_id))
    ments["skill_id"] = ments.skill_id.astype(str)
    lk = pd.read_csv(DATA / "task_skill_links.csv", keep_default_na=False, dtype={"skill_id": str}).drop(columns="group_id")
    tk = ment.rename(columns={"task_statement_id": "task_id"})
    tk = tk[tk[col] != ""][["task_id", "posting_id", col]].rename(columns={col: "group_id"})
    st = FV.pair_stats_fast(lk[lk.task_id.isin(tk.task_id)], tk, ments, TS.MIN_SUPPORT, TS.STABLE_RESAMPLES,
                            TS.STABLE_SEED, TS.STABLE_SHARE).rename(columns={"group_id": "task_group"})
    num = st.lift != FV.PENDING
    st["shown"] = num & (pd.to_numeric(st.lift.where(num), errors="coerce") > 1) & (st.stable == True)  # noqa: E712
    st.merge(ments.drop_duplicates("skill_id")[["skill_id", "skill_name", "esco_id"]], on="skill_id", how="left").to_csv(
        DATA / "group_skill_stats.csv", index=False)
    ng = int(found.task_group.nunique())
    M["group_skill"] = {"pairs": len(st), "support_ge_5": int(num.sum()), "shown": int(st.shown.sum()),
                        "groups": ng, "groups_with_shown_skill": int(st[st.shown].task_group.nunique()),
                        "groups_with_shown_skill_share": round(float(st[st.shown].task_group.nunique() / ng), 4),
                        "reference": {"task_level_pairs_shown": 118, "families_pairs_shown": 296,
                                      "families_share_with_shown": 0.3294}}
    print("group_skill", M["group_skill"], flush=True)
    rep = GR.representatives(ment[ment[col] != ""].rename(columns={col: "task_group"}), "task_group")
    rep["wording"] = rep.group_id.map(tasks.set_index("group_id").task)
    rep.to_csv(DATA / "group_representatives.csv", index=False)
    tg = ment[["task_statement_id", "posting_id", "role_group", "group_id", "iwa_id", "cons_id"]].rename(
        columns={"cons_id": "consensus_id"})
    tg["task_group"] = tg["iwa_id" if chosen == "A" else "consensus_id"]
    tg.to_csv(DATA / "task_groups.csv", index=False)
    iw = dwas.drop_duplicates("iwa_id").set_index("iwa_id")
    gp = found.groupby("task_group").posting_id.nunique()
    M["groups_chosen"] = {"option": chosen, "groups": ng, "groups_ge_5_postings": int((gp >= 5).sum()),
                          "representative_rows": len(rep),
                          "top10_by_postings": {f"{k} {iw.iwa[k] if chosen == 'A' else ''}".strip(): int(v)
                                                for k, v in gp.sort_values(ascending=False).head(10).items()}}
    M["settings"] = {"coassoc": GR.COASSOC, "min_members": GR.MIN_MEMBERS, "boot": GR.BOOT, "boot_seed": GR.BOOT_SEED,
                     "top": GR.TOP, "mcs": MCS, "min_samples": FA.MIN_SAMPLES, "subsets": FA.SUBSETS,
                     "numba_threads": os.environ["NUMBA_NUM_THREADS"],
                     "models": {k: {"id": a, "revision": r} for k, (a, r) in MODELS.items() if k in ("bge", "minilm")}}
    M["inputs"] = {f: {"path": f"data/processed/tasks_v1/{f}", "sha256": S.sha(DATA / f)} for f in
                   ("tasks.csv", "task_mentions.csv", "postings.csv", "task_onet_map.csv", "task_family_map.csv",
                    "task_skill_links.csv")}
    (REPORT / "metrics.json").write_text(json.dumps(M, indent=1, default=str), encoding="utf-8")
    print("done", flush=True)


def summary():
    M = json.loads((REPORT / "metrics.json").read_text(encoding="utf-8"))
    c, b = M["comparison"], M["option_B"]
    L = ["# Task groups v1: IWA groups (A) vs consensus families (B) (2026-12-05)", "",
         "Source of every number: `metrics.json` in this folder (`scripts/task_groups_v1.py`). Free, local, no API.",
         "The task families (`../tasks_v1_families/`) are kept as they are: failed stability.", "",
         f"Reproduced the families' subset runs: full labels identical {M['reproduce_families']['full_labels_identical']}, "
         f"median Jaccard {M['reproduce_families']['subset_jaccard_median']}.", "",
         "## Fair comparison", "", "| metric | A: IWA groups | B: consensus families |", "|---|---|---|",
         f"| 1. median role top-10 overlap | {c['A']['top10_overlap_median']} | {c['B']['top10_overlap_median']} |",
         f"| 2. mentions keeping their group (swap) | {c['A']['swap_keep_mentions']['lower']} | "
         f"{c['B']['swap_keep_mentions']['lower']} |",
         f"| 3. mentions in a group with >= 5 postings | {c['A']['coverage_mentions_in_groups_ge_5_postings']} | "
         f"{c['B']['coverage_mentions_in_groups_ge_5_postings']} |",
         f"| 4. median groups per role with share >= 0.10 | {c['A']['usefulness']} | {c['B']['usefulness']} |",
         f"| groups | {c['A']['groups']} | {c['B']['groups']} |", "",
         f"Chosen: **Option {c['chosen']}** (rule: {c['rule']}).", "",
         f"Option B detail: {b['groups']} consensus groups, {b['tasks_in_groups']} tasks in groups; new subset test "
         f"(seed {b['new_subset_test']['seed']}): median Jaccard {b['new_subset_test']['jaccard_median']}, bands "
         f"{b['new_subset_test']['bands']}.", ""]
    if "cutoff" in M:
        ct, gs = M["cutoff"], M["group_skill"]
        L += [f"## \"Also common\" cut-off (provisional): **{ct['chosen']}**", "",
              "| cut-off | median groups per role group | median borderline share |", "|---|---|---|"]
        L += [f"| {r['cutoff']} | {r['median_families']} | {r['median_borderline_share']} |" for r in ct["candidates"]]
        L += ["", "## Group x skill",
              f"- Pairs shown (support >= 5, lift > 1, stable): {gs['shown']}; groups with >= 1 shown skill "
              f"{gs['groups_with_shown_skill']} of {gs['groups']} ({gs['groups_with_shown_skill_share']}).", ""]
    (REPORT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if "--summary" not in sys.argv:
        main()
    summary()
