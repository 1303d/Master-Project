# Skill taxonomy stability check (2026-11-27)

Read-only. Input: the final new-base clustering (bge-small-en-v1.5 on name + evidence, UMAP 10-D, HDBSCAN 10/1, seed 42 -> 343 topics; Ward cut B 80/25/8). Every number below comes from a run in this folder; source files are named under each table. **Stability is not correctness**: a topic can be reproduced every time and still be a poor or mixed group. Stability only says the grouping does not depend on luck (seed), on which skills happened to be sampled, or on small setting changes.

Thresholds follow Hennig (2007), *Cluster-wise assessment of cluster stability*, Computational Statistics & Data Analysis 52(1):258-271, with the band wording of his `fpc::clusterboot` documentation: mean Jaccard >= 0.85 highly stable, 0.75-0.85 stable, 0.6-0.75 a pattern but membership unclear, < 0.6 don't trust; a run with Jaccard <= 0.5 counts as 'dissolved', > 0.75 as 'recovered'. The `band` column in `per_topic_stability.csv` uses the Test 2 **80% subset** mean, not the bootstrap: in our bootstrap runs the duplicated skills formed extra dense clusters (430-492 topics and 1,021-1,359 noise skills per run, against 343 / 2,612 in the baseline), so bootstrap Jaccard is biased low for HDBSCAN here. Subsetting is the alternative resampling scheme in Hennig (2007). Bootstrap values are kept in `band_T2_boot`.

Sector of a topic = the sector with >= 50% of its skill mentions (from `prepared_mentions.csv` x `data/batch/batch3s_2000.csv`), else 'Mixed'.

## Verdict

- Reproducible: the original seed and settings give exactly the saved 343 topics (identical labels, Ward tree ARI 1.0). Caveat: forcing OpenBLAS/OMP to 1 thread changes the UMAP output (345 topics, ARI 0.89 vs saved; runs kept in `runs_threads1/`), so exact reproduction also needs the same BLAS thread setting.
- Not trivial: on shuffled embeddings the same pipeline gives clusters with mean seed Jaccard 0.13 and none above 0.6; the real topics score 0.69 (AMI 0.94 vs 0.29). The real structure is far above chance.
- Seed-stable, not sample-stable: changing only the seed keeps 166 of 343 topics at >= 0.75. Dropping 20% of skills keeps only 39 at >= 0.75 (median 0.51, matching the earlier 5-subsample check in `canonical_er/stability.csv`, median 0.51). By Hennig's bands, most topics show a pattern but not a fixed membership.
- Two effects drive low subset Jaccard, so it overstates instability: (1) all 82 topics with fewer than 13 skills are 'shaky' by construction, because an 80% subset leaves them below min_cluster_size 10 and they turn into noise (mean J 0.32 vs 0.56 for larger topics; size vs stability Spearman 0.62); (2) 133 of the 304 shaky topics keep >= 75% of their members in one cluster but are merged into a bigger one ('contain_T2_sub' column). Among the 261 topics with >= 13 skills: 14 highly stable, 25 stable, 67 pattern only, 155 don't trust.
- Most sensitive setting: UMAP n_neighbors (mean J 0.54-0.56 at 7 or 30). HDBSCAN settings move little (0.82-0.95). Swapping the embedding model (MiniLM) keeps only 35 topics at >= 0.75: the topics depend strongly on the bge-small embedding.
- Hierarchy: about 54-62% of skills keep the same parent group across seed runs (L3 lowest), 51-58% under 80% subsets. Treat the 80/25/8 levels as a browsing aid, not a fixed structure.
- Noise is not a fixed set: with seed changes only, 521 of the 2,612 noise skills are noise in every run and 105 never; the rest move in and out.
- No sector stands out: AI/Data, IT and Legal topics have similar stability; Legal and Mixed are slightly lower in most tests.
- Stability is not correctness. A stable topic can still be a poor group, and the review of names and members still decides quality.

## Step 0: reproduce

