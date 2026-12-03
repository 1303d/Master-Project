"""Phase 3: tables, charts and shaky-topic list from analyse.py outputs. Verdict text lives in verdicts.json."""
import json
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).parent
R = Path(r"C:\master\data\processed\sprint3_batch3s_2026-11-18\canonical_er")
pt = pd.read_csv(OUT / "per_topic_stability.csv", keep_default_na=False)
man = pd.read_csv(OUT / "runs/manifest.csv")
ex = json.loads((OUT / "analysis_extra.json").read_text())
s0 = json.loads((OUT / "step0_reproduce.json").read_text())
ver = json.loads((OUT / "versions.json").read_text())
V = json.loads((OUT / "verdicts.json").read_text()) if (OUT / "verdicts.json").exists() else {}
BANDS = ["highly stable", "stable", "pattern only", "don't trust"]
SECT = ["AI/Data", "IT", "Legal", "Mixed"]
BLUE, ORANGE, INK, INK2 = "#257de0", "#f47230", "#191919", "#666666"


def md(df):
    cols = list(df.columns)
    rows = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    rows += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(rows)


def bandcount(col):
    b = np.select([pt[col] >= 0.85, pt[col] >= 0.75, pt[col] >= 0.6], BANDS[:3], BANDS[3])
    return {k: int((b == k).sum()) for k in BANDS}


def per_sector(col):
    rows = []
    for s in SECT + ["All"]:
        d = pt if s == "All" else pt[pt.dominant_sector == s]
        if not len(d):
            continue
        b = np.select([d[col] >= 0.85, d[col] >= 0.75, d[col] >= 0.6], BANDS[:3], BANDS[3])
        rows.append({"sector (dominant)": s, "topics": len(d), "mean J": round(d[col].mean(), 3),
                     "median J": round(d[col].median(), 3), **{k: int((b == k).sum()) for k in BANDS}})
    return md(pd.DataFrame(rows))


def test_block(title, col, extra_cols=()):
    out = [f"### {title}", "", per_sector(col), ""]
    if extra_cols:
        d = pt[list(extra_cols)].mean().round(2)
        out += ["Mean per topic over runs: " + ", ".join(f"{c} {v}" for c, v in d.items()), ""]
    return out


rt = man.groupby("test").runtime_s.agg(["count", "mean", "sum"]).round(1).reset_index()
L = ["# Skill taxonomy stability check (2026-11-27)", "",
     "Read-only. Input: the final new-base clustering (bge-small-en-v1.5 on name + evidence, UMAP 10-D, HDBSCAN 10/1, "
     "seed 42 -> 343 topics; Ward cut B 80/25/8). Every number below comes from a run in this folder; source files are named "
     "under each table. **Stability is not correctness**: a topic can be reproduced every time and still be a poor or mixed "
     "group. Stability only says the grouping does not depend on luck (seed), on which skills happened to be sampled, or on "
     "small setting changes.", "",
     "Thresholds follow Hennig (2007), *Cluster-wise assessment of cluster stability*, Computational Statistics & Data Analysis "
     "52(1):258-271, with the band wording of his `fpc::clusterboot` documentation: mean Jaccard >= 0.85 highly stable, "
     "0.75-0.85 stable, 0.6-0.75 a pattern but membership unclear, < 0.6 don't trust; a run with Jaccard <= 0.5 counts as "
     "'dissolved', > 0.75 as 'recovered'. The `band` column in `per_topic_stability.csv` uses the Test 2 **80% subset** "
     "mean, not the bootstrap: in our bootstrap runs the duplicated skills formed extra dense clusters (430-492 topics and "
     "1,021-1,359 noise skills per run, against 343 / 2,612 in the baseline), so bootstrap Jaccard is biased low for HDBSCAN "
     "here. Subsetting is the alternative resampling scheme in Hennig (2007). Bootstrap values are kept in `band_T2_boot`.", "",
     "Sector of a topic = the sector with >= 50% of its skill mentions (from `prepared_mentions.csv` x `data/batch/batch3s_2000.csv`), "
     "else 'Mixed'.", ""]
if V.get("headline"):
    L += ["## Verdict", ""] + [f"- {x}" for x in V["headline"]] + [""]
