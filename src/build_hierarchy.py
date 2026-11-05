"""Sprint 4 hierarchy over the HDBSCAN 374 leaf topics: 4 levels, 4 candidate cuts compared. No LLM or API calls.

    py src/build_hierarchy.py [--method average]    # structure, sizes, stability (+ ESCO purity if ESCO_DIR is set)
    set ESCO_DIR=C:\\path\\to\\esco_v1.2.1 & py src/build_hierarchy.py

Input (read only): the frozen snapshot + features made with Lochan's code (src/sprint4_lochan.py, pin 4389ed7).
Leaves = the 335 topics Lochan's screens left eligible; his 39 UNRESOLVED_EXCLUDED topics are listed with his reasons
(validity screen / Phase 2-3 audit, from his hierarchy_proposal_v1.csv) and not placed.
Method: one Ward agglomerative tree over the leaf centroids (Euclidean on unit vectors, so it follows cosine;
centroid = normalised mean of ASSIGNED member vectors, Lochan's topic_centroids.npy). Average linkage (cosine) is
also run and reported (`--method average`): it chains, leaving one giant top group plus singletons. Unlike Lochan's v1-v2.2 distance, ESCO is NOT part of the
distance, because ESCO is used to evaluate the result. Each cut = numbers of groups at L2 (parents), L3, L4 (top),
taken from the same tree, so the levels nest. Leaves are L1.
Stability per cut and level (AMI against the full tree, mean of 5):
  skill resample - each topic's centroid rebuilt from a random 80% of its assigned members (rng 0), tree rebuilt;
  topic subset   - a random 80% of the leaves (rng 1), tree rebuilt, AMI on the shared leaves.
ESCO purity per level (when ESCO_DIR holds skillsHierarchy_en.csv, broaderRelationsSkillPillar_en.csv,
skills_en.csv; Lochan's esco_levels.purity, unchanged): per group, the ESCO-linked assigned skills of its leaves
(reference_links verdict known_skill, ESCO source); mean purity over groups with >= 3 used links, at ESCO levels 1-3;
baseline = the same with group labels shuffled over those skills (20 times, group sizes kept).
Topic names from reports/sprint4_naming_v2/topic_names.csv are attached when present.
Output: reports/sprint4_hierarchy/ (cuts_summary.csv, stability.csv, hierarchy_<cut>.csv, excluded_topics.csv,
esco_purity.csv, report.md).
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.metrics import adjusted_mutual_info_score as ami

ROOT = Path(__file__).resolve().parent.parent
RUN = "hdbscan_10_umap10_ms1_2026-10-23"
SNAP = ROOT / f"data/processed/sprint4_input_{RUN}"
FEAT = ROOT / f"data/processed/sprint4_features_{RUN}"
LR = ROOT / f"lochan/reports/sprint4_naming/{RUN}"
NAMES = ROOT / "reports/sprint4_naming_v2/topic_names.csv"
OUT = ROOT / "reports/sprint4_hierarchy"
CUTS = {"A": (100, 30, 10), "B": (80, 25, 8), "C": (60, 20, 6), "D": (40, 12, 5)}
LEVELS = ("L2", "L3", "L4")
REPS, FRAC, SHUFFLES = 5, 0.8, 20


METHOD = "ward"


def tree(C):
    return linkage(C, method="ward") if METHOD == "ward" else linkage(C, method="average", metric="cosine")


def cut(Z, counts):
    return {lv: fcluster(Z, n, criterion="maxclust") for lv, n in zip(LEVELS, counts)}


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def main():
    global METHOD, OUT
    if "--method" in sys.argv:
        METHOD = sys.argv[sys.argv.index("--method") + 1]
    if METHOD != "ward":
        OUT = OUT / f"alt_{METHOD}"
    sys.path.insert(0, str(ROOT / "src"))
    from sprint4_lochan import pin
    pin()  # Lochan's worktree at the pinned commit; adds his src/ to the path (esco_levels)
    OUT.mkdir(parents=True, exist_ok=True)
    ids = pd.read_csv(FEAT / "topic_ids.csv").topic_id.tolist()
    C_all = np.load(FEAT / "topic_centroids.npy")
    states = pd.read_csv(LR / "hierarchy_proposal_v2_2/hierarchy_proposal.csv", keep_default_na=False)
    v1 = pd.read_csv(LR / "hierarchy_proposal_v1/hierarchy_proposal.csv", keep_default_na=False)
    excl = set(states.topic_id[states.placement_state == "UNRESOLVED_EXCLUDED"])
    leaves = [t for t in ids if t not in excl]
    C = C_all[[ids.index(t) for t in leaves]]
    assert len(leaves) + len(excl) == 374

    # members (assigned only) and vectors, to rebuild centroids
    skills = pd.read_csv(SNAP / "skills.csv", keep_default_na=False)
    X = np.load(SNAP / "vectors.npy")
    mem = pd.read_csv(SNAP / "memberships.csv", keep_default_na=False)
    mem = mem[mem.state == "assigned"].merge(skills, on="skill_key")
    rows_of = {t: g.vector_row.to_numpy() for t, g in mem.groupby("topic_id")}
    mine = unit(np.stack([X[rows_of[t]].mean(axis=0) for t in leaves]))
    assert np.allclose(mine, C, atol=1e-4), "centroids differ from Lochan's topic_centroids.npy"

    Z = tree(C)
    names = pd.read_csv(NAMES, keep_default_na=False).set_index("topic_id") if NAMES.exists() else None
    lnames = v1.set_index("topic_id").provisional_name
    full = {k: cut(Z, n) for k, n in CUTS.items()}

    # stability
    rng0, rng1 = np.random.default_rng(0), np.random.default_rng(1)
    skill_runs, topic_runs = [], []
    for _ in range(REPS):
        Cr = unit(np.stack([X[rng0.choice(r, max(1, int(round(FRAC * len(r)))), replace=False)].mean(axis=0)
                            for r in (rows_of[t] for t in leaves)]))
        skill_runs.append(tree(Cr))
        sub = np.sort(rng1.choice(len(leaves), int(FRAC * len(leaves)), replace=False))
        topic_runs.append((sub, tree(C[sub])))
    stab, summ = [], []
    for k, counts in CUTS.items():
        for lv, n in zip(LEVELS, counts):
            lab = full[k][lv]
            s1 = [ami(lab, cut(Zr, counts)[lv]) for Zr in skill_runs]
            s2 = [ami(lab[sub], cut(Zr, counts)[lv]) for sub, Zr in topic_runs]
            sizes = np.bincount(lab)[1:]
            coh = np.mean([float((C[lab == g] @ unit(C[lab == g].mean(axis=0))).mean()) for g in np.unique(lab)])
            summ.append({"cut": k, "level": lv, "groups": int(len(sizes)), "size_min": int(sizes.min()),
                         "size_median": float(np.median(sizes)), "size_max": int(sizes.max()),
                         "singleton_groups": int((sizes == 1).sum()),
                         "leaves_in_singletons_share": round(float((sizes == 1).sum() / len(leaves)), 3),
                         "mean_leaf_cos_to_group_centre": round(coh, 4),
                         "ami_skill_resample": round(float(np.mean(s1)), 4),
                         "ami_topic_subset": round(float(np.mean(s2)), 4)})
            stab += [{"cut": k, "level": lv, "kind": "skill_resample", "rep": i, "ami": round(a, 4)} for i, a in enumerate(s1)]
            stab += [{"cut": k, "level": lv, "kind": "topic_subset", "rep": i, "ami": round(a, 4)} for i, a in enumerate(s2)]
    summ = pd.DataFrame(summ)
    summ.to_csv(OUT / "cuts_summary.csv", index=False)
    pd.DataFrame(stab).to_csv(OUT / "stability.csv", index=False)

    # one file per cut: leaf -> L2 / L3 / L4 (group ids are per cut and level)
    for k in CUTS:
        h = pd.DataFrame({"topic_id": leaves, **{lv: [f"{k}{lv}_{g:03d}" for g in full[k][lv]] for lv in LEVELS}})
        h["lochan_name"] = h.topic_id.map(lnames)
        if names is not None:
            h = h.merge(names[["name", "flag"]].rename(columns={"name": "topic_name", "flag": "topic_flag"}),
                        left_on="topic_id", right_index=True, how="left")
        h.to_csv(OUT / f"hierarchy_{k}.csv", index=False)

    ex = v1[v1.topic_id.isin(excl)][["topic_id", "provisional_name", "validity_treatment", "audit_action",
                                     "placement_note", "n_assigned"]].rename(columns={"provisional_name": "lochan_name"})
    ex.to_csv(OUT / "excluded_topics.csv", index=False)

    # ESCO purity per level
    esco_dir = os.environ.get("ESCO_DIR")
    pur_md = ["ESCO purity: **pending** (set ESCO_DIR to the ESCO v1.2.1 CSV folder and re-run)."]
    if esco_dir and (Path(esco_dir) / "skillsHierarchy_en.csv").exists():
        import esco_levels as el
        level_of, parents, _, eskills = el.load(esco_dir)
        ref = pd.read_csv(SNAP / "reference_links.csv", keep_default_na=False)
        ref = ref[(ref.verdict == "known_skill") & ref.source.str.startswith("ESCO")].set_index("skill_key").ref_id
        lk = mem[mem.topic_id.isin(leaves) & mem.skill_key.isin(ref.index)][["skill_key", "topic_id"]].copy()
        lk["uri"] = lk.skill_key.map(ref)
        pos = {t: i for i, t in enumerate(leaves)}
        rngp = np.random.default_rng(0)
        prow = []

        def score(groups):
            by = pd.Series(lk.uri.to_numpy()).groupby(groups).apply(list).to_dict()
            p = {L: el.purity(by, L, level_of, parents, eskills).purity.dropna() for L in (1, 2, 3)}
            return {L: (float(v.mean()), len(v)) for L, v in p.items()}

        targets = [("L1 (leaves)", None, lk.topic_id.to_numpy())] + [
            (lv, k, full[k][lv][lk.topic_id.map(pos).to_numpy()]) for k in CUTS for lv in LEVELS]
        for lv, k, g in targets:
            obs = score(g)
            base = [score(rngp.permutation(g)) for _ in range(SHUFFLES)]
            for L in (1, 2, 3):
                b = float(np.mean([x[L][0] for x in base]))
                prow.append({"cut": k or "-", "level": lv, "esco_level": L, "groups_scored": obs[L][1],
                             "purity": round(obs[L][0], 4), "baseline": round(b, 4),
                             "purity_minus_baseline": round(obs[L][0] - b, 4)})
        pur = pd.DataFrame(prow)
        pur.to_csv(OUT / "esco_purity.csv", index=False)
        import hashlib
        hashes = [f"- `{f}` SHA-256 `{hashlib.sha256((Path(esco_dir) / f).read_bytes()).hexdigest()}`"
                  for f in ("skills_en.csv", "skillsHierarchy_en.csv", "broaderRelationsSkillPillar_en.csv")]
        ours = set(pd.read_csv(ROOT / "data/reference/esco_skills.csv", usecols=["uri"]).uri)
        theirs = pd.read_csv(Path(esco_dir) / "skills_en.csv", usecols=["conceptUri", "status", "modifiedDate"])
        rel = set(theirs[theirs.status == "released"].conceptUri)
        n_miss = int((~ref.isin(rel)).sum())
        # Cut rule: B unless its (purity - baseline) is > .03 below A's at any level
        d = pur[pur.cut.isin(["A", "B"])].pivot_table(index=["level", "esco_level"], columns="cut",
                                                       values="purity_minus_baseline")
        gap = float((d.A - d.B).max())
        chosen = "A" if gap > 0.03 else "B"
        pur_md = [f"ESCO files from `{esco_dir}` (Lochan's set; Lochan says v1.2.1, Rule E names v1.2).", "", *hashes, "",
                  f"Version check vs `data/reference/esco_skills.csv` (our v1.2 API pull, {len(ours)} skills): "
                  f"the files differ. Lochan's has {len(rel)} released skills; {len(ours & rel)} URIs shared, "
                  f"{len(ours - rel)} only in ours, {len(rel - ours)} only in Lochan's; latest modifiedDate "
                  f"{theirs.modifiedDate.max()[:10]}. So it is a newer release than ours, consistent with v1.2.1 "
                  f"(the CSVs do not state a version). {n_miss} of {len(ref)} ESCO-linked skills have a URI "
                  "not in Lochan's file and cannot be scored.", "",
                  "**Cut rule:** choose cut B unless its purity minus baseline is more than .03 below cut A's at "
                  "any level (L2-L4 x ESCO level 1-3); in that case choose A. Note: the rule was written "
                  "after a first purity run on the same files had been seen, so it is not pre-registered.", "",
                  f"**Rule result:** largest A-minus-B gap = {gap:.4f} -> **cut {chosen}**.", "",
                  pur.to_markdown(index=False)]

    md = ["# Sprint 4 hierarchy over the HDBSCAN 374 leaf topics (proposal, unreviewed)", "",
          f"Leaves: {len(leaves)} eligible topics; {len(excl)} excluded by Lochan's screens (`excluded_topics.csv`).",
          f"Tree: {METHOD} linkage over leaf centroids (ESCO not in the distance). Levels nest: "
          "L1 leaves -> L2 -> L3 -> L4.", "",
          "## Cuts: groups per level, sizes, cohesion, stability (AMI vs full tree, mean of 5)", "",
          summ.to_markdown(index=False), "", "## Excluded topics (Lochan's reasons)", "",
          ex.groupby(["validity_treatment", "audit_action"]).size().rename("topics").reset_index().to_markdown(index=False),
          "", "## ESCO purity per level", "", *pur_md, "",
          "Topic names: " + ("attached from `reports/sprint4_naming_v2/topic_names.csv`." if names is not None
                             else "pending (naming still running); Lochan's names are attached for reference."), ""]
    (OUT / "report.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
