"""Writes summary.md from sweep_measures.csv, median_J_ci.csv, analysis_extra.json, versions.json. Prose is fixed text."""
import json
from pathlib import Path
import pandas as pd
OUT = Path(__file__).parent
t = pd.read_csv(OUT / "sweep_measures.csv"); ci = pd.read_csv(OUT / "median_J_ci.csv", index_col=0)
ex = json.loads((OUT / "analysis_extra.json").read_text()); v = json.loads((OUT / "versions.json").read_text())
t["median_J (95% CI)"] = [f"{r.median_J:.3f} ({ci.loc[r.setting, 'ci_low']:.2f}-{ci.loc[r.setting, 'ci_high']:.2f})" for r in t.itertuples()]
t["noise"] = [f"{r.noise} ({r.noise_share:.0%})" for r in t.itertuples()]
t["L2/L3/L4 same parent"] = [f"{r.same_parent_L2:.2f} / {r.same_parent_L3:.2f} / {r.same_parent_L4:.2f}" for r in t.itertuples()]
cols = ["setting", "n_topics", "noise", "mean_J", "median_J (95% CI)", "median_J_unscaled", "highly stable", "stable",
        "pattern only", "don't trust", "pair_share_mean", "L2/L3/L4 same parent"]


def md(df):
    df = df.fillna("-")
    return "\n".join(["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)] +
                     ["| " + " | ".join(str(x) for x in r) + " |" for r in df.itertuples(index=False)])


rec = ex["recommended"]; c7 = ex["consensus"]["0.7"]; c8 = ex["consensus"]["0.8"]
L = ["# Granularity sweep by stability (2026-11-27)", "",
     "Goal: choose the clustering granularity by stability, following Greene, O'Callaghan & Cunningham (2014), *How Many "
     "Topics? Stability Analysis for Topic Models*, ECML PKDD. Bands follow Hennig (2007) (>= 0.85 highly stable, 0.75-0.85 "
     "stable, 0.6-0.75 pattern only, < 0.6 don't trust). **Stability is not correctness**: a reproducible topic can still be a "
     "poor group.", "",
     "## Recommendation", "",
     f"- **Keep the current setting, {rec} (UMAP n_neighbors 15, HDBSCAN min_cluster_size 10, 343 topics).** It meets the "
     "rule fixed before the results were seen (>= 100 topics, noise <= 35%, then the highest median subset Jaccard), and it also "
     "has the highest median of the ten sweep settings.",
     "- But the margin is not real: every setting's 95% interval overlaps (medians 0.50-0.57). Unlike Greene et al.'s "
     "topic models, there is **no stability peak**: coarser settings are not more stable per topic, they just have fewer topics. "
     "So stability does not pick a granularity here; usability (number of topics, noise) does.",
     "- Coarser settings give a steadier hierarchy (L2 same-parent 0.68-0.75 at min_cluster_size 30-50 vs 0.57-0.59 at 10) but "
     "only 43-99 topics, fewer than the 80 L2 groups the Ward cut needs at 50.",
     f"- Consensus >= 0.7 has the highest median (0.596) and pair share (0.93) but leaves {t.loc[t.setting == 'consensus_0.7', 'noise_share'].iloc[0]:.0%} "
     "of skills as noise, so it fails the noise rule. It is useful as a **core** layer: the 215 groups whose members co-cluster in >= 70% "
     "of runs are the safest topics to show.", "",
     "## Table", "", md(t[cols]), "",
     "- Subset test: 30 random 80% subsets per setting (rng [2028, b], independent of the 117 runs used for the consensus). "
     "Main Jaccard uses min_cluster_size scaled by 0.8 in the subsets (otherwise topics just above the minimum vanish, as found "
     "on 2026-11-27); `median_J_unscaled` is the unscaled check and is lower for every setting.",
     "- pair_share_mean = share of subset runs in which two skills of the same topic stay in one cluster. L2/L3/L4 = share of "
     "skills keeping their parent group (Ward cut 80/25/8 on each run's topic centroids, groups matched by best Jaccard). "
     "At min_cluster_size 50 there are fewer than 80 topics, so L2 has 46 / 43 groups.",
     "- 95% CI = 2,000 bootstrap resamples of the topics' Jaccard values (`median_J_ci.csv`).",
     f"- Consensus: co-association over the 117 runs of `../2026-11-27/runs/` ({c7['pairs_with_share']:,} skill pairs ever co-clustered), "
     "average linkage cut at distance 1 - threshold within connected components of the >= threshold graph (exact: a merged group "
     "always has mean co-association >= threshold), groups < 10 skills = noise. Evaluated against the n_neighbors 15 / "
     f"min_cluster_size 10 subset runs. Largest component: {c7['largest_component']} skills (0.7), {c8['largest_component']} (0.8). "
     "Caveat: consensus topics are built from runs of the same pipeline, so their high pair share is partly by construction.", "",
     "## Chart", "", "![n_topics vs median subset Jaccard](chart_topics_vs_stability.png)", "",
     f"## Review sample: 10 random topics of {rec} (rng seed 0; top 10 skills by mention count)", "",
     "For a human check of correctness. Topic ids are the cluster numbers of the saved 343-topic run (T + 4 digits in other files).", ""]
for r in ex["review_sample"]:
    L += [f"- **T{r['topic']:04d}** (size {r['size']}, subset J {r['subset_J']}): {r['top10']}"]
L += ["", "## Sources and settings", "",
      "- Runs: `sweep_runs.py` -> `runs/*.npz`, `runs/manifest.csv` (topics, noise, HDBSCAN and UMAP seconds per run).",
      "- Measures: `sweep_analyse.py` -> `sweep_measures.csv`, `per_topic_jaccard_by_setting.csv`, `consensus_labels.npz`, "
      "`analysis_extra.json`, chart. CI: `median_J_ci.csv`. This file: `make_summary.py`.",
      f"- Threads pinned: {v['threads_env']}; check: n_neighbors 15 / min_cluster_size 10 full run identical to the saved 343-topic "
      f"run = {ex['pin_check_identical_to_saved']}.",
      f"- Versions: python {v['python']}, umap {v['umap']}, scikit-learn {v['sklearn']}, numpy {v['numpy']}, scipy {v['scipy']}. "
      f"Seeds: UMAP 42, subsets [2028, b]. Runtime: runs {v['wall_clock_s']} s on {v['workers']} workers, analysis "
      f"{ex['analysis_runtime_s']} s.", "- Read-only: nothing outside this folder changed; no API calls.", ""]
(OUT / "summary.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L[:20]))