L += ["## Step 0: reproduce", "",
      md(pd.DataFrame([{"check": k, "value": s0[k]} for k in ["saved_topics", "saved_noise", "fresh_topics", "fresh_noise",
                                                             "fresh_umap_equals_cached_umap", "fresh_labels_identical_to_saved",
                                                             "fresh_ari_vs_saved"]])), "",
      f"Runtime one full run: UMAP {s0['runtime_s']['umap']} s + HDBSCAN {s0['runtime_s']['hdbscan']} s (seeded UMAP is single-threaded). "
      f"Saved Ward tree re-built from the rerun: ARI vs `sprint4_er/hierarchy.csv` = {ex['hierarchy_baseline_matches_saved_ARI']}. "
      "Source: `step0_reproduce.json`, `analysis_extra.json`.", "",
      "**Note on noise:** the 343-topic run has **2,612** noise skills, not 1,714. 1,714 is the noise of the later tool layer "
      "(`clusters/final`, 481 nodes, partly LLM-built), which a UMAP+HDBSCAN rerun cannot reproduce. Test 6 reports both "
      f"(all {ex['noise_final_in_baseline_noise']} of the 1,714 are inside the 2,612).", "",
      "## Runs", "", md(rt.rename(columns={"count": "runs", "mean": "mean runtime s", "sum": "total runtime s"})), "",
      f"Wall clock for all runs: {ver['wall_clock_phase1_s']} s on {ver['workers']} worker processes; analysis "
      f"{ex['analysis_runtime_s']} s. B = {ver['B_bootstrap']} bootstrap + {ver['B_subset']} subset runs (one run ~30 s, so "
      "100 runs fit in a few minutes in parallel). Seeds and versions: `versions.json`; every run: `runs/manifest.csv`.", ""]
if V.get("t1"):
    L += ["## Test 1: seed test (10 seeds, 1-10)", "", V["t1"], ""]
L += test_block("Per-topic mean Jaccard vs baseline, 10 seed runs", "jacc_T1_seed", ["dissolved_T1_seed", "recovered_T1_seed"])
L += ["Run-level AMI vs baseline (skills clustered in both): " +
      ", ".join(f"{k.split('_')[-1]} {v}" for k, v in ex["run_ami"].items() if k.startswith("T1_")), "",
      "Source: `per_topic_stability.csv` (jacc_T1_seed), `per_topic_jaccard_by_run.csv`, `analysis_extra.json`.", ""]
L += ["## Test 2: bootstrap and 80% subset (Hennig 2007)", "", V.get("t2", ""), ""]
L += test_block("2a Bootstrap (B = 50, resample skills with replacement, UMAP seed 42)", "jacc_T2_boot",
                ["dissolved_T2_boot", "recovered_T2_boot"])
L += test_block("2b Random 80% subset (B = 50)", "jacc_T2_sub", ["dissolved_T2_sub", "recovered_T2_sub"])
L += ["Jaccard on skills present in both (bootstrap duplicates count once). Columns dissolved_* / recovered_* in "
      "`per_topic_stability.csv` = number of runs (of 50) with J <= 0.5 / J > 0.75.", ""]
knob = man[man.test == "T3"][["run_id", "n_topics", "noise_unique"]].copy()
knob["mean J vs baseline"] = [round(pt[f"jacc_{r}"].mean(), 3) for r in knob.run_id]
knob["topics >= 0.75"] = [int((pt[f"jacc_{r}"] >= 0.75).sum()) for r in knob.run_id]
knob["AMI"] = [ex["run_ami"][r] for r in knob.run_id]
L += ["## Test 3: knob test (one setting at a time; baseline mcs 10, ms 1, n_neighbors 15, n_components 10)", "",
      V.get("t3", ""), "", md(knob), ""]
L += test_block("Mean over the 7 knob runs, per sector", "jacc_T3_mean")
pairs = pd.read_csv(OUT / "pairs_summary.csv")
L += ["## Test 4: pair test (consensus)", "", V.get("t4", ""), "", md(pairs), "",
      "share = runs in which both skills are present and in the same cluster / runs in which both are present; "
      "pairs = all skill pairs that share a baseline topic. Source: `pairs_summary.csv`; per topic `pair_*` columns.", ""]
