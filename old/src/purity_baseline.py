"""ESCO purity minus a random baseline with the same cluster sizes (Sprint 4). No LLM or API calls.

    py src/purity_baseline.py                       # UMAP-10 k-means K 200, 250, 350 and HDBSCAN 374

Purity rises with the number of clusters almost by itself (small clusters are purer by chance). The baseline shuffles
the cluster labels over the same skills (20 random permutations, rng 0), which keeps every cluster's size, and
scores ESCO purity exactly as src/kmeans_compare.py does. For HDBSCAN only the clustered skills are shuffled (noise
stays noise). Reads reports/sprint4_kmeans/assignments_umap10_k<K>.csv; writes purity_baseline.csv there.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from kmeans_compare import OUT, esco_scores

KS = [200, 250, 350]
SHUFFLES = 20


def row(name, labels, linked, group, rng):
    cov, pm, pp, n = esco_scores(labels, linked, group)
    base_m, base_p = [], []
    on = labels >= 0
    for _ in range(SHUFFLES):
        sh = labels.copy()
        sh[on] = rng.permutation(labels[on])
        _, bm, bp, _ = esco_scores(sh, linked, group)
        base_m.append(bm)
        base_p.append(bp)
    return {"clustering": name, "clusters": int(len(np.unique(labels[on]))), "scored_clusters": n,
            "purity_mean": round(pm, 4), "baseline_mean": round(float(np.mean(base_m)), 4),
            "baseline_sd": round(float(np.std(base_m)), 4), "purity_minus_baseline": round(pm - np.mean(base_m), 4),
            "purity_pooled": round(pp, 4), "baseline_pooled": round(float(np.mean(base_p)), 4),
            "pooled_minus_baseline": round(pp - np.mean(base_p), 4)}


def main():
    rng = np.random.default_rng(0)
    rows = []
    for k in KS:
        a = pd.read_csv(OUT / f"assignments_umap10_k{k}.csv", keep_default_na=False)
        linked, group = a.esco_linked.astype(str).eq("True").to_numpy(), a.esco_group.to_numpy()
        rows.append(row(f"kmeans_umap10_k{k}", a.kmeans.to_numpy(), linked, group, rng))
    hd = a.hdbscan.to_numpy()
    rows.append(row("hdbscan_374", hd, linked, group, rng))
    # full assignment: noise skills become weak members of the nearest topic centroid (load_taxonomy.memberships,
    # the Sprint 3 rule used for the Supabase member_of table), so all 11,093 skills are scored, as for k-means
    from cluster_skills import load
    from load_taxonomy import memberships
    from kmeans_compare import EMB
    X, index, _ = load(EMB)
    assert (index.skill_key.to_numpy() == a.skill_key.to_numpy()).all()
    clusters = sorted(set(hd) - {-1})
    best, state, _, _ = memberships(X, hd, clusters)
    full = np.array(clusters)[best]
    print(f"HDBSCAN full assignment: {(state == 'weak').sum()} weak members added, {len(full)} skills")
    rows.append(row("hdbscan_374_with_weak_members", full, linked, group, rng))
    d = pd.DataFrame(rows)
    d.to_csv(OUT / "purity_baseline.csv", index=False)
    print(d.to_string(index=False))


if __name__ == "__main__":
    main()
