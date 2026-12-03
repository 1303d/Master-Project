"""Step 0: rerun UMAP(seed 42)+HDBSCAN 10/1 on the saved bge-small vectors; compare with the saved 343-topic run."""
import json, time, hashlib, platform, sys
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.metrics import adjusted_rand_score
R = Path(r"C:\master\data\processed\sprint3_batch3s_2026-11-18\canonical_er")
OUT = Path(__file__).parent
X = np.load(R / "embeddings/vectors.npy")
saved = pd.read_csv(R / "clusters/hdbscan_10_umap10_ms1/assignments.csv", keep_default_na=False).cluster.to_numpy()
cached_umap = np.load(R / "clusters/umap_10d_444279f0985f.npy")
import umap, sklearn, numba
from sklearn.cluster import HDBSCAN
t0 = time.time()
red = umap.UMAP(n_components=10, n_neighbors=15, min_dist=0.0, metric="cosine", random_state=42).fit_transform(X).astype(np.float32)
t1 = time.time()
lab = HDBSCAN(min_cluster_size=10, min_samples=1, copy=True).fit(red).labels_
t2 = time.time()
lab_cached = HDBSCAN(min_cluster_size=10, min_samples=1, copy=True).fit(cached_umap).labels_
res = {
 "vectors_sha256": hashlib.sha256((R / "embeddings/vectors.npy").read_bytes()).hexdigest(),
 "settings": dict(umap=dict(n_components=10, n_neighbors=15, min_dist=0.0, metric="cosine", random_state=42),
                  hdbscan=dict(min_cluster_size=10, min_samples=1)),
 "versions": dict(python=platform.python_version(), umap=umap.__version__, sklearn=sklearn.__version__,
                  numpy=np.__version__, numba=numba.__version__),
 "fresh_umap_equals_cached_umap": bool(np.array_equal(red, cached_umap)),
 "fresh_umap_max_abs_diff": float(np.abs(red - cached_umap).max()),
 "fresh_topics": int(len(set(lab) - {-1})), "fresh_noise": int((lab == -1).sum()),
 "fresh_labels_identical_to_saved": bool(np.array_equal(lab, saved)),
 "fresh_ari_vs_saved": float(adjusted_rand_score(saved, lab)),
 "cached_umap_topics": int(len(set(lab_cached) - {-1})), "cached_umap_noise": int((lab_cached == -1).sum()),
 "cached_umap_labels_identical_to_saved": bool(np.array_equal(lab_cached, saved)),
 "saved_topics": int(len(set(saved) - {-1})), "saved_noise": int((saved == -1).sum()),
 "runtime_s": dict(umap=round(t1 - t0, 1), hdbscan=round(t2 - t1, 1), total=round(t2 - t0, 1)),
}
(OUT / "step0_reproduce.json").write_text(json.dumps(res, indent=2))
print(json.dumps(res, indent=2))