L += test_block("Per-topic mean pair share over all main runs, per sector", "pair_all_main")
hier = pd.read_csv(OUT / "hierarchy_summary.csv")
L += ["## Test 5: hierarchy test", "", V.get("t5", ""), "", md(hier), "",
      "Each run's topics get their own Ward tree (unit centroids, cuts 80/25/8, same as `scripts/sprint4_3s.py`). Baseline "
      "groups are matched to run groups by best Jaccard on skills; a skill keeps its parent if it sits in the matched group. "
      "`share_same_parent` counts run-noise skills as not kept; `_if_clustered` only counts skills clustered in the run. "
      "Source: `hierarchy_summary.csv`; per topic `same_parent_L2/L3/L4`.", ""]
noise = pd.read_csv(OUT / "noise_summary.csv")
ns = pd.read_csv(OUT / "noise_by_sector.csv")
L += ["## Test 6: noise test", "", V.get("t6", ""), "", md(noise), "",
      "Per skill sector (all main runs, baseline 2,612 noise skills):", "", md(ns), "",
      "Source: `noise_summary.csv`, `noise_by_sector.csv`.", ""]
L += ["## Test 7: embedding swap (all-MiniLM-L6-v2, local, same embed_text)", "", V.get("t7", ""), ""]
L += test_block("Per-topic Jaccard vs baseline (one run)", "jacc_T7_minilm")
t7 = man[man.run_id == "T7_minilm"].iloc[0]
L += [f"MiniLM run: {t7.n_topics} topics, {t7.noise_unique} noise; AMI vs baseline {ex['run_ami']['T7_minilm']}. "
      f"Pair share and hierarchy rows for T7 are in the Test 4 and Test 5 tables. Model and revision: "
      "`embeddings_minilm/metadata.json`.", ""]
nl = ex["null"]
real_t1 = pt.jacc_T1_seed
L += ["## Test 8: null baseline (each embedding dimension shuffled across skills)", "", V.get("t8", ""), "",
      md(pd.DataFrame([
          {"measure": "topics in seed-42 run", "real": s0["saved_topics"], "null": nl["null_topics"]},
          {"measure": "noise skills", "real": s0["saved_noise"], "null": nl["null_noise"]},
          {"measure": "mean per-topic Jaccard over 10 seeds", "real": round(real_t1.mean(), 3), "null": nl["per_topic_mean_jacc_mean"]},
          {"measure": "median per-topic Jaccard", "real": round(real_t1.median(), 3), "null": nl["median"]},
          {"measure": "mean AMI vs seed-42 run", "real": round(np.mean([v for k, v in ex["run_ami"].items() if k.startswith("T1_")]), 3),
           "null": nl["ami_mean"]},
          *[{"measure": f"topics '{b}'", "real": bandcount("jacc_T1_seed")[b], "null": nl["bands"][b]} for b in BANDS]])), "",
      "Null clusters are compared with the null seed-42 run, exactly like Test 1. Source: `analysis_extra.json` (null), "
      "`null_per_cluster_jaccard.csv`.", ""]
L += ["## Band counts per test (all 343 topics)", "",
      md(pd.DataFrame([{"test": t, **bandcount(c)} for t, c in
                       [("T1 seed", "jacc_T1_seed"), ("T2 bootstrap", "jacc_T2_boot"), ("T2 80% subset (band column)", "jacc_T2_sub"),
                        ("T3 knobs (mean of 7)", "jacc_T3_mean"), ("T7 MiniLM", "jacc_T7_minilm")]])), "",
      "## Files", "", "- `per_topic_stability.csv`: one row per topic (all tests; contain_* = share of members kept in one cluster). `shaky_topics.md`: topics with 80% subset mean < 0.75.",
      "- Charts: `chart_jaccard_hist.png`, `chart_stability_vs_size.png`, `chart_real_vs_null.png`.",
      "- Code: `step0_reproduce.py`, `run_all.py`, `analyse.py`, `make_report.py` (run in this order). Nothing outside this folder was changed.", ""]
(OUT / "summary.md").write_text("\n".join(L), encoding="utf-8")

