# sonnet vs haiku (eval180 dev)

Runs: `v9_claude-sonnet-5-5_2026-11-15` vs `v9_claude-haiku-5-5_2026-11-16`. Postings compared (succeeded in both): 150; left out (one run failed): 0. Items matched case-insensitively after trimming; `possible_same_pairs` = near-matches (containment or spelling ratio >= 0.8), for Dhanush to mark.

## Agreement

| sector   |   items_sonnet |   items_haiku |   both |   sonnet_only |   haiku_only |   possible_same_pairs |   postings |   sonnet_only/posting |   haiku_only/posting |   agreement_jaccard |
|:---------|---------------:|--------------:|-------:|--------------:|-------------:|----------------------:|-----------:|----------------------:|---------------------:|--------------------:|
| AI/Data  |           1294 |          1276 |   1068 |           226 |          208 |                    76 |         50 |                  4.52 |                 4.16 |               0.711 |
| IT       |           1422 |          1443 |   1149 |           273 |          294 |                   114 |         50 |                  5.46 |                 5.88 |               0.67  |
| Legal    |            861 |           817 |    583 |           278 |          234 |                    89 |         50 |                  5.56 |                 4.68 |               0.532 |
| All      |           3577 |          3536 |   2800 |           777 |          736 |                   279 |        150 |                  5.18 |                 4.91 |               0.649 |

## Rule violations per 100 postings

| check                 |   ('AI/Data', 'haiku') |   ('AI/Data', 'sonnet') |   ('All', 'haiku') |   ('All', 'sonnet') |   ('IT', 'haiku') |   ('IT', 'sonnet') |   ('Legal', 'haiku') |   ('Legal', 'sonnet') |
|:----------------------|-----------------------:|------------------------:|-------------------:|--------------------:|------------------:|-------------------:|---------------------:|----------------------:|
| certification_leaked  |                      0 |                       0 |                0   |                 0   |                 0 |                  0 |                    0 |                     0 |
| trait_leaked          |                      0 |                       0 |                0   |                 0   |                 0 |                  0 |                    0 |                     0 |
| evidence_not_verbatim |                     16 |                       2 |                8.7 |                 1.3 |                 2 |                  2 |                    8 |                     0 |
| label_too_long        |                      0 |                       0 |                4   |                 4   |                 6 |                 10 |                    6 |                     2 |
| duplicate             |                      2 |                       0 |                0.7 |                 0   |                 0 |                  0 |                    0 |                     0 |
| generic_duty_word     |                      4 |                       2 |                1.3 |                 0.7 |                 0 |                  0 |                    0 |                     0 |
| empty_posting         |                      0 |                       0 |                0   |                 0   |                 0 |                  0 |                    0 |                     0 |

certification_leaked is counted after the allow-list (certificate management, license management, license agreements are skills/contracts, not credentials).

Review sheet rows: 1513 (AI/Data 434, IT 567, Legal 512)
