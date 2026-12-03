# Granularity sweep by stability (2026-11-27)

Goal: choose the clustering granularity by stability, following Greene, O'Callaghan & Cunningham (2014), *How Many Topics? Stability Analysis for Topic Models*, ECML PKDD. Bands follow Hennig (2007) (>= 0.85 highly stable, 0.75-0.85 stable, 0.6-0.75 pattern only, < 0.6 don't trust). **Stability is not correctness**: a reproducible topic can still be a poor group.

## Recommendation

- **Keep the current setting, nn15_mcs10 (UMAP n_neighbors 15, HDBSCAN min_cluster_size 10, 343 topics).** It meets the rule fixed before the results were seen (>= 100 topics, noise <= 35%, then the highest median subset Jaccard), and it also has the highest median of the ten sweep settings.
- But the margin is not real: every setting's 95% interval overlaps (medians 0.50-0.57). Unlike Greene et al.'s topic models, there is **no stability peak**: coarser settings are not more stable per topic, they just have fewer topics. So stability does not pick a granularity here; usability (number of topics, noise) does.
- Coarser settings give a steadier hierarchy (L2 same-parent 0.68-0.75 at min_cluster_size 30-50 vs 0.57-0.59 at 10) but only 43-99 topics, fewer than the 80 L2 groups the Ward cut needs at 50.
- Consensus >= 0.7 has the highest median (0.596) and pair share (0.93) but leaves 67% of skills as noise, so it fails the noise rule. It is useful as a **core** layer: the 215 groups whose members co-cluster in >= 70% of runs are the safest topics to show.

## Table

| setting | n_topics | noise | mean_J | median_J (95% CI) | median_J_unscaled | highly stable | stable | pattern only | don't trust | pair_share_mean | L2/L3/L4 same parent |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nn15_mcs10 | 343 | 2612 (24%) | 0.5622 | 0.570 (0.55-0.60) | 0.5031 | 16 | 43 | 93 | 191 | 0.4638 | 0.56 / 0.49 / 0.55 |
| nn15_mcs15 | 223 | 3073 (28%) | 0.5476 | 0.559 (0.54-0.59) | 0.5087 | 12 | 16 | 66 | 129 | 0.5402 | 0.62 / 0.54 / 0.59 |
| nn15_mcs20 | 168 | 3374 (31%) | 0.5534 | 0.568 (0.52-0.60) | 0.4859 | 10 | 14 | 46 | 98 | 0.5992 | 0.64 / 0.57 / 0.59 |
| nn15_mcs30 | 99 | 3437 (31%) | 0.55 | 0.554 (0.50-0.60) | 0.4607 | 4 | 9 | 25 | 61 | 0.4875 | 0.71 / 0.66 / 0.64 |
| nn15_mcs50 | 46 | 3262 (30%) | 0.5211 | 0.500 (0.45-0.59) | 0.3952 | 1 | 3 | 12 | 30 | 0.6417 | 0.72 / 0.70 / 0.65 |
| nn30_mcs10 | 301 | 3514 (32%) | 0.5393 | 0.565 (0.52-0.59) | 0.4823 | 15 | 34 | 79 | 173 | 0.5672 | 0.59 / 0.53 / 0.51 |
| nn30_mcs15 | 198 | 3751 (34%) | 0.5432 | 0.557 (0.50-0.59) | 0.4822 | 12 | 23 | 47 | 116 | 0.5367 | 0.65 / 0.57 / 0.57 |
| nn30_mcs20 | 148 | 3860 (35%) | 0.55 | 0.561 (0.52-0.61) | 0.4827 | 10 | 14 | 41 | 83 | 0.5588 | 0.67 / 0.59 / 0.63 |
| nn30_mcs30 | 79 | 3009 (27%) | 0.5641 | 0.569 (0.51-0.60) | 0.5073 | 4 | 9 | 19 | 47 | 0.3947 | 0.68 / 0.60 / 0.53 |
| nn30_mcs50 | 43 | 3293 (30%) | 0.5481 | 0.540 (0.52-0.61) | 0.4923 | 1 | 4 | 12 | 26 | 0.6405 | 0.75 / 0.74 / 0.68 |
| consensus_0.7 | 215 | 7387 (67%) | 0.5936 | 0.596 (0.56-0.63) | - | 12 | 29 | 64 | 110 | 0.9305 | 0.71 / 0.56 / 0.64 |
| consensus_0.8 | 150 | 8737 (80%) | 0.5504 | 0.550 (0.53-0.58) | - | 6 | 12 | 37 | 95 | 0.9721 | 0.82 / 0.61 / 0.62 |

