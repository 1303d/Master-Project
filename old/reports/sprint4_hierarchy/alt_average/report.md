# Sprint 4 hierarchy over the HDBSCAN 374 leaf topics (proposal, unreviewed)

Leaves: 335 eligible topics; 39 excluded by Lochan's screens (`excluded_topics.csv`).
Tree: average linkage over leaf centroids (ESCO not in the distance). Levels nest: L1 leaves -> L2 -> L3 -> L4.

## Cuts: groups per level, sizes, cohesion, stability (AMI vs full tree, mean of 5)

| cut   | level   |   groups |   size_min |   size_median |   size_max |   singleton_groups |   leaves_in_singletons_share |   mean_leaf_cos_to_group_centre |   ami_skill_resample |   ami_topic_subset |
|:------|:--------|---------:|-----------:|--------------:|-----------:|-------------------:|-----------------------------:|--------------------------------:|---------------------:|-------------------:|
| A     | L2      |      100 |          1 |           2   |         21 |                 37 |                        0.11  |                          0.9645 |               0.7961 |             0.7677 |
| A     | L3      |       30 |          1 |           2   |         59 |                 11 |                        0.033 |                          0.9473 |               0.7019 |             0.7176 |
| A     | L4      |       10 |          1 |           1   |        322 |                  6 |                        0.018 |                          0.9687 |               0.52   |             0.3103 |
| B     | L2      |       80 |          1 |           2.5 |         32 |                 30 |                        0.09  |                          0.9612 |               0.761  |             0.7228 |
| B     | L3      |       25 |          1 |           2   |        117 |                  9 |                        0.027 |                          0.9444 |               0.7274 |             0.7113 |
| B     | L4      |        8 |          1 |           1.5 |        324 |                  4 |                        0.012 |                          0.9562 |               0.5521 |             0.3302 |
| C     | L2      |       60 |          1 |           2   |         39 |                 23 |                        0.069 |                          0.9562 |               0.7536 |             0.7253 |
| C     | L3      |       20 |          1 |           2   |        117 |                  8 |                        0.024 |                          0.945  |               0.6994 |             0.6821 |
| C     | L4      |        6 |          1 |           1.5 |        327 |                  3 |                        0.009 |                          0.9505 |               0.6385 |             0.4969 |
| D     | L2      |       40 |          1 |           2   |         50 |                 14 |                        0.042 |                          0.9484 |               0.7234 |             0.7259 |
| D     | L3      |       12 |          1 |           1.5 |        273 |                  6 |                        0.018 |                          0.9588 |               0.4169 |             0.3423 |
| D     | L4      |        5 |          1 |           1   |        330 |                  3 |                        0.009 |                          0.9558 |               0.6953 |             0.4845 |

## Excluded topics (Lochan's reasons)

| validity_treatment        | audit_action                                                                        |   topics |
|:--------------------------|:------------------------------------------------------------------------------------|---------:|
| eligible                  | INVESTIGATE_CLUSTER                                                                 |        4 |
| exclude_until_reclustered | INVESTIGATE_CLUSTER                                                                 |       17 |
| exclude_until_reclustered | INVESTIGATE_CLUSTER (USER-APPROVED in conversation 2026-11-04; not yet in workbook) |        1 |
| exclude_until_reclustered | POTENTIAL_SPLIT                                                                     |        6 |
| hold_split_candidate      | INVESTIGATE_CLUSTER                                                                 |       11 |

## ESCO purity per level

ESCO purity: **pending** (set ESCO_DIR to the ESCO v1.2.1 CSV folder and re-run).

Topic names: pending (naming still running); Lochan's names are attached for reference.
