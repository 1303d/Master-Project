"""Granularity sweep, phase 2: measures per setting + consensus topics + chart + summary. Read-only on project data.
Selection rule (fixed BEFORE looking at results): among settings with >= 100 topics and noise <= 35% of skills,
recommend the highest median subset Jaccard (scaled min_cluster_size); ties -> more topics."""
import json, time
from pathlib import Path
import numpy as np, pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.sparse import csr_matrix, triu
from scipy.sparse.csgraph import connected_components
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

T0 = time.time()
P = Path(r"C:\master\data\processed\sprint3_batch3s_2026-11-18"); R = P / "canonical_er"
OUT = Path(__file__).parent; RUNS = OUT / "runs"; PREV = OUT.parent / "2026-11-27" / "runs"
X = np.load(R / "embeddings/vectors.npy"); N = len(X)
idx_df = pd.read_csv(R / "embeddings/skill_index.csv", keep_default_na=False)
MCS = [10, 15, 20, 30, 50]; NN = [15, 30]; B = 30
LEVELS = {"L2": 80, "L3": 25, "L4": 8}
BANDS = ["highly stable", "stable", "pattern only", "don't trust"]
MIN_TOPICS, MAX_NOISE = 100, 0.35


def full(z, key):
    f = np.full(N, -2); f[z["idx"]] = z[key]; return f


def best_jacc(base, run):
    present = run != -2
    nref = pd.Series(base[(base >= 0) & present]).value_counts()
    size = pd.Series(run[run >= 0]).value_counts()
    m = (base >= 0) & (run >= 0)
    groups = sorted(set(base[base >= 0]))
    J = pd.Series(np.nan, index=groups); M = pd.Series(-1, index=groups); J[nref.index] = 0.0
    if m.any():
        ct = pd.crosstab(base[m], run[m])
        jm = ct.values / (nref[ct.index].values[:, None] + size[ct.columns].values[None, :] - ct.values)
        J[ct.index] = jm.max(1); M[ct.index] = ct.columns.values[jm.argmax(1)]
    return J, M


def tree(labels):
    ids = sorted(set(labels[labels >= 0]))
    C = np.stack([X[labels == t].mean(0) for t in ids]); C /= np.linalg.norm(C, axis=1, keepdims=True)
    Z = linkage(C, method="ward"); out = {}
    for lv, n in LEVELS.items():
        g = dict(zip(ids, fcluster(Z, n, "maxclust")))
        out[lv] = np.array([g.get(l, l) if l >= 0 else l for l in labels]); out[lv + "_n"] = len(set(g.values()))
    return out


def band(j):
    j = np.asarray(j, float); return np.select([j >= 0.85, j >= 0.75, j >= 0.6], BANDS[:3], BANDS[3])


def measures(base, runs, runs_unscaled=None):
    J = pd.DataFrame({i: best_jacc(base, r)[0] for i, r in enumerate(runs)}).mean(1)
    b = band(J)
    d = {"n_topics": int(len(set(base[base >= 0]))), "noise": int((base == -1).sum()),
         "noise_share": round(float((base == -1).mean()), 4),
         "mean_J": round(J.mean(), 4), "median_J": round(J.median(), 4), **{k: int((b == k).sum()) for k in BANDS}}
    if runs_unscaled is not None:
        Ju = pd.DataFrame({i: best_jacc(base, r)[0] for i, r in enumerate(runs_unscaled)}).mean(1)
        d["median_J_unscaled"] = round(Ju.median(), 4)
    # pair share: pairs sharing a base topic, share of runs (both present) in which they are in one cluster
    shares = []
    for t in sorted(set(base[base >= 0])):
        mem = np.flatnonzero(base == t); iu = np.triu_indices(len(mem), 1)
        tog = np.zeros(len(iu[0]), np.int32); pres = np.zeros(len(iu[0]), np.int32)
        for r in runs:
            l = r[mem]; p = l != -2
            tog += ((l[:, None] == l[None, :]) & (l[:, None] >= 0))[iu]; pres += (p[:, None] & p[None, :])[iu]
        shares.append(tog[pres > 0] / pres[pres > 0])
    d["pair_share_mean"] = round(float(np.concatenate(shares).mean()), 4)
    bt = tree(base)
    for lv in LEVELS:
        acc = []
        for r in runs:
            rt = tree(r); _, M = best_jacc(bt[lv], rt[lv]); bb, rl = bt[lv], rt[lv]; k = (bb >= 0) & (rl != -2)
            acc.append(float((rl[k] == M[bb[k]].values).mean()))
        d[f"same_parent_{lv}"] = round(float(np.mean(acc)), 4); d[f"{lv}_groups"] = bt[lv + "_n"]
    return d, J


