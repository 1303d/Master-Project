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

ESCO files from `data/reference/esco_lochan` (Lochan's set; Lochan says v1.2.1, Rule E names v1.2).

- `skills_en.csv` SHA-256 `d03b10efca94b4bcfa260a992cfde89c375f0fa12095d6662a663cfd2f9f2950`
- `skillsHierarchy_en.csv` SHA-256 `295133872c6be7b7560de943efa4a6aab833a1b15af4d60c03b050ab0a75edcb`
- `broaderRelationsSkillPillar_en.csv` SHA-256 `56b70f4852b1f53c6192c979310c34c93f95436621d907083cf0d55b51d8e42d`

Version check vs `data/reference/esco_skills.csv` (our v1.2 API pull, 13479 skills): the files differ. Lochan's has 13939 released skills; 13180 URIs shared, 299 only in ours, 759 only in Lochan's; latest modifiedDate 2025-12-15. So it is a newer release than ours, consistent with v1.2.1 (the CSVs do not state a version). 106 of 4305 ESCO-linked skills have a URI not in Lochan's file and cannot be scored.

**Cut rule:** choose cut B unless its purity minus baseline is more than .03 below cut A's at any level (L2-L4 x ESCO level 1-3); in that case choose A. Note: the rule was written after a first purity run on the same files had been seen, so it is not pre-registered.

**Rule result:** largest A-minus-B gap = 0.0215 -> **cut B**.

| cut   | level       |   esco_level |   groups_scored |   purity |   baseline |   purity_minus_baseline |
|:------|:------------|-------------:|----------------:|---------:|-----------:|------------------------:|
| -     | L1 (leaves) |            1 |             295 |   0.5015 |     0.2629 |                  0.2386 |
| -     | L1 (leaves) |            2 |             295 |   0.4521 |     0.2011 |                  0.251  |
| -     | L1 (leaves) |            3 |             295 |   0.4318 |     0.1682 |                  0.2636 |
| A     | L2          |            1 |              94 |   0.4061 |     0.1962 |                  0.2099 |
| A     | L2          |            2 |              94 |   0.3344 |     0.139  |                  0.1955 |
| A     | L2          |            3 |              94 |   0.2983 |     0.0992 |                  0.1991 |
| A     | L3          |            1 |              30 |   0.3021 |     0.1456 |                  0.1565 |
| A     | L3          |            2 |              30 |   0.2363 |     0.0965 |                  0.1398 |
| A     | L3          |            3 |              30 |   0.1736 |     0.0538 |                  0.1198 |
| A     | L4          |            1 |              10 |   0.2728 |     0.1301 |                  0.1427 |
| A     | L4          |            2 |              10 |   0.2036 |     0.0868 |                  0.1168 |
| A     | L4          |            3 |              10 |   0.1122 |     0.0422 |                  0.0699 |
| B     | L2          |            1 |              76 |   0.3704 |     0.182  |                  0.1884 |
| B     | L2          |            2 |              76 |   0.3107 |     0.1238 |                  0.1869 |
| B     | L2          |            3 |              76 |   0.2669 |     0.0847 |                  0.1823 |
| B     | L3          |            1 |              25 |   0.2966 |     0.1433 |                  0.1533 |
| B     | L3          |            2 |              25 |   0.2238 |     0.0939 |                  0.1298 |
| B     | L3          |            3 |              25 |   0.1533 |     0.0508 |                  0.1025 |
| B     | L4          |            1 |               8 |   0.2791 |     0.1297 |                  0.1493 |
| B     | L4          |            2 |               8 |   0.2148 |     0.0874 |                  0.1274 |
| B     | L4          |            3 |               8 |   0.1127 |     0.042  |                  0.0707 |
| C     | L2          |            1 |              58 |   0.3329 |     0.1633 |                  0.1696 |
| C     | L2          |            2 |              58 |   0.2736 |     0.11   |                  0.1636 |
| C     | L2          |            3 |              58 |   0.2237 |     0.0686 |                  0.1551 |
| C     | L3          |            1 |              20 |   0.2946 |     0.1379 |                  0.1566 |
| C     | L3          |            2 |              20 |   0.2294 |     0.0913 |                  0.1381 |
| C     | L3          |            3 |              20 |   0.1553 |     0.0478 |                  0.1074 |
| C     | L4          |            1 |               6 |   0.2555 |     0.1262 |                  0.1294 |
| C     | L4          |            2 |               6 |   0.1881 |     0.0857 |                  0.1023 |
| C     | L4          |            3 |               6 |   0.0988 |     0.0398 |                  0.0589 |
| D     | L2          |            1 |              40 |   0.3202 |     0.1512 |                  0.169  |
| D     | L2          |            2 |              40 |   0.2531 |     0.1009 |                  0.1522 |
| D     | L2          |            3 |              40 |   0.1905 |     0.0584 |                  0.1321 |
| D     | L3          |            1 |              12 |   0.2797 |     0.1316 |                  0.1482 |
| D     | L3          |            2 |              12 |   0.2105 |     0.0885 |                  0.122  |
| D     | L3          |            3 |              12 |   0.1234 |     0.043  |                  0.0804 |
| D     | L4          |            1 |               5 |   0.2393 |     0.1277 |                  0.1116 |
| D     | L4          |            2 |               5 |   0.2018 |     0.0854 |                  0.1164 |
| D     | L4          |            3 |               5 |   0.1011 |     0.0398 |                  0.0613 |

Topic names: pending (naming still running); Lochan's names are attached for reference.
