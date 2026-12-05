# Membership strength of the 343 topics (2026-11-27)

Read-only. No new clustering runs and no API calls: this step only reads saved runs, so the thread pin does not apply. The script checks that `../2026-11-27/runs/baseline.npz` is identical to the saved run. Code: `membership.py` (runtime in `membership_extra.json`).

**Method.** Co-association = for two skills, the share of the 117 runs in `../2026-11-27/runs/` (seed, bootstrap, subset and knob runs) in which both are present and in the same cluster (1,325,525 pairs were co-clustered at least once). Strength of a skill = its mean co-association with the other members of its baseline topic. Labels: core >= 0.7, edge 0.4-0.7, loose < 0.4. `best_alt_topic` = the other topic with the highest mean co-association. The 2,612 noise skills have no topic and are left out.

## Counts (`membership.csv`, `membership_by_sector.csv`, `membership_by_topic.csv`)

| | core | edge | loose |
|---|---|---|---|
| all 8,342 topic members | 2,906 (35%) | 3,621 (43%) | 1,815 (22%) |
| AI/Data skills | 842 (33%) | 1,162 | 517 |
| IT skills | 1,448 (41%) | 1,418 | 659 |
| Legal skills | 602 (27%) | 1,028 | 634 |
| Mixed skills | 14 | 13 | 5 |

Sector = the sector with >= 50% of the skill's mentions. Legal skills are the least often core. The median topic has 36% core members, and **140 of 343 topics have no core member at all** (per-topic counts are in `membership_by_topic.csv`).

## Subset Jaccard: all members vs core only (`subset_jaccard_core.csv`)

These use the sweep's 30 runs with n_neighbors 15, min_cluster_size 10 and 80% subsets (`../2026-11-27-sweep/runs/nn15_sub*.npz`, min_cluster_size scaled to 8).

| variant | topics | median J | highly stable | stable | pattern only | don't trust |
|---|---|---|---|---|---|---|
| all members | 343 | 0.570 | 16 | 43 | 93 | 191 |
| core only (only core skills count as points) | 203 | 0.905 | 136 | 29 | 29 | 9 |
| core topic vs full run cluster | 203 | 0.605 | 15 | 30 | 57 | 101 |

The core of a topic is very stable (0.905): core skills stay together. But the run clusters also pull in many non-core skills, so a core topic still does not match one run cluster well (0.605). **Caveat:** core is defined from runs of the same pipeline, so the 0.905 is partly true by construction. The subsets are new draws (seed 2028), but they are not independent evidence.

## Loose skills (`loose_skills.csv`, 1,815 rows)

Most loose skills do not belong to another topic either. Their median best-alternative strength is 0.11, so they mostly drift into noise or split up. In 219 cases the alternative topic beats the own topic. These are the most mentioned:

| skill | own topic (strength) | best alternative (strength) |
|---|---|---|
| writing | T0138 Report Preparation (0.13) | T0147 Report Writing and Development (0.16) |
| data integration | T0255 Data Extraction and Transformation (0.09) | T0263 Data Lake and Platform Building (0.27) |
| feature engineering | T0087 Recommender Systems (0.26) | T0089 Classification Algorithms (0.39) |
| real estate | T0292 Securities and Capital Markets Finance (0.15) | T0269 Real Estate and Property Law (0.24) |
| strategic planning | T0230 Technology Implementation Strategy (0.23) | T0231 Roadmap and Capacity Planning (0.28) |
| Chef | T0342 Ambiguous Short Product Names (0.16) | T0339 Ambiguous Short Tool Names (0.32) |

## Review sample checks (`membership_extra.json`)

| skill | topic | strength | label | best alternative |
|---|---|---|---|---|
| WSUS | T0005 (backup) | 0.682 | edge | T0006 (0.459) |
| financial reporting | T0278 (regulatory) | 0.312 | loose | T0281 (0.044) |
| regulatory requirements | T0025 (requirements) | 0.505 | edge | T0278 (0.131) |

- **WSUS** sits just below core. Its strong second home (T0006, 0.46) shows it is borderline, which matches the review doubt.
- **financial reporting** is loose in T0278 and has no better topic, so it mostly falls to noise.
- **regulatory requirements** is in T0025 (requirements gathering) as edge, not in T0278. Its link to T0278 is weak (0.13), so the embedding groups it by the word "requirements".

**Stability is not correctness.** Core means "always grouped together", not "correctly grouped".
