"""Phase 1: compute every clustering run for the stability tests; save labels + a manifest (seed, params, runtime).
Read-only on project data. Outputs: runs/<run_id>.npz (idx = original skill rows present, labels per row of idx),
runs/manifest.csv, versions.json, embeddings_minilm/ (Test 7 vectors, local model, no API)."""
import json, os, time, platform, hashlib
from pathlib import Path
import numpy as np
R = Path(r"C:\master\data\processed\sprint3_batch3s_2026-11-18\canonical_er")
OUT = Path(__file__).parent; RUNS = OUT / "runs"
N_BOOT = N_SUB = 50; SUB_FRAC = 0.8
T1_SEEDS = list(range(1, 11)); BASE = dict(seed=42, nn=15, nc=10, mcs=10, ms=1)
WORKERS = 6; NULL_PERM_SEED = 7; BOOT_SEED = 2026; SUB_SEED = 2027

def job_list():
    J = [dict(run_id="baseline", test="T0", emb="bge")]
    J += [dict(run_id=f"T1_seed{s}", test="T1", emb="bge", seed=s) for s in T1_SEEDS]
    J += [dict(run_id=f"T2_boot{b:02d}", test="T2_boot", emb="bge", data="boot", b=b) for b in range(N_BOOT)]
    J += [dict(run_id=f"T2_sub{b:02d}", test="T2_sub", emb="bge", data="sub", b=b) for b in range(N_SUB)]
    J += [dict(run_id="T3_mcs8", test="T3", emb="bge", mcs=8), dict(run_id="T3_mcs12", test="T3", emb="bge", mcs=12),
          dict(run_id="T3_ms3", test="T3", emb="bge", ms=3),
          dict(run_id="T3_nn7", test="T3", emb="bge", nn=7), dict(run_id="T3_nn30", test="T3", emb="bge", nn=30),
          dict(run_id="T3_nc5", test="T3", emb="bge", nc=5), dict(run_id="T3_nc15", test="T3", emb="bge", nc=15)]
    J += [dict(run_id="T7_minilm", test="T7", emb="minilm")]
    J += [dict(run_id="T8_null_seed42", test="T8_base", emb="null")]
    J += [dict(run_id=f"T8_null_seed{s}", test="T8", emb="null", seed=s) for s in T1_SEEDS]
    return [{**BASE, **j} for j in J]

def run(j):
    import umap
    from sklearn.cluster import HDBSCAN
    X = np.load({"bge": R / "embeddings/vectors.npy", "minilm": OUT / "embeddings_minilm/vectors.npy",
                 "null": OUT / "runs/null_vectors.npy"}[j["emb"]])
    n = len(X)
    if j.get("data") == "boot":
        draw = np.random.default_rng([BOOT_SEED, j["b"]]).choice(n, n, replace=True)
    elif j.get("data") == "sub":
        draw = np.sort(np.random.default_rng([SUB_SEED, j["b"]]).choice(n, int(SUB_FRAC * n), replace=False))
    else:
        draw = np.arange(n)
    t0 = time.time()
    red = umap.UMAP(n_components=j["nc"], n_neighbors=j["nn"], min_dist=0.0, metric="cosine",
                    random_state=j["seed"]).fit_transform(X[draw])
    lab = HDBSCAN(min_cluster_size=j["mcs"], min_samples=j["ms"], copy=True).fit(red).labels_
    rt = time.time() - t0
    # bootstrap duplicates: one label per original skill = label of its first draw
    idx, first = np.unique(draw, return_index=True)
    labels = lab[first]
    np.savez_compressed(RUNS / f"{j['run_id']}.npz", idx=idx, labels=labels)
    return {**j, "n_drawn": len(draw), "n_unique_present": len(idx), "n_topics": int(len(set(lab) - {-1})),
            "noise_unique": int((labels == -1).sum()), "runtime_s": round(rt, 1)}

if __name__ == "__main__":
    import pandas as pd
    from concurrent.futures import ProcessPoolExecutor
    RUNS.mkdir(exist_ok=True)
    # Test 7 vectors: all-MiniLM-L6-v2 (local, free download) on the same embed_text as bge
    md = OUT / "embeddings_minilm"; md.mkdir(exist_ok=True)
    if not (md / "vectors.npy").exists():
        from sentence_transformers import SentenceTransformer
        import pandas as pd
        u = pd.read_csv(R / "unique_skills.csv", keep_default_na=False)
        idx = pd.read_csv(R / "embeddings/skill_index.csv", keep_default_na=False)
        u = u.set_index("skill_key").loc[idx.skill_key]
        m = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cuda")
        t = time.time(); V = m.encode(u.embed_text.tolist(), batch_size=256, normalize_embeddings=True,
                                      show_progress_bar=False).astype(np.float32)
        np.save(md / "vectors.npy", V)
        from huggingface_hub import model_info
        rev = None
        try: rev = model_info("sentence-transformers/all-MiniLM-L6-v2").sha
        except Exception as e: rev = f"unknown ({type(e).__name__})"
        (md / "metadata.json").write_text(json.dumps({"model_id": "sentence-transformers/all-MiniLM-L6-v2",
            "revision": rev, "shape": list(V.shape), "input": "unique_skills.csv embed_text (same as bge)",
            "row_order": "embeddings/skill_index.csv", "normalize": True, "encode_s": round(time.time() - t, 1)}, indent=2))
    # Test 8 vectors: each of the 384 dimensions permuted independently across skills (keeps marginals, kills structure)
    if not (RUNS / "null_vectors.npy").exists():
        X = np.load(R / "embeddings/vectors.npy"); rng = np.random.default_rng(NULL_PERM_SEED)
        Xn = np.column_stack([X[rng.permutation(len(X)), d] for d in range(X.shape[1])]).astype(np.float32)
        np.save(RUNS / "null_vectors.npy", Xn)
    jobs = [j for j in job_list() if not (RUNS / f"{j['run_id']}.npz").exists()]
    os.environ.update(NUMBA_NUM_THREADS="1", MKL_NUM_THREADS="1")  # OpenBLAS/OMP left at default: limiting them changes UMAP output (see summary)
    t = time.time(); rows = []
    man = RUNS / "manifest.csv"
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for r in ex.map(run, jobs):
            pd.DataFrame([r]).to_csv(man, mode="a", header=not man.exists(), index=False)
            print(r["run_id"], r["n_topics"], r["noise_unique"], r["runtime_s"], flush=True)
    import umap, sklearn, numba, scipy, sentence_transformers, torch
    (OUT / "versions.json").write_text(json.dumps({"python": platform.python_version(), "umap": umap.__version__,
        "sklearn": sklearn.__version__, "numpy": np.__version__, "scipy": scipy.__version__, "numba": numba.__version__,
        "pandas": pd.__version__, "sentence_transformers": sentence_transformers.__version__, "torch": torch.__version__,
        "workers": WORKERS, "env": "NUMBA_NUM_THREADS=1, MKL_NUM_THREADS=1; OpenBLAS/OMP default", "wall_clock_phase1_s": round(time.time() - t, 1),
        "seeds": {"baseline_umap": 42, "T1_umap": T1_SEEDS, "T2_bootstrap_rng": [BOOT_SEED, "b"],
                  "T2_subset_rng": [SUB_SEED, "b"], "T2_umap": 42, "T8_permutation_rng": NULL_PERM_SEED,
                  "T8_umap": [42] + T1_SEEDS}, "B_bootstrap": N_BOOT, "B_subset": N_SUB, "subset_frac": SUB_FRAC},
        indent=2))