# ---- sweep settings ----
man = pd.read_csv(RUNS / "manifest.csv")
saved = pd.read_csv(R / "clusters/hdbscan_10_umap10_ms1/assignments.csv", keep_default_na=False).cluster.to_numpy()
fz = {nn: np.load(RUNS / f"nn{nn}_full.npz") for nn in NN}
pin_check = bool(np.array_equal(fz[15]["mcs10_full"], saved))
if not pin_check:
    raise SystemExit("nn15 / mcs10 full run is not identical to the saved 343-topic run: thread pin differs, stop")
subz = {nn: [np.load(RUNS / f"nn{nn}_sub{b:02d}.npz") for b in range(B)] for nn in NN}
rows, perJ, bases = [], {}, {}
for nn in NN:
    for mcs in MCS:
        base = fz[nn][f"mcs{mcs}_full"]; key = f"nn{nn}_mcs{mcs}"
        runs = [full(z, f"mcs{mcs}_scaled") for z in subz[nn]]; runs_u = [full(z, f"mcs{mcs}_unscaled") for z in subz[nn]]
        d, J = measures(base, runs, runs_u)
        rows.append({"setting": key, "n_neighbors": nn, "min_cluster_size": mcs, **d}); perJ[key] = J; bases[key] = base
        print(key, d["n_topics"], d["median_J"], flush=True)

# ---- consensus from the 117 runs of 2026-11-27 ----
pm = pd.read_csv(PREV / "manifest.csv")
main_ids = list(pm.run_id[pm.test.isin(["T1", "T2_boot", "T2_sub", "T3"])])
assert len(main_ids) == 117
co = None; A = np.zeros((N, len(main_ids)), bool)
for k, rid in enumerate(main_ids):
    z = np.load(PREV / f"{rid}.npz"); l = np.full(N, -2); l[z["idx"]] = z["labels"]; A[:, k] = l != -2
    rr = np.flatnonzero(l >= 0)
    I = csr_matrix((np.ones(len(rr), np.int32), (rr, l[rr])), shape=(N, l.max() + 1))
    c = I @ I.T; co = c if co is None else co + c
co = triu(co, k=1).tocoo()
Ap = np.packbits(A, axis=1); POP = np.array([bin(i).count("1") for i in range(256)], np.int32)
pres = np.concatenate([POP[Ap[co.row[s:s + 2_000_000]] & Ap[co.col[s:s + 2_000_000]]].sum(1)
                       for s in range(0, co.nnz, 2_000_000)])
share = co.data / pres
cons_info, cons_labels = {}, {}
for thr in (0.7, 0.8):
    keep = share >= thr
    G = csr_matrix((share[keep], (co.row[keep], co.col[keep])), shape=(N, N))
    ncomp, comp = connected_components(G, directed=False)
    S = (G + G.T).tocsr()
    lab = np.full(N, -1); nxt = 0; largest_comp = 0
    for cid in np.unique(comp):
        mem = np.flatnonzero(comp == cid)
        if len(mem) < 10:
            continue
        largest_comp = max(largest_comp, len(mem))
        D = 1 - S[mem][:, mem].toarray(); np.fill_diagonal(D, 0)
        # average linkage cut at distance 1 - thr: every merged group has mean co-association >= thr
        Z = linkage(D[np.triu_indices(len(mem), 1)], method="average")
        sub = fcluster(Z, 1 - thr, "distance")
        for s in np.unique(sub):
            g = mem[sub == s]
            if len(g) >= 10:
                lab[g] = nxt; nxt += 1
    cons_labels[thr] = lab
    cons_info[thr] = {"pairs_with_share": int(co.nnz), "edges_ge_thr": int(keep.sum()), "largest_component": int(largest_comp)}
    runs = [full(z, "mcs10_scaled") for z in subz[15]]
    d, J = measures(lab, runs)
    key = f"consensus_{thr}"
    rows.append({"setting": key, "n_neighbors": "117 runs", "min_cluster_size": "groups >= 10", **d}); perJ[key] = J; bases[key] = lab
    print(key, d["n_topics"], d["median_J"], flush=True)