| check | value |
|---|---|
| saved_topics | 343 |
| saved_noise | 2612 |
| fresh_topics | 343 |
| fresh_noise | 2612 |
| fresh_umap_equals_cached_umap | True |
| fresh_labels_identical_to_saved | True |
| fresh_ari_vs_saved | 1.0 |

Runtime one full run: UMAP 31.4 s + HDBSCAN 0.9 s (seeded UMAP is single-threaded). Saved Ward tree re-built from the rerun: ARI vs `sprint4_er/hierarchy.csv` = {'L2': 1.0, 'L3': 1.0, 'L4': 1.0}. Source: `step0_reproduce.json`, `analysis_extra.json`.

**Note on noise:** the 343-topic run has **2,612** noise skills, not 1,714. 1,714 is the noise of the later tool layer (`clusters/final`, 481 nodes, partly LLM-built), which a UMAP+HDBSCAN rerun cannot reproduce. Test 6 reports both (all 1714 of the 1,714 are inside the 2,612).

## Runs

| test | runs | mean runtime s | total runtime s |
|---|---|---|---|
| T0 | 1 | 29.8 | 29.8 |
| T1 | 10 | 18.9 | 188.9 |
| T2_boot | 50 | 7.9 | 397.2 |
| T2_sub | 50 | 13.5 | 674.0 |
| T3 | 7 | 8.5 | 59.6 |
| T7 | 1 | 8.1 | 8.1 |
| T8 | 10 | 9.6 | 96.4 |
| T8_base | 1 | 9.7 | 9.7 |

Wall clock for all runs: 294.5 s on 6 worker processes; analysis 34.5 s. B = 50 bootstrap + 50 subset runs (one run ~30 s, so 100 runs fit in a few minutes in parallel). Seeds and versions: `versions.json`; every run: `runs/manifest.csv`.

## Test 1: seed test (10 seeds, 1-10)

Seed alone matters little at the run level (AMI 0.93-0.94 for all 10 seeds), but per topic it matters: 101 topics fall below 0.6 because their members are split or merged differently.

### Per-topic mean Jaccard vs baseline, 10 seed runs

| sector (dominant) | topics | mean J | median J | highly stable | stable | pattern only | don't trust |
|---|---|---|---|---|---|---|---|
| AI/Data | 93 | 0.711 | 0.748 | 25 | 21 | 24 | 23 |
| IT | 146 | 0.696 | 0.752 | 47 | 26 | 26 | 47 |
| Legal | 73 | 0.673 | 0.723 | 23 | 9 | 20 | 21 |
| Mixed | 31 | 0.682 | 0.735 | 8 | 7 | 6 | 10 |
| All | 343 | 0.694 | 0.736 | 103 | 63 | 76 | 101 |

Mean per topic over runs: dissolved_T1_seed 2.34, recovered_T1_seed 5.2

Run-level AMI vs baseline (skills clustered in both): seed1 0.9399, seed2 0.9364, seed3 0.9395, seed4 0.9413, seed5 0.9352, seed6 0.9379, seed7 0.9305, seed8 0.9308, seed9 0.9325, seed10 0.9381

Source: `per_topic_stability.csv` (jacc_T1_seed), `per_topic_jaccard_by_run.csv`, `analysis_extra.json`.

## Test 2: bootstrap and 80% subset (Hennig 2007)

Hennig's resampling test. Under both schemes most topics fall below 0.6. The subset scheme is the fairer one for HDBSCAN here (see the note above on bootstrap duplicates); the bootstrap row is shown for completeness.

### 2a Bootstrap (B = 50, resample skills with replacement, UMAP seed 42)

| sector (dominant) | topics | mean J | median J | highly stable | stable | pattern only | don't trust |
|---|---|---|---|---|---|---|---|
| AI/Data | 93 | 0.435 | 0.42 | 0 | 1 | 11 | 81 |
| IT | 146 | 0.446 | 0.453 | 0 | 2 | 17 | 127 |
| Legal | 73 | 0.421 | 0.407 | 0 | 0 | 10 | 63 |
| Mixed | 31 | 0.39 | 0.37 | 0 | 0 | 2 | 29 |
| All | 343 | 0.432 | 0.424 | 0 | 3 | 40 | 300 |

