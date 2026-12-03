"""Granularity sweep, phase 1 (runs). Read-only on project data; writes only into this folder.
For n_neighbors in {15, 30}: UMAP (10-D, cosine, min_dist 0, seed 42) on the full bge-small vectors and on 30 random 80%
subsets (rng [2028, b], independent of the 2026-11-27 runs). Each UMAP is reused for HDBSCAN min_cluster_size
{10, 15, 20, 30, 50} (min_samples 1). Subset runs use min_cluster_size scaled by 0.8 (main) and unscaled (secondary).
Threads: OPENBLAS/OMP pinned to 28 (= the default the 2026-11-27 run used; 1 thread changes UMAP output)."""
import json, os, time, platform
from pathlib import Path
import numpy as np
R = Path(r"C:\master\data\processed\sprint3_batch3s_2026-11-18\canonical_er")
OUT = Path(__file__).parent; RUNS = OUT / "runs"
NN = [15, 30]; MCS = [10, 15, 20, 30, 50]; B = 30; FRAC = 0.8; SUB_SEED = 2028; SEED = 42
THREADS = {"OPENBLAS_NUM_THREADS": "28", "OMP_NUM_THREADS": "28", "NUMBA_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
WORKERS = 6


def job(spec):
    nn, b = spec
    import umap
    from sklearn.cluster import HDBSCAN
    X = np.load(R / "embeddings/vectors.npy"); n = len(X)
    idx = np.arange(n) if b is None else np.sort(np.random.default_rng([SUB_SEED, b]).choice(n, int(FRAC * n), replace=False))
    t0 = time.time()
    red = umap.UMAP(n_components=10, n_neighbors=nn, min_dist=0.0, metric="cosine", random_state=SEED).fit_transform(X[idx])
    t_umap = time.time() - t0
    out, rows = {"idx": idx}, []
    for mcs in MCS:
        for variant, m in ([("full", mcs)] if b is None else [("scaled", max(2, round(FRAC * mcs))), ("unscaled", mcs)]):
            t1 = time.time(); lab = HDBSCAN(min_cluster_size=m, min_samples=1, copy=True).fit(red).labels_
            out[f"mcs{mcs}_{variant}"] = lab
            rows.append(dict(nn=nn, b=-1 if b is None else b, mcs=mcs, variant=variant, mcs_used=m,
                             n_topics=int(len(set(lab) - {-1})), noise=int((lab == -1).sum()),
                             hdbscan_s=round(time.time() - t1, 2), umap_s=round(t_umap, 1)))
    name = f"nn{nn}_full" if b is None else f"nn{nn}_sub{b:02d}"
    np.savez_compressed(RUNS / f"{name}.npz", **out)
    return rows


if __name__ == "__main__":
    import pandas as pd
    from concurrent.futures import ProcessPoolExecutor
    os.environ.update(THREADS)
    RUNS.mkdir(parents=True, exist_ok=True)
    specs = [(nn, b) for nn in NN for b in [None] + list(range(B))
             if not (RUNS / (f"nn{nn}_full" if b is None else f"nn{nn}_sub{b:02d}") ).with_suffix(".npz").exists()]
    man = RUNS / "manifest.csv"; t = time.time()
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for rows in ex.map(job, specs):
            df = pd.DataFrame(rows); df.to_csv(man, mode="a", header=not man.exists(), index=False)
            print(df.iloc[0][["nn", "b"]].tolist(), flush=True)
    import umap, sklearn, numba, scipy
    (OUT / "versions.json").write_text(json.dumps({
        "python": platform.python_version(), "umap": umap.__version__, "sklearn": sklearn.__version__,
        "numpy": np.__version__, "scipy": scipy.__version__, "numba": numba.__version__, "pandas": pd.__version__,
        "threads_env": THREADS, "workers": WORKERS, "wall_clock_s": round(time.time() - t, 1),
        "seeds": {"umap": SEED, "subset_rng": [SUB_SEED, "b"]}, "B": B, "subset_frac": FRAC,
        "n_neighbors": NN, "min_cluster_size": MCS, "min_samples": 1, "umap_settings": "10-D cosine min_dist 0"}, indent=2))
