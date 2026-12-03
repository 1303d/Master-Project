"""Membership strength per skill of the saved 343-topic run. Read-only; no clustering runs, no API calls.
Inputs: 117 runs in ../2026-11-27/runs/ (co-association), sweep runs ../2026-11-27-sweep/runs/nn15_*.npz (subset Jaccard)."""
import json, time
from pathlib import Path
import numpy as np, pandas as pd
from scipy.sparse import csr_matrix, triu

T0 = time.time()
P = Path(r"C:\master\data\processed\sprint3_batch3s_2026-11-18"); R = P / "canonical_er"
OUT = Path(__file__).parent; PREV = OUT.parent / "2026-11-27" / "runs"; SW = OUT.parent / "2026-11-27-sweep" / "runs"
CORE, EDGE = 0.7, 0.4
BANDS = ["highly stable", "stable", "pattern only", "don't trust"]
idx = pd.read_csv(R / "embeddings/skill_index.csv", keep_default_na=False); N = len(idx)
base = pd.read_csv(R / "clusters/hdbscan_10_umap10_ms1/assignments.csv", keep_default_na=False).cluster.to_numpy()
assert np.array_equal(np.load(PREV / "baseline.npz")["labels"], base)

# ---- co-association over the 117 main runs (same construction as the sweep consensus) ----
pm = pd.read_csv(PREV / "manifest.csv"); ids = list(pm.run_id[pm.test.isin(["T1", "T2_boot", "T2_sub", "T3"])])
assert len(ids) == 117
co = None; A = np.zeros((N, len(ids)), bool)
for k, rid in enumerate(ids):
    z = np.load(PREV / f"{rid}.npz"); l = np.full(N, -2); l[z["idx"]] = z["labels"]; A[:, k] = l != -2
    rr = np.flatnonzero(l >= 0)
    I = csr_matrix((np.ones(len(rr), np.int32), (rr, l[rr])), shape=(N, l.max() + 1)); c = I @ I.T
    co = c if co is None else co + c
co = triu(co, k=1).tocoo()
Ap = np.packbits(A, axis=1); POP = np.array([bin(i).count("1") for i in range(256)], np.int32)
pres = np.concatenate([POP[Ap[co.row[s:s + 2_000_000]] & Ap[co.col[s:s + 2_000_000]]].sum(1) for s in range(0, co.nnz, 2_000_000)])
S = csr_matrix((co.data / pres, (co.row, co.col)), shape=(N, N)); S = (S + S.T).tocsr()

# ---- strength and best alternative topic ----
K = base.max() + 1; mem = np.flatnonzero(base >= 0)
Tm = csr_matrix((np.ones(len(mem)), (mem, base[mem])), shape=(N, K))
M = np.asarray((S @ Tm).todense())                      # sum of co-association to each topic's members
size = np.bincount(base[mem], minlength=K)
own = np.where(base >= 0, base, 0)
strength = np.where(base >= 0, M[np.arange(N), own] / np.maximum(size[own] - 1, 1), np.nan)
alt_mean = M / size[None, :]                            # mean co-association with each topic
alt_mean[mem, base[mem]] = -1                           # exclude own topic
best_alt = alt_mean.argmax(1); best_alt_val = alt_mean[np.arange(N), best_alt]
label = np.select([strength >= CORE, strength >= EDGE], ["core", "edge"], "loose").astype(object)
label[base < 0] = "noise"

# ---- sector (dominant >= 50% of mentions, as in the 2026-11-27 report) ----
men = pd.read_csv(P / "prepared_mentions.csv", keep_default_na=False, usecols=["posting_id", "skill_key"])
er = pd.read_csv(R / "entity_resolution.csv", keep_default_na=False)
men["canon"] = men.skill_key.map(dict(zip(er.raw_name, er.canonical_name)))
men["sector"] = men.posting_id.map(pd.read_csv(r"C:\master\data\batch\batch3s_2000.csv").set_index("posting_id").sector)
men["row"] = men.canon.map(dict(zip(idx.skill_key, idx.vector_row)))
sec = pd.crosstab(men.row, men.sector).reindex(index=range(N), fill_value=0)
dom = sec.apply(lambda s: (s.idxmax() if s.max() / s.sum() >= 0.5 else "Mixed") if s.sum() else "Unknown", axis=1).to_numpy()
sid = er.drop_duplicates("canonical_name").set_index("canonical_name").canonical_skill_id

tid = lambda t: f"T{int(t):04d}"
df = pd.DataFrame({"skill_id": idx.skill_key.map(sid), "skill_key": idx.skill_key, "display_label": idx.display_label,
                   "mention_count": idx.mention_count, "topic_id": [tid(t) if t >= 0 else "" for t in base],
                   "strength": np.round(strength, 4), "label": label, "best_alt_topic": [tid(t) for t in best_alt],
                   "best_alt_strength": np.round(best_alt_val, 4), "sector": dom})