Mean per topic over runs: dissolved_T2_boot 32.34, recovered_T2_boot 5.12

### 2b Random 80% subset (B = 50)

| sector (dominant) | topics | mean J | median J | highly stable | stable | pattern only | don't trust |
|---|---|---|---|---|---|---|---|
| AI/Data | 93 | 0.517 | 0.52 | 5 | 4 | 19 | 65 |
| IT | 146 | 0.51 | 0.52 | 5 | 15 | 32 | 94 |
| Legal | 73 | 0.467 | 0.474 | 4 | 4 | 10 | 55 |
| Mixed | 31 | 0.483 | 0.564 | 0 | 2 | 7 | 22 |
| All | 343 | 0.5 | 0.513 | 14 | 25 | 68 | 236 |

Mean per topic over runs: dissolved_T2_sub 24.45, recovered_T2_sub 12.4

Jaccard on skills present in both (bootstrap duplicates count once). Columns dissolved_* / recovered_* in `per_topic_stability.csv` = number of runs (of 50) with J <= 0.5 / J > 0.75.

## Test 3: knob test (one setting at a time; baseline mcs 10, ms 1, n_neighbors 15, n_components 10)

HDBSCAN min_cluster_size and min_samples change the number of topics but keep members together (AMI 0.97-0.99). UMAP n_neighbors changes the groups the most; n_components 5 or 15 sits in between.

| run_id | n_topics | noise_unique | mean J vs baseline | topics >= 0.75 | AMI |
|---|---|---|---|---|---|
| T3_mcs8 | 444 | 2586 | 0.947 | 308 | 0.9731 |
| T3_mcs12 | 285 | 2736 | 0.82 | 264 | 0.9894 |
| T3_ms3 | 325 | 2898 | 0.907 | 316 | 0.9946 |
| T3_nn7 | 411 | 2291 | 0.562 | 95 | 0.8541 |
| T3_nn30 | 301 | 3514 | 0.544 | 106 | 0.909 |
| T3_nc5 | 348 | 2731 | 0.75 | 217 | 0.9515 |
| T3_nc15 | 344 | 2844 | 0.735 | 214 | 0.9554 |

### Mean over the 7 knob runs, per sector

| sector (dominant) | topics | mean J | median J | highly stable | stable | pattern only | don't trust |
|---|---|---|---|---|---|---|---|
| AI/Data | 93 | 0.759 | 0.795 | 31 | 22 | 26 | 14 |
| IT | 146 | 0.761 | 0.779 | 51 | 26 | 46 | 23 |
| Legal | 73 | 0.736 | 0.788 | 18 | 25 | 18 | 12 |
| Mixed | 31 | 0.725 | 0.737 | 11 | 4 | 10 | 6 |
| All | 343 | 0.752 | 0.78 | 111 | 77 | 100 | 55 |

## Test 4: pair test (consensus)

Pairs that share a baseline topic stay together in 58% of seed runs and 58% of 80% subset runs; only 20% of pairs stay together in >= 90% of subset runs. With MiniLM, 29% of pairs stay together.

| runs | n_runs | n_pairs | mean_share_together | pairs_ge_0_9 | pairs_lt_0_5 |
|---|---|---|---|---|---|
| all_main | 117 | 178998 | 0.508 | 0.0971 | 0.5355 |
| T1_seed | 10 | 178998 | 0.5819 | 0.3228 | 0.4147 |
| T2_boot | 50 | 178998 | 0.294 | 0.0456 | 0.7491 |
| T2_sub | 50 | 178998 | 0.5774 | 0.1977 | 0.4079 |
| T3_knobs | 7 | 178998 | 0.6945 | 0.2223 | 0.2869 |
| T7_minilm | 1 | 178998 | 0.2933 | 0.2933 | 0.7067 |

share = runs in which both skills are present and in the same cluster / runs in which both are present; pairs = all skill pairs that share a baseline topic. Source: `pairs_summary.csv`; per topic `pair_*` columns.

### Per-topic mean pair share over all main runs, per sector