# ---- shaky topics ----
idx = pd.read_csv(R / "embeddings/skill_index.csv", keep_default_na=False)
base = np.load(OUT / "runs/baseline.npz")["labels"]
idx["topic_id"] = [f"T{int(c):04d}" if c >= 0 else "" for c in base]
top = idx[idx.topic_id != ""].sort_values("mention_count", ascending=False).groupby("topic_id").display_label.apply(lambda s: "; ".join(s.head(10)))
sh = pt[pt.jacc_T2_sub < 0.75].sort_values("jacc_T2_sub")
S = ["# Shaky topics (80% subset mean Jaccard < 0.75) for human review", "",
     f"{len(sh)} of {len(pt)} topics. Sorted from least stable. Band from Test 2 80% subset runs (B = 50; Hennig 2007). "
     "Top 10 skills by mention count. 'kept-together' = mean share of members that stay in one cluster (high value + low J = "
     "merged into a bigger cluster, often still coherent). Topics with < 13 skills fall below min_cluster_size 10 in an 80% subset, "
     "so they look shaky by construction. Low stability means the members move between runs; it does not by itself mean the "
     "topic is wrong, and high stability does not mean it is right.", ""]
for r in sh.itertuples():
    S += [f"## {r.topic_id} {r.name} ({r.band}, J subset {r.jacc_T2_sub:.2f}, kept-together {r.contain_T2_sub:.2f}, boot {r.jacc_T2_boot:.2f}, seed {r.jacc_T1_seed:.2f}, size {r.size}, {r.dominant_sector})",
          "", f"{top.get(r.topic_id, '')}", ""]
(OUT / "shaky_topics.md").write_text("\n".join(S), encoding="utf-8")

# ---- charts ----
plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False})
bins = np.linspace(0, 1, 21)


def bandlines(ax):
    for x, lab in [(0.6, "0.6"), (0.75, "0.75"), (0.85, "0.85")]:
        ax.axvline(x, color=INK2, lw=1, ls="--"); ax.text(x, ax.get_ylim()[1] * 0.97, f" {lab}", color=INK2, fontsize=8, va="top")


fig, ax = plt.subplots(figsize=(7, 4))
ax.hist(pt.jacc_T2_sub, bins=bins, color=BLUE, edgecolor="white", linewidth=2)
bandlines(ax); ax.set_xlabel("mean Jaccard per topic (Test 2, 80% subsets, B = 50)"); ax.set_ylabel("topics")
ax.set_title("Subset stability of the 343 topics", color=INK, loc="left")
fig.tight_layout(); fig.savefig(OUT / "chart_jaccard_hist.png", dpi=150); plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 4))
ax.scatter(pt["size"], pt.jacc_T2_sub, s=22, color=BLUE, edgecolors="white", linewidths=0.8)
ax.set_xscale("log"); ax.set_xlabel("topic size (skills, log scale)"); ax.set_ylabel("mean Jaccard (80% subsets)")
for y in (0.6, 0.75, 0.85):
    ax.axhline(y, color=INK2, lw=1, ls="--")
rho = pt[["size", "jacc_T2_sub"]].corr(method="spearman").iloc[0, 1]
ax.set_title(f"Stability vs topic size (Spearman rho = {rho:.2f})", color=INK, loc="left")
fig.tight_layout(); fig.savefig(OUT / "chart_stability_vs_size.png", dpi=150); plt.close(fig)

nullj = pd.read_csv(OUT / "null_per_cluster_jaccard.csv").mean_jacc
fig, ax = plt.subplots(figsize=(7, 4))
w = np.ones(len(pt)) / len(pt); wn = np.ones(len(nullj)) / len(nullj)
ax.hist(pt.jacc_T1_seed, bins=bins, weights=w, color=BLUE, edgecolor="white", linewidth=2, label=f"real embeddings ({len(pt)} topics)")
ax.hist(nullj, bins=bins, weights=wn, color=ORANGE, edgecolor="white", linewidth=2, alpha=0.85, label=f"shuffled embeddings ({len(nullj)} clusters)")
bandlines(ax); ax.set_xlabel("mean Jaccard per cluster over 10 seeds (Test 1 measure)"); ax.set_ylabel("share of clusters")
ax.legend(frameon=False, labelcolor=INK); ax.set_title("Seed stability: real vs null", color=INK, loc="left")
fig.tight_layout(); fig.savefig(OUT / "chart_real_vs_null.png", dpi=150); plt.close(fig)
print("report written; shaky", len(sh), "rho", round(rho, 3))
