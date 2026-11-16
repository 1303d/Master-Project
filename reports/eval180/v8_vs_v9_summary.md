# v8 vs v9 (eval180 dev)

Runs: `v8_claude-sonnet-5-5_2026-11-15` vs `v9_claude-sonnet-5-5_2026-11-15`. Postings compared (succeeded in both): 150; left out (one run failed): 0. Items matched case-insensitively after trimming; `possible_same_pairs` = near-matches (containment or spelling ratio >= 0.8), for Dhanush to mark.

## Agreement

| sector   |   items_v8 |   items_v9 |   both |   v8_only |   v9_only |   possible_same_pairs |   postings |   v8_only/posting |   v9_only/posting |   agreement_jaccard |
|:---------|-----------:|-----------:|-------:|----------:|----------:|----------------------:|-----------:|------------------:|------------------:|--------------------:|
| AI/Data  |       1274 |       1294 |   1123 |       151 |       171 |                    50 |         50 |              3.02 |              3.42 |               0.777 |
| IT       |       1447 |       1422 |   1212 |       235 |       210 |                    88 |         50 |              4.7  |              4.2  |               0.731 |
| Legal    |        834 |        861 |    665 |       169 |       196 |                    52 |         50 |              3.38 |              3.92 |               0.646 |
| All      |       3555 |       3577 |   3000 |       555 |       577 |                   190 |        150 |              3.7  |              3.85 |               0.726 |

## Rule violations per 100 postings

| check                 |   ('AI/Data', 'v8') |   ('AI/Data', 'v9') |   ('All', 'v8') |   ('All', 'v9') |   ('IT', 'v8') |   ('IT', 'v9') |   ('Legal', 'v8') |   ('Legal', 'v9') |
|:----------------------|--------------------:|--------------------:|----------------:|----------------:|---------------:|---------------:|------------------:|------------------:|
| certification_leaked  |                   0 |                   0 |             0   |             0   |              0 |              0 |                 0 |                 0 |
| trait_leaked          |                   0 |                   0 |             0   |             0   |              0 |              0 |                 0 |                 0 |
| evidence_not_verbatim |                   2 |                   2 |             1.3 |             1.3 |              0 |              2 |                 2 |                 0 |
| label_too_long        |                   0 |                   0 |             5.3 |             4   |             10 |             10 |                 6 |                 2 |
| duplicate             |                   0 |                   0 |             0   |             0   |              0 |              0 |                 0 |                 0 |
| generic_duty_word     |                   4 |                   2 |             1.3 |             0.7 |              0 |              0 |                 0 |                 0 |
| empty_posting         |                   0 |                   0 |             0   |             0   |              0 |              0 |                 0 |                 0 |

certification_leaked is counted after the allow-list (certificate management, license management, license agreements are skills/contracts, not credentials).

**Note:** Certification leaks reviewed by hand (2026-11-15): 0 real for both v8 and v9. The only 2 flagged items per prompt (IT: digital certificate management, license management) were skills and are now on the allow-list.

Review sheet rows: 1132 (AI/Data 322, IT 445, Legal 365)
