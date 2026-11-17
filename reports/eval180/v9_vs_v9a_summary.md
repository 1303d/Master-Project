# v9 vs v9a (eval180 dev)

Runs: `v9_claude-sonnet-5-5_2026-11-15` vs `v9a_claude-sonnet-5-5_2026-11-17`. Postings compared (succeeded in both): 150; left out (one run failed): 0. Items matched case-insensitively after trimming; `possible_same_pairs` = near-matches (containment or spelling ratio >= 0.8), for Dhanush to mark.

## Agreement

| sector   |   items_v9 |   items_v9a |   both |   v9_only |   v9a_only |   possible_same_pairs |   postings |   v9_only/posting |   v9a_only/posting |   agreement_jaccard |
|:---------|-----------:|------------:|-------:|----------:|-----------:|----------------------:|-----------:|------------------:|-------------------:|--------------------:|
| AI/Data  |       1294 |        1183 |   1019 |       275 |        164 |                    71 |         50 |              5.5  |               3.28 |               0.699 |
| IT       |       1422 |        1331 |   1099 |       323 |        232 |                   128 |         50 |              6.46 |               4.64 |               0.664 |
| Legal    |        861 |         767 |    598 |       263 |        169 |                    79 |         50 |              5.26 |               3.38 |               0.581 |
| All      |       3577 |        3281 |   2716 |       861 |        565 |                   278 |        150 |              5.74 |               3.77 |               0.656 |

## Rule violations per 100 postings

| check                 |   ('AI/Data', 'v9') |   ('AI/Data', 'v9a') |   ('All', 'v9') |   ('All', 'v9a') |   ('IT', 'v9') |   ('IT', 'v9a') |   ('Legal', 'v9') |   ('Legal', 'v9a') |
|:----------------------|--------------------:|---------------------:|----------------:|-----------------:|---------------:|----------------:|------------------:|-------------------:|
| certification_leaked  |                   0 |                    0 |             0   |                0 |              0 |               0 |                 0 |                  0 |
| trait_leaked          |                   0 |                    0 |             0   |                0 |              0 |               0 |                 0 |                  0 |
| evidence_not_verbatim |                   2 |                    0 |             1.3 |                0 |              2 |               0 |                 0 |                  0 |
| label_too_long        |                   0 |                    8 |             4   |                8 |             10 |              10 |                 2 |                  6 |
| duplicate             |                   0 |                    0 |             0   |                0 |              0 |               0 |                 0 |                  0 |
| generic_duty_word     |                   2 |                    0 |             0.7 |                0 |              0 |               0 |                 0 |                  0 |
| empty_posting         |                   0 |                    0 |             0   |                0 |              0 |               0 |                 0 |                  0 |

certification_leaked is counted after the allow-list (certificate management, license management, license agreements are skills/contracts, not credentials).

Review sheet rows: 1426 (AI/Data 439, IT 555, Legal 432)