memb = df[df.topic_id != ""].copy()
memb[["skill_id", "skill_key", "display_label", "topic_id", "strength", "label", "best_alt_topic", "best_alt_strength",
      "mention_count", "sector"]].to_csv(OUT / "membership.csv", index=False)

overall = memb.label.value_counts().reindex(["core", "edge", "loose"]).to_dict()
by_sector = pd.crosstab(memb.sector, memb.label).reindex(columns=["core", "edge", "loose"], fill_value=0)
by_sector["core_share"] = (by_sector.core / by_sector.sum(1)).round(3); by_sector.to_csv(OUT / "membership_by_sector.csv")
names = pd.read_csv(P / "sprint4_er/topic_names.csv", keep_default_na=False).set_index("topic_id").name
by_topic = pd.crosstab(memb.topic_id, memb.label).reindex(columns=["core", "edge", "loose"], fill_value=0)
by_topic.insert(0, "name", by_topic.index.map(names)); by_topic["size"] = by_topic[["core", "edge", "loose"]].sum(1)
by_topic["core_share"] = (by_topic.core / by_topic["size"]).round(3)
by_topic["median_strength"] = memb.groupby("topic_id").strength.median().round(3)

# ---- loose skills: topic they co-cluster with most ----
loose = memb[memb.label == "loose"].sort_values("strength")[["skill_key", "display_label", "topic_id", "strength",
                                                             "best_alt_topic", "best_alt_strength", "mention_count"]]
loose["own_topic_name"] = loose.topic_id.map(names); loose["alt_topic_name"] = loose.best_alt_topic.map(names)
loose["alt_beats_own"] = loose.best_alt_strength > loose.strength
loose.to_csv(OUT / "loose_skills.csv", index=False)


# ---- subset Jaccard, all members vs core only (sweep nn15_mcs10 subset runs, scaled min_cluster_size) ----
def best_jacc(b, run):
    present = run != -2
    nref = pd.Series(b[(b >= 0) & present]).value_counts(); sz = pd.Series(run[run >= 0]).value_counts()
    m = (b >= 0) & (run >= 0); g = sorted(set(b[b >= 0])); J = pd.Series(np.nan, index=g); J[nref.index] = 0.0
    if m.any():
        ct = pd.crosstab(b[m], run[m])
        J[ct.index] = (ct.values / (nref[ct.index].values[:, None] + sz[ct.columns].values[None, :] - ct.values)).max(1)
    return J


def band_counts(J):
    b = np.select([J >= 0.85, J >= 0.75, J >= 0.6], BANDS[:3], BANDS[3]); return {k: int((b == k).sum()) for k in BANDS}


runs = []
for b in range(30):
    z = np.load(SW / f"nn15_sub{b:02d}.npz"); f = np.full(N, -2); f[z["idx"]] = z["mcs10_scaled"]; runs.append(f)
is_core = label == "core"
core_base = np.where(is_core, base, -1)
variants = {"all members": (base, runs),
            "core only (core skills as the only points)": (core_base, [np.where(is_core, r, -2) for r in runs]),
            "core topic vs full run cluster": (core_base, runs)}
jac_rows, perJ = [], {}
for name, (b, rs) in variants.items():
    J = pd.DataFrame({i: best_jacc(b, r) for i, r in enumerate(rs)}).mean(1); perJ[name] = J
    jac_rows.append({"variant": name, "topics": int(J.notna().sum()), "median_J": round(J.median(), 4),
                     "mean_J": round(J.mean(), 4), **band_counts(J.dropna())})
pj = pd.DataFrame(perJ); pj.index = [tid(t) for t in pj.index]
by_topic = by_topic.join(pj.rename(columns={"all members": "subset_J_all", "core only (core skills as the only points)": "subset_J_core",
                                            "core topic vs full run cluster": "subset_J_core_vs_full"}).round(4))
by_topic.to_csv(OUT / "membership_by_topic.csv")
pd.DataFrame(jac_rows).to_csv(OUT / "subset_jaccard_core.csv", index=False)

# ---- review sample checks ----
checks = []
for key in ["wsus", "financial reporting", "regulatory requirements"]:
    r = df[df.skill_key == key]
    checks.append(r.iloc[0][["skill_key", "topic_id", "strength", "label", "best_alt_topic", "best_alt_strength"]].to_dict()
                  if len(r) else {"skill_key": key, "found": False})
extra = {"overall": overall, "members": int(len(memb)), "noise_skills_excluded": int((base < 0).sum()),
         "topics_without_core": int((by_topic.core == 0).sum()), "loose_alt_beats_own": int(loose.alt_beats_own.sum()),
         "skill_id_missing": int(memb.skill_id.isna().sum()), "pairs_ever_coclustered": int(co.nnz),
         "checks": checks, "runtime_s": round(time.time() - T0, 1)}
(OUT / "membership_extra.json").write_text(json.dumps(extra, indent=2, default=str))
print(json.dumps(extra, indent=2, default=str)); print(by_sector); print(pd.DataFrame(jac_rows).to_string())
