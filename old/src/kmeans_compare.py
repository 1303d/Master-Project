"""Curves for the k-means K sweep, and the chosen-K report against HDBSCAN (Sprint 4). No LLM or API calls.

    py src/kmeans_compare.py                 # curves + metrics CSVs from src/kmeans_sweep.py results
    py src/kmeans_compare.py --k 200         # also: chosen-K assignments, 20 sample clusters, HDBSCAN comparison

ESCO links: each skill is matched to ESCO v1.2 (`data/reference/esco_skills.csv`, labels + alt labels) with
link_reference.link (exact, else bge-small cosine >= 0.85; attitudes >= 0.88), ESCO rows only; cached in
<out>/esco_links.csv. ESCO group = the matched concept's first `broader` concept in esco_skills.csv (the ESCO
hierarchy files with levels are not in this repo, so this is one level up from the matched concept, not a fixed
ESCO level). Coverage = share of clusters with >= 1 ESCO-linked member. Purity = per cluster with >= 2 linked
members, share of linked members in the cluster's most common ESCO group (mean over clusters, and pooled).
HDBSCAN reference: run hdbscan_10_umap10_ms1 (374 topics), Sprint 3 stability from canonical_v2/stability.csv.
"Close" noise skill: HDBSCAN noise skill whose cosine to its k-means centroid is >= the 25th percentile of HDBSCAN
members' cosine to their own topic centroid (as close as 3 in 4 real HDBSCAN members).
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
C2 = ROOT / "data/processed/sprint3_full_2026-10-22/canonical_v2"
EMB = C2 / "embeddings"
HDB = C2 / "clusters/hdbscan_10_umap10_ms1"
OUT = ROOT / "reports/sprint4_kmeans"


def curves(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    frames = {}
    for space in ["raw", "umap10"]:
        rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / space).glob("k*.json"))]
        if rows:
            d = pd.DataFrame(rows).sort_values("K")
            d.to_csv(out / f"metrics_{space}.csv", index=False)
            frames[space] = d
    st = pd.read_csv(C2 / "stability.csv").set_index("config").loc["hdbscan_10_ms1"]
    panels = [("inertia", "inertia (elbow)"), ("silhouette_cos_raw", "silhouette, cosine on 384-d"),
              ("davies_bouldin", "Davies-Bouldin (lower = better)"), ("calinski_harabasz", "Calinski-Harabasz"),
              ("seed_ami_mean", "AMI across 5 seeds"), ("sub_ami_mean", "AMI across five 80% subsets")]
    for space, d in frames.items():
        fig, ax = plt.subplots(2, 3, figsize=(14, 7.5))
        for a, (col, title) in zip(ax.flat, panels):
            a.plot(d.K, d[col], "o-", color="#2a6f97")
            if col in ("seed_ami_mean", "sub_ami_mean"):
                ref = st.seed_ami_mean if col == "seed_ami_mean" else st.sub_ami_mean
                a.axhline(ref, ls="--", color="#c44e52", label="HDBSCAN 374 (clustered skills only)")
                a.legend(fontsize=8)
            if col == "silhouette_cos_raw":
                a.axhline(0.0929, ls="--", color="#c44e52", label="HDBSCAN 374 (clustered only)")
                a.legend(fontsize=8)
            a.set_title(title, fontsize=10)
            a.set_xlabel("K")
            a.grid(alpha=.3)
        fig.suptitle(f"k-means K sweep, space = {space} (11,093 Sprint 3 skills)")
        fig.tight_layout()
        fig.savefig(out / f"curves_{space}.png", dpi=120)
        plt.close(fig)
        # elbow helper: relative inertia drop per +25 K
        d = d.assign(inertia_drop_per_25K=-d.inertia.diff() / d.inertia.shift() / (d.K.diff() / 25))
        print(f"\n{space}\n" + d[["K", "inertia", "inertia_drop_per_25K", "silhouette_cos_raw", "silhouette_space",
                                   "davies_bouldin", "calinski_harabasz", "seed_ami_mean", "sub_ami_mean",
                                   "size_min", "size_median", "size_max"]].round(4).to_string(index=False))
    return frames


def esco_links(keys, out):
    p = out / "esco_links.csv"
    if p.exists():
        return pd.read_csv(p, keep_default_na=False)
    from link_reference import link, reference
    ref = reference()
    ref = ref[ref.source.str.startswith("ESCO")]
    lk = link(keys, ref, 0.85, 0.88)
    esco = pd.read_csv(ROOT / "data/reference/esco_skills.csv").fillna("")
    lk["linked"] = lk.verdict.isin(["known_skill", "trait"])
    lk["esco_group"] = np.where(lk.linked, lk.ref_id.map(esco.set_index("uri").broader).fillna(""), "")
    lk.to_csv(p, index=False)
    return lk


def esco_scores(labels, linked, group):
    d = pd.DataFrame({"c": labels, "linked": linked, "g": group})
    d = d[d.c >= 0]
    cov = d.groupby("c").linked.any().mean()
    lg = d[d.linked & (d.g != "")]
    per = lg.groupby("c").g.agg(lambda s: (len(s), s.value_counts().iloc[0]))
    per = per[per.map(lambda t: t[0] >= 2)]
    pur_mean = float(np.mean([b / a for a, b in per])) if len(per) else np.nan
    pur_pool = float(sum(b for a, b in per) / sum(a for a, b in per)) if len(per) else np.nan
    return cov, pur_mean, pur_pool, len(per)


def centroid_cos(X, labels):
    cos = np.full(len(X), np.nan)
    for c in np.unique(labels[labels >= 0]):
        m = labels == c
        v = X[m].mean(axis=0)
        cos[m] = X[m] @ (v / np.linalg.norm(v))
    return cos


def chosen(k, space, out):
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_mutual_info_score as ami
    from cluster_stability import topic_jaccard

    X = np.load(EMB / "vectors.npy")
    idx = pd.read_csv(EMB / "skill_index.csv", keep_default_na=False)
    km = np.load(out / space / f"labels_k{k}.npy")
    hd = pd.read_csv(HDB / "assignments.csv", keep_default_na=False)
    assert (hd.vector_row.to_numpy() == idx.vector_row.to_numpy()).all()
    hd = hd.cluster.to_numpy()
    lk = esco_links(idx.skill_key.tolist(), out).set_index("skill").reindex(idx.skill_key)
    linked, group = lk.linked.fillna(False).astype(bool).to_numpy(), lk.esco_group.fillna("").to_numpy()

    kc, hc = centroid_cos(X, km), centroid_cos(X, hd)
    a = idx.assign(kmeans=km, hdbscan=hd, cos_to_centroid=kc.round(4), esco_linked=linked, esco_group=group)
    a.to_csv(out / f"assignments_{space}_k{k}.csv", index=False)

    # 20 random clusters, 10 members closest to the centroid
    rng = np.random.default_rng(0)
    rows = []
    for c in sorted(rng.choice(k, 20, replace=False)):
        m = a[a.kmeans == c].sort_values("cos_to_centroid", ascending=False)
        rows.append({"cluster": int(c), "size": len(m), "mentions": int(m.mention_count.sum()),
                     "mean_cos": round(float(m.cos_to_centroid.mean()), 3),
                     "hdbscan_noise_share": round(float((m.hdbscan == -1).mean()), 3),
                     "top10_closest": "; ".join(m.display_label.head(10))})
    pd.DataFrame(rows).to_csv(out / f"sample_clusters_{space}_k{k}.csv", index=False)

    # per-topic Jaccard on five 80% subsets (as cluster_stability.py), for the chosen K
    if space == "raw":
        V = X
    else:
        from cluster_skills import reduce, sha256
        V = reduce(X, sha256(EMB / "vectors.npy"), C2 / "clusters", 10)
    r2 = np.random.default_rng(0)
    subs = []
    for _ in range(5):
        ii = np.sort(r2.choice(len(V), int(0.8 * len(V)), replace=False))
        subs.append((ii, KMeans(k, n_init=10, random_state=0).fit(V[ii]).labels_))
    tj = topic_jaccard(km, subs)

    st = pd.read_csv(C2 / "stability.csv").set_index("config").loc["hdbscan_10_ms1"]
    m = json.loads((out / space / f"k{k}.json").read_text(encoding="utf-8"))
    mentions = idx.mention_count.to_numpy()
    noise = hd == -1
    thr = np.nanpercentile(hc[~noise], 25)
    ksz, hsz = np.bincount(km), np.bincount(hd[~noise])
    kcoh = pd.Series(kc).groupby(km).mean()
    hmed = pd.Series(hc[~noise]).groupby(hd[~noise]).mean().median()
    ke, he = esco_scores(km, linked, group), esco_scores(hd, linked, group)
    from sklearn.metrics import silhouette_score
    rows = [("topics", k, 374),
            ("skills clustered (share)", 1.0, round(float((~noise).mean()), 4)),
            ("mentions covered (share)", 1.0, round(float(mentions[~noise].sum() / mentions.sum()), 4)),
            ("AMI across seeds", round(m["seed_ami_mean"], 4), f"{st.seed_ami_mean} (clustered only)"),
            ("AMI across 80% subsets", round(m["sub_ami_mean"], 4), f"{st.sub_ami_mean} (clustered only)"),
            ("topic Jaccard, median", round(float(tj.median()), 4), st.topic_jacc_median),
            ("topics stable (Jaccard >= .75)", round(float((tj >= .75).mean()), 4), st.topics_stable_share),
            ("topics dissolved (Jaccard < .5)", round(float((tj < .5).mean()), 4), st.topics_dissolved_share),
            ("silhouette, cosine 384-d", round(m["silhouette_cos_raw"], 4),
             round(float(silhouette_score(X[~noise], hd[~noise], metric="cosine")), 4)),
            ("mean cosine to own centroid", round(float(np.nanmean(kc)), 4), round(float(np.nanmean(hc)), 4)),
            ("ESCO coverage (clusters with >= 1 linked)", round(ke[0], 4), round(he[0], 4)),
            ("ESCO purity, mean over clusters", round(ke[1], 4), round(he[1], 4)),
            ("ESCO purity, pooled", round(ke[2], 4), round(he[2], 4)),
            ("clusters scored for purity (>= 2 linked)", ke[3], he[3]),
            ("cluster size min / median / max", f"{ksz.min()} / {np.median(ksz):g} / {ksz.max()}",
             f"{hsz.min()} / {np.median(hsz):g} / {hsz.max()}"),
            ("clusters with < 10 skills", int((ksz < 10).sum()), int((hsz < 10).sum())),
            ("clusters with > 100 skills", int((ksz > 100).sum()), int((hsz > 100).sum()))]
    comp = pd.DataFrame(rows, columns=["measure", f"kmeans_{space}_k{k}", "hdbscan_374"])
    comp.to_csv(out / f"comparison_{space}_k{k}.csv", index=False)
    ncl = noise & (kc >= thr)
    ncoh = noise & (kcoh.reindex(km).to_numpy() >= hmed)
    nz = {"hdbscan_noise_skills": int(noise.sum()),
          "close_threshold_cos": round(float(thr), 4),
          "noise_close_to_kmeans_centroid": int(ncl.sum()),
          "noise_in_kmeans_clusters_as_cohesive_as_median_hdbscan_topic": int(ncoh.sum()),
          "hdbscan_median_topic_cohesion": round(float(hmed), 4),
          "kmeans_clusters_that_are_mostly_noise(>50%)": int((pd.Series(noise).groupby(km).mean() > .5).sum()),
          "ami_kmeans_vs_hdbscan_on_clustered": round(float(ami(km[~noise], hd[~noise])), 4)}
    (out / f"noise_{space}_k{k}.json").write_text(json.dumps(nz, indent=1), encoding="utf-8")
    print(comp.to_string(index=False))
    print(json.dumps(nz, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--k", type=int)
    ap.add_argument("--space", choices=["raw", "umap10"], default="raw")
    args = ap.parse_args()
    curves(args.out)
    if args.k:
        chosen(args.k, args.space, args.out)


if __name__ == "__main__":
    main()