- Subset test: 30 random 80% subsets per setting (rng [2028, b], independent of the 117 runs used for the consensus). Main Jaccard uses min_cluster_size scaled by 0.8 in the subsets (otherwise topics just above the minimum vanish, as found on 2026-11-27); `median_J_unscaled` is the unscaled check and is lower for every setting.
- pair_share_mean = share of subset runs in which two skills of the same topic stay in one cluster. L2/L3/L4 = share of skills keeping their parent group (Ward cut 80/25/8 on each run's topic centroids, groups matched by best Jaccard). At min_cluster_size 50 there are fewer than 80 topics, so L2 has 46 / 43 groups.
- 95% CI = 2,000 bootstrap resamples of the topics' Jaccard values (`median_J_ci.csv`).
- Consensus: co-association over the 117 runs of `../2026-11-27/runs/` (1,325,525 skill pairs ever co-clustered), average linkage cut at distance 1 - threshold within connected components of the >= threshold graph (exact: a merged group always has mean co-association >= threshold), groups < 10 skills = noise. Evaluated against the n_neighbors 15 / min_cluster_size 10 subset runs. Largest component: 97 skills (0.7), 73 (0.8). Caveat: consensus topics are built from runs of the same pipeline, so their high pair share is partly by construction.

## Chart

![n_topics vs median subset Jaccard](chart_topics_vs_stability.png)

## Review sample: 10 random topics of nn15_mcs10 (rng seed 0; top 10 skills by mention count)

For a human check of correctness. Topic ids are the cluster numbers of the saved 343-topic run (T + 4 digits in other files).

- **T0284** (size 14, subset J 0.367): federal regulations; 32 CFR 117; Code of Federal Regulations (Title 37); e911 regulations; FAA regulations; 35 U.S.C. §101; Federal Acquisition Regulations; federal and state rules and regulations; Federal Motor Carrier Safety Act; Federal Motor Carrier Safety Regulations
- **T0278** (size 30, subset J 0.549): regulatory compliance; financial reporting; regulatory strategy; regulatory reporting; regulatory advice; regulatory affairs; regulatory frameworks; regulatory environment; global CMC regulatory requirements; regulatory research
- **T0213** (size 10, subset J 0.291): schema design; schema definition; data schemas; backend database development; database schema definition; database schema creation; Glue schema registry; schema management; schema refinement; Schema Workbench
- **T0171** (size 29, subset J 0.517): documentation; system documentation; process documentation; design documentation; procedure documentation; operations documentation; documentation creation; design document creation; support documentation; data documentation
- **T0090** (size 19, subset J 0.48): computer vision; pattern recognition; image processing; OCR systems; object detection; object tracking; 3D computer vision; Advanced Pattern Recognition; image preprocessing; image analysis
- **T0013** (size 12, subset J 0.635): LLMs; LLMOps; LLM agents; LLM-based applications; LLM evaluation; LLM training; LLM applications; finetuning; LLM tuning; LLM serving
- **T0005** (size 46, subset J 0.79): backup; backup and recovery; database backups; system backups; backup strategies; Data Backup; WSUS; backup methodologies; system recovery; backup/restore procedures
- **T0104** (size 10, subset J 0.463): packet captures; network traffic analysis; packet analysis; Ethernet traffic analysis; network sniffer data analysis; network traffic monitoring; packet analytics; packet capture tools; packet manipulation; packet trace analysis
- **T0059** (size 17, subset J 0.399): root cause analysis; problem resolution; problem analysis; root cause identification; problem identification; diagnostic skills; incident troubleshooting; diagnostics; escalated problem resolution; problem investigation
- **T0025** (size 31, subset J 0.826): requirements gathering; requirements analysis; requirements translation; requirements documentation; requirements definition; requirements prioritization; data requirements documentation; non-functional requirements; regulatory requirements; functional requirements writing

## Sources and settings

- Runs: `sweep_runs.py` -> `runs/*.npz`, `runs/manifest.csv` (topics, noise, HDBSCAN and UMAP seconds per run).
- Measures: `sweep_analyse.py` -> `sweep_measures.csv`, `per_topic_jaccard_by_setting.csv`, `consensus_labels.npz`, `analysis_extra.json`, chart. CI: `median_J_ci.csv`. This file: `make_summary.py`.
- Threads pinned: {'OPENBLAS_NUM_THREADS': '28', 'OMP_NUM_THREADS': '28', 'NUMBA_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}; check: n_neighbors 15 / min_cluster_size 10 full run identical to the saved 343-topic run = True.
- Versions: python 3.11.9, umap 0.5.12, scikit-learn 1.9.1, numpy 2.2.6, scipy 1.17.1. Seeds: UMAP 42, subsets [2028, b]. Runtime: runs 318.4 s on 6 workers, analysis 45.1 s.
- Read-only: nothing outside this folder changed; no API calls.