| sector (dominant) | topics | mean J | median J | highly stable | stable | pattern only | don't trust |
|---|---|---|---|---|---|---|---|
| AI/Data | 93 | 0.622 | 0.593 | 7 | 21 | 18 | 47 |
| IT | 146 | 0.638 | 0.655 | 21 | 28 | 39 | 58 |
| Legal | 73 | 0.59 | 0.608 | 2 | 11 | 24 | 36 |
| Mixed | 31 | 0.566 | 0.567 | 2 | 4 | 8 | 17 |
| All | 343 | 0.617 | 0.634 | 32 | 64 | 89 | 158 |

## Test 5: hierarchy test

Groups are matched by best Jaccard. All runs give exactly 80 / 25 / 8 groups (the cut forces it), so the question is only whether the same skills land together.

| runs | level | n_runs | share_same_parent | share_same_parent_if_clustered | min_run | groups_in_runs |
|---|---|---|---|---|---|---|
| T1_seed | L2 (80) | 10 | 0.6224 | 0.7134 | 0.5951 | 80-80 |
| T1_seed | L3 (25) | 10 | 0.5406 | 0.6197 | 0.5155 | 25-25 |
| T1_seed | L4 (8) | 10 | 0.608 | 0.697 | 0.576 | 8-8 |
| T2_boot | L2 (80) | 50 | 0.4965 | 0.5784 | 0.4471 | 80-80 |
| T2_boot | L3 (25) | 50 | 0.4535 | 0.5289 | 0.4088 | 25-25 |
| T2_boot | L4 (8) | 50 | 0.5271 | 0.6147 | 0.4592 | 8-8 |
| T2_sub | L2 (80) | 50 | 0.5779 | 0.6848 | 0.5275 | 80-80 |
| T2_sub | L3 (25) | 50 | 0.5051 | 0.6008 | 0.4119 | 25-25 |
| T2_sub | L4 (8) | 50 | 0.5638 | 0.6706 | 0.4848 | 8-8 |
| T3_knobs | L2 (80) | 7 | 0.6919 | 0.7642 | 0.532 | 80-80 |
| T3_knobs | L3 (25) | 7 | 0.5951 | 0.6589 | 0.4903 | 25-25 |
| T3_knobs | L4 (8) | 7 | 0.6348 | 0.6997 | 0.4114 | 8-8 |
| T7_minilm | L2 (80) | 1 | 0.451 | 0.5465 | 0.451 | 80-80 |
| T7_minilm | L3 (25) | 1 | 0.387 | 0.4701 | 0.387 | 25-25 |
| T7_minilm | L4 (8) | 1 | 0.4475 | 0.5437 | 0.4475 | 8-8 |

Each run's topics get their own Ward tree (unit centroids, cuts 80/25/8, same as `scripts/sprint4_3s.py`). Baseline groups are matched to run groups by best Jaccard on skills; a skill keeps its parent if it sits in the matched group. `share_same_parent` counts run-noise skills as not kept; `_if_clustered` only counts skills clustered in the run. Source: `hierarchy_summary.csv`; per topic `same_parent_L2/L3/L4`.

## Test 6: noise test

Pooled over all 117 main runs no noise skill is noise every time, because the min_cluster_size 8 and min_samples 3 runs change noise a lot. The seed-only row is the clean test. Of the 1,714 tool-layer noise skills, all are inside the 2,612 and they behave the same way.

| set | n | runs | every_run | some_runs | never |
|---|---|---|---|---|---|
| baseline noise (343-topic run) | 2612 | all_main | 0 | 2612 | 0 |
| baseline noise (343-topic run) | 2612 | T1_seed | 521 | 1986 | 105 |
| baseline noise (343-topic run) | 2612 | T2_boot | 0 | 2602 | 10 |
| baseline noise (343-topic run) | 2612 | T2_sub | 0 | 2595 | 17 |
| baseline noise (343-topic run) | 2612 | T3_knobs | 501 | 2111 | 0 |
| baseline noise (343-topic run) | 2612 | T7_minilm | 872 | 0 | 1740 |
| final tool-layer noise (481 nodes) | 1714 | all_main | 0 | 1714 | 0 |
| final tool-layer noise (481 nodes) | 1714 | T1_seed | 334 | 1311 | 69 |
| final tool-layer noise (481 nodes) | 1714 | T2_boot | 0 | 1707 | 7 |
| final tool-layer noise (481 nodes) | 1714 | T2_sub | 0 | 1700 | 14 |
| final tool-layer noise (481 nodes) | 1714 | T3_knobs | 334 | 1380 | 0 |
| final tool-layer noise (481 nodes) | 1714 | T7_minilm | 523 | 0 | 1191 |

