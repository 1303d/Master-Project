"""Phase 2: measures for Tests 1-8 from runs/*.npz (made by run_all.py). Read-only on project data."""
import json, time
from pathlib import Path
import numpy as np, pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.metrics import adjusted_mutual_info_score as ami, adjusted_rand_score as ari
t_start = time.time()
P = Path(r"C:\master\data\processed\sprint3_batch3s_2026-11-18"); R = P / "canonical_er"
OUT = Path(__file__).parent; RUNS = OUT / "runs"
X = np.load(R / "embeddings/vectors.npy"); N = len(X)
XM = np.load(OUT / "embeddings_minilm/vectors.npy")
idx_df = pd.read_csv(R / "embeddings/skill_index.csv", keep_default_na=False)
man = pd.read_csv(RUNS / "manifest.csv").set_index("run_id")
LEVELS = {"L2": 80, "L3": 25, "L4": 8}
BANDS = ["highly stable", "stable", "pattern only", "don't trust"]


def load(rid):
    z = np.load(RUNS / f"{rid}.npz"); f = np.full(N, -2); f[z["idx"]] = z["labels"]; return f  # -2 absent, -1 noise


def best_jacc(base, run):
    """Hennig: per base group, best Jaccard with a run group, on skills present in the run. Returns (J, match)."""
    present = run != -2
    nref = pd.Series(base[(base >= 0) & present]).value_counts()
    size = pd.Series(run[run >= 0]).value_counts()
    m = (base >= 0) & (run >= 0)
    groups = sorted(set(base[base >= 0]))
    J = pd.Series(np.nan, index=groups); M = pd.Series(-1, index=groups)
    J[nref.index] = 0.0
    if m.any():
        ct = pd.crosstab(base[m], run[m])
        jm = ct.values / (nref[ct.index].values[:, None] + size[ct.columns].values[None, :] - ct.values)
        J[ct.index] = jm.max(1); M[ct.index] = ct.columns.values[jm.argmax(1)]
    return J, M


def run_ami(base, run):
    k = (base >= 0) & (run >= 0); return ami(base[k], run[k])


def tree(Xv, labels):
    """Ward on unit centroids of run clusters (as scripts/sprint4_3s.py hierarchy); per-skill group per level."""
    ids = sorted(set(labels[labels >= 0]))
    C = np.stack([Xv[labels == t].mean(0) for t in ids]); C /= np.linalg.norm(C, axis=1, keepdims=True)
    Z = linkage(C, method="ward"); out = {}
    for lv, n in LEVELS.items():
        g = dict(zip(ids, fcluster(Z, n, "maxclust")))
        out[lv] = np.array([g.get(l, l) if l >= 0 else l for l in labels])  # keeps -1 / -2
        out[lv + "_n"] = len(set(g.values()))
    return out


def band(j):
    j = np.asarray(j, float)
    return np.select([j >= 0.85, j >= 0.75, j >= 0.6], BANDS[:3], BANDS[3])


base = load("baseline")
_saved = pd.read_csv(R / "clusters/hdbscan_10_umap10_ms1/assignments.csv", keep_default_na=False).cluster.to_numpy()
if not np.array_equal(base, _saved):
    raise SystemExit("baseline run in the pool is not identical to the saved 343-topic run: stop")
topics = sorted(set(base[base >= 0])); size = pd.Series(base[base >= 0]).value_counts()
tid = lambda t: f"T{int(t):04d}"

# ---- sector mix (mention shares) ----
men = pd.read_csv(P / "prepared_mentions.csv", keep_default_na=False, usecols=["posting_id", "skill_key"])
er = pd.read_csv(R / "entity_resolution.csv", keep_default_na=False)
men["canon"] = men.skill_key.map(dict(zip(er.raw_name, er.canonical_name)))
men["sector"] = men.posting_id.map(pd.read_csv(r"C:\master\data\batch\batch3s_2000.csv").set_index("posting_id").sector)
men["row"] = men.canon.map(dict(zip(idx_df.skill_key, idx_df.vector_row)))
SECT = ["AI/Data", "IT", "Legal"]
sk_sec = pd.crosstab(men.row, men.sector).reindex(index=range(N), columns=SECT, fill_value=0)
dom = lambda s: (s.idxmax() if s.max() / max(s.sum(), 1) >= 0.5 else "Mixed") if s.sum() else "Unknown"
skill_dom = sk_sec.apply(dom, axis=1).to_numpy()
tp_sec = sk_sec.groupby(base).sum().drop(index=-1, errors="ignore")
topic_dom = tp_sec.apply(dom, axis=1)
topic_mix = tp_sec.div(tp_sec.sum(1), axis=0).apply(lambda r: " / ".join(f"{s} {r[s]:.2f}" for s in SECT), axis=1)

