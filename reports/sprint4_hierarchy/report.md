# Sprint 4 hierarchy over the HDBSCAN 374 leaf topics (proposal, unreviewed)

Leaves: 335 eligible topics; 39 excluded by Lochan's screens (`excluded_topics.csv`).
Tree: ward linkage over leaf centroids (ESCO not in the distance). Levels nest: L1 leaves -> L2 -> L3 -> L4.

## Cuts: groups per level, sizes, cohesion, stability (AMI vs full tree, mean of 5)

| cut   | level   |   groups |   size_min |   size_median |   size_max |   singleton_groups |   leaves_in_singletons_share |   mean_leaf_cos_to_group_centre |   ami_skill_resample |   ami_topic_subset |
|:------|:--------|---------:|-----------:|--------------:|-----------:|-------------------:|-----------------------------:|--------------------------------:|---------------------:|-------------------:|
| A     | L2      |      100 |          1 |           3   |          9 |                 12 |                        0.036 |                          0.9527 |               0.7318 |             0.7246 |
| A     | L3      |       30 |          4 |           9.5 |         27 |                  0 |                        0     |                          0.9111 |               0.6884 |             0.657  |
| A     | L4      |       10 |         17 |          34   |         54 |                  0 |                        0     |                          0.8891 |               0.6682 |             0.616  |
| B     | L2      |       80 |          1 |           4   |          9 |                  5 |                        0.015 |                          0.9433 |               0.7194 |             0.7095 |
| B     | L3      |       25 |          7 |          12   |         33 |                  0 |                        0     |                          0.9072 |               0.7035 |             0.6561 |
| B     | L4      |        8 |         17 |          45   |         58 |                  0 |                        0     |                          0.8845 |               0.6244 |             0.5433 |
| C     | L2      |       60 |          1 |           5   |         13 |                  1 |                        0.003 |                          0.9323 |               0.7052 |             0.6901 |
| C     | L3      |       20 |          8 |          16   |         41 |                  0 |                        0     |                          0.9026 |               0.6953 |             0.6589 |
| C     | L4      |        6 |         42 |          50   |         92 |                  0 |                        0     |                          0.878  |               0.5962 |             0.5297 |
| D     | L2      |       40 |          2 |           8   |         14 |                  0 |                        0     |                          0.9186 |               0.6919 |             0.6659 |
| D     | L3      |       12 |         16 |          26   |         53 |                  0 |                        0     |                          0.8915 |               0.669  |             0.6202 |
| D     | L4      |        5 |         42 |          53   |        105 |                  0 |                        0     |                          0.8765 |               0.5684 |             0.4971 |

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