tab = pd.DataFrame(rows)
tab.to_csv(OUT / "sweep_measures.csv", index=False)
pd.DataFrame(perJ).round(4).to_csv(OUT / "per_topic_jaccard_by_setting.csv")
np.savez_compressed(OUT / "consensus_labels.npz", thr07=cons_labels[0.7], thr08=cons_labels[0.8])

# ---- recommendation (rule fixed above) ----
ok = tab[(tab.n_topics >= MIN_TOPICS) & (tab.noise_share <= MAX_NOISE)]
rec = ok.sort_values(["median_J", "n_topics"], ascending=[False, False]).iloc[0] if len(ok) else None

# ---- review sample: 10 random topics of the recommended setting ----
review = []
if rec is not None:
    lab = bases[rec.setting]; rng = np.random.default_rng(0)
    pick = rng.choice(sorted(set(lab[lab >= 0])), size=min(10, len(set(lab[lab >= 0]))), replace=False)
    for t in pick:
        g = idx_df[lab == t].sort_values("mention_count", ascending=False)
        review.append({"topic": int(t), "size": len(g), "subset_J": round(float(perJ[rec.setting][t]), 3),
                       "top10": "; ".join(g.display_label.head(10))})

# ---- chart ----
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#666666", "xtick.color": "#666666", "ytick.color": "#666666"})
fig, ax = plt.subplots(figsize=(7.5, 4.5))
for lab_, sel, col, mk in [("UMAP n_neighbors 15", tab.n_neighbors == 15, "#257de0", "o"),
                           ("UMAP n_neighbors 30", tab.n_neighbors == 30, "#f47230", "s"),
                           ("consensus (117 runs)", tab.setting.str.startswith("consensus"), "#00b894", "^")]:
    d = tab[sel]
    ax.scatter(d.n_topics, d.median_J, s=70, marker=mk, color=col, edgecolors="white", linewidths=1.5, label=lab_, zorder=3)
    for r in d.itertuples():
        txt = f"mcs {r.min_cluster_size}" if not r.setting.startswith("consensus") else f">= {r.setting.split('_')[1]}"
        ax.annotate(txt, (r.n_topics, r.median_J), textcoords="offset points", xytext=(6, 4), fontsize=8, color="#191919")
for y in (0.6, 0.75, 0.85):
    ax.axhline(y, color="#9c9c9c", lw=1, ls="--", zorder=1)
ax.axvline(MIN_TOPICS, color="#9c9c9c", lw=1, ls=":", zorder=1)
ax.set_xlabel("number of topics"); ax.set_ylabel("median topic Jaccard (80% subsets, B = 30)")
ax.set_title("Granularity vs stability", loc="left", color="#191919"); ax.legend(frameon=False, fontsize=9)
fig.tight_layout(); fig.savefig(OUT / "chart_topics_vs_stability.png", dpi=150); plt.close(fig)

json.dump({"pin_check_identical_to_saved": pin_check, "consensus": {str(k): v for k, v in cons_info.items()},
           "recommended": None if rec is None else rec.setting, "review_sample": review,
           "analysis_runtime_s": round(time.time() - T0, 1)}, open(OUT / "analysis_extra.json", "w"), indent=2)
print(tab.to_string()); print("recommended:", None if rec is None else rec.setting)