# ---- runs ----
grp = {g: list(man.index[man.test == g]) for g in man.test.unique()}
MAIN = grp["T1"] + grp["T2_boot"] + grp["T2_sub"] + grp["T3"]
labels = {r: load(r) for r in man.index}
res, amis = {}, {}
for r in MAIN + grp["T7"]:
    res[r], _ = best_jacc(base, labels[r]); amis[r] = run_ami(base, labels[r])
J = pd.DataFrame(res)

pt = pd.DataFrame(index=topics)
pt["topic_id"] = [tid(t) for t in topics]
names = pd.read_csv(P / "sprint4_er/topic_names.csv", keep_default_na=False).set_index("topic_id").name
pt["name"] = pt.topic_id.map(names); pt["size"] = size[topics].values
pt["sector_mix"] = topic_mix[topics].values; pt["dominant_sector"] = topic_dom[topics].values
for key, cols in [("T1_seed", grp["T1"]), ("T2_boot", grp["T2_boot"]), ("T2_sub", grp["T2_sub"])]:
    s = J[cols]
    pt[f"jacc_{key}"] = s.mean(1).round(4); pt[f"dissolved_{key}"] = (s <= 0.5).sum(1); pt[f"recovered_{key}"] = (s > 0.75).sum(1)
for r in grp["T3"]:
    pt[f"jacc_{r}"] = J[r].round(4)
pt["jacc_T3_mean"] = J[grp["T3"]].mean(1).round(4)


def containment(runs):
    """Per topic, mean over runs of: share of present members inside the one run cluster holding most of them
    (noise counts against). High containment + low Jaccard = topic kept together but merged into a bigger cluster."""
    out = {}
    for t in topics:
        mem = np.flatnonzero(base == t); vals = []
        for r in runs:
            l = labels[r][mem]; l = l[l != -2]
            if len(l):
                v = np.bincount(l[l >= 0]) if (l >= 0).any() else np.array([0])
                vals.append(v.max() / len(l))
        out[t] = np.mean(vals)
    return pd.Series(out)


for key in ["T1_seed", "T2_sub", "T2_boot"]:
    pt[f"contain_{key}"] = containment(grp[{"T1_seed": "T1"}.get(key, key)]).round(4)
pt["jacc_T7_minilm"] = J["T7_minilm"].round(4)


# ---- Test 4 pairs ----
def pair_stats(runs):
    per_topic, all_shares = {}, []
    for t in topics:
        mem = np.flatnonzero(base == t); iu = np.triu_indices(len(mem), 1)
        tog = np.zeros(len(iu[0])); pres = np.zeros(len(iu[0]))
        for r in runs:
            l = labels[r][mem]; p = l != -2
            tog += ((l[:, None] == l[None, :]) & (l[:, None] >= 0))[iu]; pres += (p[:, None] & p[None, :])[iu]
        sh = np.divide(tog, pres, out=np.full_like(tog, np.nan), where=pres > 0)
        per_topic[t] = np.nanmean(sh); all_shares.append(sh)
    return pd.Series(per_topic), np.concatenate(all_shares)


pair_groups = {"all_main": MAIN, "T1_seed": grp["T1"], "T2_boot": grp["T2_boot"], "T2_sub": grp["T2_sub"],
               "T3_knobs": grp["T3"], "T7_minilm": grp["T7"]}
pair_tab = []
for k, runs in pair_groups.items():
    tp, allsh = pair_stats(runs)
    pt[f"pair_{k}"] = tp.round(4)
    allsh = allsh[~np.isnan(allsh)]
    pair_tab.append(dict(runs=k, n_runs=len(runs), n_pairs=len(allsh), mean_share_together=round(allsh.mean(), 4),
                         pairs_ge_0_9=round((allsh >= 0.9).mean(), 4), pairs_lt_0_5=round((allsh < 0.5).mean(), 4)))

# ---- bands (Hennig 2007; wording of fpc::clusterboot) ----
pt["band"] = band(pt.jacc_T2_sub)  # 80% subset: bootstrap duplicates form extra dense HDBSCAN clusters (see summary)
for k in ["T1_seed", "T2_boot", "T3_mean", "T7_minilm"]:
    pt[f"band_{k}"] = band(pt[f"jacc_{k}"])

# ---- Test 5 hierarchy ----
bt = tree(X, base)
saved_h = pd.read_csv(P / "sprint4_er/hierarchy.csv").set_index("topic_id")
h_check = {lv: round(ari(saved_h.loc[[tid(t) for t in topics], lv],
                         [bt[lv][np.flatnonzero(base == t)[0]] for t in topics]), 4) for lv in LEVELS}
