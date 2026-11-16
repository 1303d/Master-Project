# sonnet vs opus (eval180 dev)

Runs: `v9_claude-sonnet-5-5_2026-11-15` vs `v9_claude-opus-5-5_2026-11-16`. Postings compared (succeeded in both): 150; left out (one run failed): 0. Items matched case-insensitively after trimming; `possible_same_pairs` = near-matches (containment or spelling ratio >= 0.8), for Dhanush to mark.

## Agreement

| sector   |   items_sonnet |   items_opus |   both |   sonnet_only |   opus_only |   possible_same_pairs |   postings |   sonnet_only/posting |   opus_only/posting |   agreement_jaccard |
|:---------|---------------:|-------------:|-------:|--------------:|------------:|----------------------:|-----------:|----------------------:|--------------------:|--------------------:|
| AI/Data  |           1294 |         1472 |   1149 |           145 |         323 |                    75 |         50 |                  2.9  |                6.46 |               0.711 |
| IT       |           1422 |         1535 |   1168 |           254 |         367 |                   141 |         50 |                  5.08 |                7.34 |               0.653 |
| Legal    |            861 |          961 |    699 |           162 |         262 |                    76 |         50 |                  3.24 |                5.24 |               0.622 |
| All      |           3577 |         3968 |   3016 |           561 |         952 |                   292 |        150 |                  3.74 |                6.35 |               0.666 |

## Rule violations per 100 postings

| check                 |   ('AI/Data', 'opus') |   ('AI/Data', 'sonnet') |   ('All', 'opus') |   ('All', 'sonnet') |   ('IT', 'opus') |   ('IT', 'sonnet') |   ('Legal', 'opus') |   ('Legal', 'sonnet') |
|:----------------------|----------------------:|------------------------:|------------------:|--------------------:|-----------------:|-------------------:|--------------------:|----------------------:|
| certification_leaked  |                     0 |                       0 |               0   |                 0   |                0 |                  0 |                   0 |                     0 |
| trait_leaked          |                     0 |                       0 |               0   |                 0   |                0 |                  0 |                   0 |                     0 |
| evidence_not_verbatim |                     2 |                       2 |               0.7 |                 1.3 |                0 |                  2 |                   0 |                     0 |
| label_too_long        |                     4 |                       0 |              15.3 |                 4   |               22 |                 10 |                  20 |                     2 |
| duplicate             |                     0 |                       0 |               0   |                 0   |                0 |                  0 |                   0 |                     0 |
| generic_duty_word     |                     4 |                       2 |               1.3 |                 0.7 |                0 |                  0 |                   0 |                     0 |
| empty_posting         |                     0 |                       0 |               0   |                 0   |                0 |                  0 |                   0 |                     0 |

certification_leaked is counted after the allow-list (certificate management, license management, license agreements are skills/contracts, not credentials).

Review sheet rows: 1513 (AI/Data 468, IT 621, Legal 424)