Per skill sector (all main runs, baseline 2,612 noise skills):

| sector | some runs |
|---|---|
| AI/Data | 817 |
| IT | 1142 |
| Legal | 648 |
| Mixed | 5 |

Source: `noise_summary.csv`, `noise_by_sector.csv`.

## Test 7: embedding swap (all-MiniLM-L6-v2, local, same embed_text)

One run with all-MiniLM-L6-v2 on the same text (UMAP seed 42, HDBSCAN 10/1). 385 topics, AMI 0.73 vs baseline. Lower agreement than any knob change: the embedding model is the biggest single choice.

### Per-topic Jaccard vs baseline (one run)

| sector (dominant) | topics | mean J | median J | highly stable | stable | pattern only | don't trust |
|---|---|---|---|---|---|---|---|
| AI/Data | 93 | 0.412 | 0.368 | 1 | 7 | 15 | 70 |
| IT | 146 | 0.421 | 0.418 | 7 | 11 | 15 | 113 |
| Legal | 73 | 0.412 | 0.348 | 4 | 4 | 10 | 55 |
| Mixed | 31 | 0.365 | 0.34 | 0 | 1 | 2 | 28 |
| All | 343 | 0.412 | 0.387 | 12 | 23 | 42 | 266 |

MiniLM run: 385 topics, 2348 noise; AMI vs baseline 0.7273. Pair share and hierarchy rows for T7 are in the Test 4 and Test 5 tables. Model and revision: `embeddings_minilm/metadata.json`.

## Test 8: null baseline (each embedding dimension shuffled across skills)

Each of the 384 dimensions was permuted independently across skills (seed 7), which keeps the value distribution but removes the meaning. Real topics are far more stable than these null clusters.

| measure | real | null |
|---|---|---|
| topics in seed-42 run | 343.0 | 363.0 |
| noise skills | 2612.0 | 4336.0 |
| mean per-topic Jaccard over 10 seeds | 0.694 | 0.1286 |
| median per-topic Jaccard | 0.736 | 0.1214 |
| mean AMI vs seed-42 run | 0.936 | 0.2941 |
| topics 'highly stable' | 103.0 | 0.0 |
| topics 'stable' | 63.0 | 0.0 |
| topics 'pattern only' | 76.0 | 0.0 |
| topics 'don't trust' | 101.0 | 363.0 |

Null clusters are compared with the null seed-42 run, exactly like Test 1. Source: `analysis_extra.json` (null), `null_per_cluster_jaccard.csv`.

## Band counts per test (all 343 topics)

| test | highly stable | stable | pattern only | don't trust |
|---|---|---|---|---|
| T1 seed | 103 | 63 | 76 | 101 |
| T2 bootstrap | 0 | 3 | 40 | 300 |
| T2 80% subset (band column) | 14 | 25 | 68 | 236 |
| T3 knobs (mean of 7) | 111 | 77 | 100 | 55 |
| T7 MiniLM | 12 | 23 | 42 | 266 |

## Files

- `per_topic_stability.csv`: one row per topic (all tests; contain_* = share of members kept in one cluster). `shaky_topics.md`: topics with 80% subset mean < 0.75.
- Charts: `chart_jaccard_hist.png`, `chart_stability_vs_size.png`, `chart_real_vs_null.png`.
- Code: `step0_reproduce.py`, `run_all.py`, `analyse.py`, `make_report.py` (run in this order). Nothing outside this folder was changed.