hier_rows, hier_skill = [], {lv: {} for lv in LEVELS}
for k, runs, Xv in [("T1_seed", grp["T1"], X), ("T2_boot", grp["T2_boot"], X), ("T2_sub", grp["T2_sub"], X),
                    ("T3_knobs", grp["T3"], X), ("T7_minilm", grp["T7"], XM)]:
    acc = {lv: [] for lv in LEVELS}; acc_c = {lv: [] for lv in LEVELS}; ngr = {lv: [] for lv in LEVELS}
    for r in runs:
        rt = tree(Xv, labels[r])
        for lv in LEVELS:
            _, M = best_jacc(bt[lv], rt[lv])
            b, rl = bt[lv], rt[lv]; d = (b >= 0) & (rl != -2)
            kept = np.zeros(N, bool); kept[d] = rl[d] == M[b[d]].values
            acc[lv].append(kept[d].mean()); c = d & (rl >= 0); acc_c[lv].append(kept[c].mean()); ngr[lv].append(rt[lv + "_n"])
            for i in np.flatnonzero(d):
                hier_skill[lv].setdefault(i, []).append(kept[i])
    for lv in LEVELS:
        hier_rows.append(dict(runs=k, level=f"{lv} ({LEVELS[lv]})", n_runs=len(runs),
                              share_same_parent=round(np.mean(acc[lv]), 4),
                              share_same_parent_if_clustered=round(np.mean(acc_c[lv]), 4),
                              min_run=round(min(acc[lv]), 4), groups_in_runs=f"{min(ngr[lv])}-{max(ngr[lv])}"))
for lv in LEVELS:  # per topic: mean share of member skills keeping their parent (main + T7 runs pooled)
    s = pd.Series({i: np.mean(v) for i, v in hier_skill[lv].items()})
    pt[f"same_parent_{lv}"] = s.groupby(base[s.index.to_numpy()]).mean().round(4)

# ---- Test 6 noise ----
noise0 = np.flatnonzero(base == -1)
fin = pd.read_csv(R / "clusters/final/assignments.csv", keep_default_na=False).cluster.to_numpy()
noise_final = np.flatnonzero(fin == -1)


def noise_cat(rows, runs):
    L = np.stack([labels[r][rows] for r in runs]); pres = (L != -2).sum(0); nz = (L == -1).sum(0)
    return pd.Series(np.where(nz == pres, "every run", np.where(nz == 0, "never", "some runs")))


noise_rows = []
for nm, rows in [("baseline noise (343-topic run)", noise0), ("final tool-layer noise (481 nodes)", noise_final)]:
    for k, runs in [("all_main", MAIN), ("T1_seed", grp["T1"]), ("T2_boot", grp["T2_boot"]), ("T2_sub", grp["T2_sub"]),
                    ("T3_knobs", grp["T3"]), ("T7_minilm", grp["T7"])]:
        vc = noise_cat(rows, runs).value_counts()
        noise_rows.append(dict(set=nm, n=len(rows), runs=k, every_run=int(vc.get("every run", 0)),
                               some_runs=int(vc.get("some runs", 0)), never=int(vc.get("never", 0))))
cat_main = noise_cat(noise0, MAIN)
noise_sector = pd.crosstab(pd.Series(skill_dom[noise0], name="sector"), pd.Series(cat_main.values, name="noise"))

# ---- Test 8 null ----
nb = labels["T8_null_seed42"]
nJ = pd.DataFrame({r: best_jacc(nb, labels[r])[0] for r in grp["T8"]})
null_mean = nJ.mean(1); null_ami = [run_ami(nb, labels[r]) for r in grp["T8"]]
null_info = dict(null_topics=int(len(set(nb) - {-1})), null_noise=int((nb == -1).sum()),
                 per_topic_mean_jacc_mean=round(null_mean.mean(), 4), median=round(null_mean.median(), 4),
                 bands={b: int((band(null_mean) == b).sum()) for b in BANDS},
                 ami_mean=round(float(np.mean(null_ami)), 4), dissolved_share=round(float((nJ <= 0.5).values.mean()), 4),
                 recovered_share=round(float((nJ > 0.75).values.mean()), 4),
                 run_topics={r: int(man.loc[r, "n_topics"]) for r in grp["T8"]})

pt.to_csv(OUT / "per_topic_stability.csv", index=False)
J.round(4).rename(index=tid).to_csv(OUT / "per_topic_jaccard_by_run.csv")
pd.DataFrame(pair_tab).to_csv(OUT / "pairs_summary.csv", index=False)
pd.DataFrame(hier_rows).to_csv(OUT / "hierarchy_summary.csv", index=False)
pd.DataFrame(noise_rows).to_csv(OUT / "noise_summary.csv", index=False)
noise_sector.to_csv(OUT / "noise_by_sector.csv")
null_mean.rename("mean_jacc").rename_axis("null_cluster").to_csv(OUT / "null_per_cluster_jaccard.csv")
extra = dict(hierarchy_baseline_matches_saved_ARI=h_check, run_ami={r: round(v, 4) for r, v in amis.items()},
             null=null_info, noise_final_in_baseline_noise=int(np.isin(noise_final, noise0).sum()),
             analysis_runtime_s=round(time.time() - t_start, 1))
(OUT / "analysis_extra.json").write_text(json.dumps(extra, indent=2, default=float))
print(json.dumps(h_check), null_info, extra["analysis_runtime_s"])
