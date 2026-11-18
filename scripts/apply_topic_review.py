"""Apply the LLM topic review to the kept run (name + evidence) and rebuild Sprint 4 (method fixed in data/eval/LOG.md).

  python scripts/apply_topic_review.py --dry-run   # split + naming cost projection, no API call
  python scripts/apply_topic_review.py             # split, name the split parts, hierarchy, noise flags

Inputs (local): <run>/review_flagged_topics_FINAL.xlsx (final_verdict, new_name), <run>/review_unmatched_sample_FINAL.xlsx
(final), canonical_ev/ (embeddings, clusters/hdbscan_10_umap10_ms1), sprint4_ev/topic_names.csv.
keep -> unchanged; rename -> new_name; split -> k-means (seed 42, n_init 10) on the member vectors, k in {2,3,4} with the
best cosine silhouette among k whose parts all have >= 5 skills (none -> kept, noted). Split parts get new cluster ids
(1000 + 10 * old id + part) and are the only topics renamed (claude-sonnet-5-5 via scripts/sprint4_3s.py, go if < $1).
Outputs: canonical_ev/clusters/reviewed/assignments.csv, canonical_ev/library_3s_reviewed/, <run>/sprint4_ev_reviewed/,
reports/sprint4_3s_ev_reviewed/ (summary, topics_hierarchy.csv, split_log.csv).
"""
import argparse, subprocess, sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sprint4_3s as S4  # noqa: E402

RUN = S4.RUN
C = RUN / "canonical_ev"
SRC = C / "clusters/hdbscan_10_umap10_ms1"
DST = C / "clusters/reviewed"
LIB = C / "library_3s_reviewed"
MIN_PART, KS, SEED = 5, (2, 3, 4), 42


def split_topics(a, vec, verdict):
    a = a.copy()
    log = []
    for tid in verdict[verdict.final_verdict == "split"].topic_id:
        t = int(tid[1:])
        idx = a.index[a.cluster == t]
        v = vec[a.loc[idx, "vector_row"].to_numpy()]
        best = None
        for k in KS:
            if len(idx) < k * MIN_PART:
                continue
            lab = KMeans(n_clusters=k, random_state=SEED, n_init=10).fit_predict(v)
            if np.bincount(lab).min() < MIN_PART:
                continue
            s = silhouette_score(v, lab, metric="cosine")
            if best is None or s > best[0]:
                best = (s, k, lab)
        if best is None:
            log.append((tid, len(idx), 0, np.nan, "not split: no k with all parts >= 5"))
            continue
        s, k, lab = best
        a.loc[idx, "cluster"] = 1000 + 10 * t + lab
        log.append((tid, len(idx), k, round(s, 4), "split"))
    return a, pd.DataFrame(log, columns=["topic_id", "n_members", "k", "silhouette", "status"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    verdict = pd.read_excel(RUN / "review_flagged_topics_FINAL.xlsx")
    assert verdict.final_verdict.isin(["keep", "split", "rename", "merge-into"]).all()
    a = pd.read_csv(SRC / "assignments.csv", keep_default_na=False)
    vec = np.load(C / "embeddings/vectors.npy")
    new, log = split_topics(a, vec, verdict)
    DST.mkdir(parents=True, exist_ok=True)
    new.to_csv(DST / "assignments.csv", index=False)
    S4.REP = ROOT / "reports/sprint4_3s_ev_reviewed"
    S4.REP.mkdir(parents=True, exist_ok=True)
    log.to_csv(S4.REP / "split_log.csv", index=False)
    n_parts = new.loc[new.cluster >= 1000, "cluster"].nunique()
    print(f"split {int((log.status == 'split').sum())} topics into {n_parts} parts; not split: "
          f"{int((log.status != 'split').sum())}; topics {a[a.cluster >= 0].cluster.nunique()} -> "
          f"{new[new.cluster >= 0].cluster.nunique()}")

    if not (LIB / "library.csv").exists():
        subprocess.run([sys.executable, str(ROOT / "src/build_library.py"), "--mentions", str(RUN / "prepared_mentions.csv"),
                        "--aliases", str(C / "aliases.csv"), "--run", str(DST), "--out-dir", str(LIB),
                        "--sectors", str(ROOT / "data/batch/batch3s_2000_ids.csv")], check=True)

    # carried-over names: every topic not split (rename -> new_name); split parts are named by Sonnet
    old = pd.read_csv(RUN / "sprint4_ev/topic_names.csv", keep_default_na=False)
    split_ids = set(log.topic_id[log.status == "split"])
    carry = old[~old.topic_id.isin(split_ids)].copy()
    ren = verdict[verdict.final_verdict == "rename"].set_index("topic_id").new_name
    carry.loc[carry.topic_id.isin(ren.index), "name"] = carry.topic_id.map(ren)
    carry["review"] = carry.topic_id.map(verdict.set_index("topic_id").final_verdict).fillna("not flagged")
    S4.C, S4.CL, S4.LIB = C, DST, LIB
    S4.OUT, S4.RUN_ID, S4.MAX_USD = RUN / "sprint4_ev_reviewed", "sprint4_3s_naming_ev_reviewed", 1.0
    S4.ONLY = {S4.tid(t) for t in new.loc[new.cluster >= 1000, "cluster"].unique()}
    S4.CARRY = carry
    S4.name(argparse.Namespace(dry_run=args.dry_run))
    if args.dry_run:
        return
    S4.hierarchy(argparse.Namespace())

    # noise flags from the unmatched review (rule E: flag only, never drop)
    un = pd.read_excel(RUN / "review_unmatched_sample_FINAL.xlsx")
    noise = set(un.loc[un.final == "noise", "skill"])
    sk = pd.read_csv(S4.OUT / "skill_membership.csv", keep_default_na=False)
    sk["review_noise_flag"] = sk.skill_key.isin(noise)
    sk.to_csv(S4.OUT / "skill_membership.csv", index=False)
    pd.DataFrame({"skill_key": sorted(noise), "review_noise_flag": True}).to_csv(S4.OUT / "review_noise_flags.csv", index=False)
    print(f"noise flags: {len(noise)} skills ({int(sk.review_noise_flag.sum())} sit in topics, rest are HDBSCAN noise)")


if __name__ == "__main__":
    main()
