# v9 vs v9_repeat (eval180 dev)

Runs: `v9_claude-sonnet-5-5_2026-11-15` vs `v9_repeat1_claude-sonnet-5-5_2026-11-15`. Postings compared (succeeded in both): 10; left out (one run failed): 140. Items matched case-insensitively after trimming; `possible_same_pairs` = near-matches (containment or spelling ratio >= 0.8), for Dhanush to mark.

## Agreement

| sector   |   items_v9 |   items_v9_repeat |   both |   v9_only |   v9_repeat_only |   possible_same_pairs |   postings |   v9_only/posting |   v9_repeat_only/posting |   agreement_jaccard |
|:---------|-----------:|------------------:|-------:|----------:|-----------------:|----------------------:|-----------:|------------------:|-------------------------:|--------------------:|
| AI/Data  |        124 |               123 |    119 |         5 |                4 |                     0 |          4 |              1.25 |                     1    |               0.93  |
| IT       |         75 |                75 |     71 |         4 |                4 |                     3 |          3 |              1.33 |                     1.33 |               0.899 |
| Legal    |         49 |                46 |     36 |        13 |               10 |                     6 |          3 |              4.33 |                     3.33 |               0.61  |
| All      |        248 |               244 |    226 |        22 |               18 |                     9 |         10 |              2.2  |                     1.8  |               0.85  |

## Rule violations per 100 postings

| check                 |   ('AI/Data', 'v9') |   ('AI/Data', 'v9_repeat') |   ('All', 'v9') |   ('All', 'v9_repeat') |   ('IT', 'v9') |   ('IT', 'v9_repeat') |   ('Legal', 'v9') |   ('Legal', 'v9_repeat') |
|:----------------------|--------------------:|---------------------------:|----------------:|-----------------------:|---------------:|----------------------:|------------------:|-------------------------:|
| certification_leaked  |                   0 |                          0 |               0 |                      0 |              0 |                     0 |                 0 |                        0 |
| trait_leaked          |                   0 |                          0 |               0 |                      0 |              0 |                     0 |                 0 |                        0 |
| evidence_not_verbatim |                  25 |                          0 |              10 |                      0 |              0 |                     0 |                 0 |                        0 |
| label_too_long        |                   0 |                          0 |               0 |                      0 |              0 |                     0 |                 0 |                        0 |
| duplicate             |                   0 |                          0 |               0 |                      0 |              0 |                     0 |                 0 |                        0 |
| generic_duty_word     |                  25 |                         25 |              10 |                     10 |              0 |                     0 |                 0 |                        0 |
| empty_posting         |                   0 |                          0 |               0 |                      0 |              0 |                     0 |                 0 |                        0 |

Review sheet rows: 40 (AI/Data 9, IT 8, Legal 23)
