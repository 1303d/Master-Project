"""k-means with an optimal K, found from the data (Sprint 4). No LLM or API calls.

    py src/kmeans_sweep.py                          # Sprint 3 input (11,093 skills), both spaces
    py src/kmeans_sweep.py --emb-dir <dir> --space raw

Input: an embeddings folder from src/embed_skills.py (vectors.npy, skill_index.csv, metadata.json). The vectors are
checked against Supabase `skill_embeddings` (same vectors_sha256, same row count, 20 random rows equal) when
SUPABASE_DB_URL is set; the result is written to the manifest. Re-runs unchanged on new data (Sprint 5).

Spaces: raw = the normalised 384-d bge-small vectors (k-means on unit vectors ~ cosine); umap10 = the Sprint 3
UMAP reduction (10-d, 15 neighbours, cosine, min_dist 0, seed 42), via cluster_skills.reduce (cached, unchanged).
For each K: sklearn KMeans (full Lloyd, k-means++, n_init=10), seeds 0-4 on all skills; seed 0 is the main fit.
Metrics on the main fit: inertia; silhouette (cosine on the raw vectors for both spaces, so they are comparable, and
euclidean in the umap10 space); Davies-Bouldin and Calinski-Harabasz in the space that was clustered;
seed AMI = mean pairwise AMI over the 5 seeds; subset AMI = five random 80% subsets (rng 0, as cluster_stability.py),
seed 0, mean pairwise AMI on the shared skills.
Results per K are saved as they finish (resume-safe): <out>/<space>/k<K>.json and labels_k<K>.npy.
"""
import argparse
import hashlib
import json
import time
from itertools import combinations
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_mutual_info_score as ami
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score

from cluster_skills import reduce

ROOT = Path(__file__).resolve().parent.parent
EMB = ROOT / "data/processed/sprint3_full_2026-10-22/canonical_v2/embeddings"
OUT = ROOT / "reports/sprint4_kmeans"
KS = list(range(50, 301, 25)) + list(range(350, 601, 50))
SEEDS = range(5)
N_INIT = 10


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def check_db(X, keys, sha):
    try:
        import os
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        if not os.getenv("SUPABASE_DB_URL"):
            return {"status": "not checked (SUPABASE_DB_URL missing)"}
        from db import connect
        with connect() as con:
            n = con.execute("select count(*) from skill_embeddings where vectors_sha256 = %s", (sha,)).fetchone()[0]
            rows = np.random.default_rng(0).choice(len(keys), 20, replace=False)
            bad = 0
            for i in rows:
                v = con.execute("select embedding::text from skill_embeddings where vectors_sha256 = %s and "
                                "skill_key = %s", (sha, keys[i])).fetchone()
                if v is None or not np.allclose(np.array(json.loads(v[0]), dtype=np.float32), X[i], atol=1e-5):
                    bad += 1
        return {"status": "ok" if n == len(keys) and bad == 0 else "MISMATCH", "db_rows": int(n),
                "sampled_rows": 20, "sampled_mismatches": bad}
    except Exception as e:  # report, do not hide
        return {"status": f"not checked ({type(e).__name__}: {e})"}


def fit(V, k, seed):
    m = KMeans(n_clusters=k, init="k-means++", n_init=N_INIT, random_state=seed).fit(V)
    return m.labels_, float(m.inertia_)


def one_k(space, V, X, k, out):
    t = time.time()
    runs = [fit(V, k, s) for s in SEEDS]
    lab, inertia = runs[0]
    rng = np.random.default_rng(0)
    subs = []
    for _ in range(5):
        idx = np.sort(rng.choice(len(V), int(0.8 * len(V)), replace=False))
        subs.append((idx, fit(V[idx], k, 0)[0]))
    sub_ami = []
    for (ia, la), (ib, lb) in combinations(subs, 2):
        _, pa, pb = np.intersect1d(ia, ib, return_indices=True)
        sub_ami.append(ami(la[pa], lb[pb]))
    sizes = np.bincount(lab, minlength=k)
    row = {"space": space, "K": k, "inertia": inertia,
           "silhouette_cos_raw": float(silhouette_score(X, lab, metric="cosine")),
           "silhouette_space": float(silhouette_score(V, lab)) if space != "raw" else None,
           "davies_bouldin": float(davies_bouldin_score(V, lab)),
           "calinski_harabasz": float(calinski_harabasz_score(V, lab)),
           "seed_ami_mean": float(np.mean([ami(a[0], b[0]) for a, b in combinations(runs, 2)])),
           "sub_ami_mean": float(np.mean(sub_ami)), "sub_ami_sd": float(np.std(sub_ami)),
           "size_min": int(sizes.min()), "size_median": float(np.median(sizes)), "size_max": int(sizes.max()),
           "singletons": int((sizes == 1).sum()), "seconds": round(time.time() - t, 1)}
    np.save(out / f"labels_k{k}.npy", lab.astype(np.int32))
    (out / f"k{k}.json").write_text(json.dumps(row, indent=1), encoding="utf-8")
    print(json.dumps(row), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--emb-dir", type=Path, default=EMB)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--space", choices=["raw", "umap10", "both"], default="both")
    args = ap.parse_args()

    X = np.load(args.emb_dir / "vectors.npy")
    import pandas as pd
    index = pd.read_csv(args.emb_dir / "skill_index.csv", keep_default_na=False)
    keys = index.skill_key.tolist()
    sha = sha256(args.emb_dir / "vectors.npy")
    assert len(keys) == len(X), "skill_index.csv and vectors.npy differ in length"
    args.out.mkdir(parents=True, exist_ok=True)
    man = args.out / "run_manifest.json"
    if not man.exists():
        meta = json.loads((args.emb_dir / "metadata.json").read_text(encoding="utf-8"))
        man.write_text(json.dumps({
            "input_dir": str(args.emb_dir.relative_to(ROOT)) if args.emb_dir.is_relative_to(ROOT) else str(args.emb_dir),
            "rows": len(X), "dims": int(X.shape[1]), "vectors_sha256": sha, "model_id": meta.get("model_id"),
            "revision": meta.get("revision"), "supabase_check": check_db(X, keys, sha),
            "algorithm": f"sklearn KMeans (full Lloyd), k-means++, n_init={N_INIT}", "Ks": KS,
            "seeds": list(SEEDS), "subsets": "5 x 80%, numpy default_rng(0), seed 0",
            "umap10": "cluster_skills.reduce: 10-d, n_neighbors 15, min_dist 0, cosine, seed 42 (cached)",
            "started": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=1), encoding="utf-8")
    print(man.read_text(encoding="utf-8"), flush=True)

    spaces = ["umap10", "raw"] if args.space == "both" else [args.space]  # umap10 first: fast, curve ready early
    for space in spaces:
        V = X if space == "raw" else reduce(X, sha, args.emb_dir.parent / "clusters", 10)
        out = args.out / space
        out.mkdir(exist_ok=True)
        for k in KS:
            if not (out / f"k{k}.json").exists():
                one_k(space, V, X, k, out)
    print("sweep done", flush=True)


if __name__ == "__main__":
    main()
