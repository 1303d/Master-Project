# Consistent differences and noise: v9 vs v9a (eval180 dev)

Runs: v9_claude-sonnet-5-5_2026-11-15, v9_repeat1_claude-sonnet-5-5_2026-11-15, v9a_claude-sonnet-5-5_2026-11-17, v9a_repeat1_claude-sonnet-5-5_2026-11-17. Postings in all 4 runs: 150. Items matched case-insensitively after trimming.

## Noise: Jaccard agreement per sector (micro: shared items / all items)

| sector   |   v9 vs v9_repeat |   v9a vs v9a_repeat |   v9 vs v9a (mean of 4 cross pairs) |   postings |
|:---------|------------------:|--------------------:|------------------------------------:|-----------:|
| AI/Data  |             0.87  |               0.876 |                               0.701 |         50 |
| IT       |             0.838 |               0.831 |                               0.669 |         50 |
| Legal    |             0.827 |               0.83  |                               0.579 |         50 |
| All      |             0.846 |               0.846 |                               0.658 |        150 |

## Consistent differences (one prompt in both runs, the other prompt in neither) — review sheet rows

| sector   |   v9 only (both runs) |   v9a only (both runs) |   rows |
|:---------|----------------------:|-----------------------:|-------:|
| AI/Data  |                   177 |                    100 |    277 |
| IT       |                   181 |                    134 |    315 |
| Legal    |                   177 |                    112 |    289 |
| All      |                   535 |                    346 |    881 |

## Unstable items (found in only one of two identical runs of the same prompt)

| sector   |   v9 |   v9a |   postings |   v9/posting |   v9a/posting |
|:---------|-----:|------:|-----------:|-------------:|--------------:|
| AI/Data  |  180 |   156 |         50 |         3.6  |          3.12 |
| IT       |  252 |   245 |         50 |         5.04 |          4.9  |
| Legal    |  164 |   143 |         50 |         3.28 |          2.86 |
| All      |  596 |   544 |        150 |         3.97 |          3.63 |

Legal sample sheet: 40 of 307 unstable Legal items (seed 42).
