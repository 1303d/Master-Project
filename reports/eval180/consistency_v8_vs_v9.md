# Consistent differences and noise: v8 vs v9 (eval180 dev)

Runs: v8_claude-sonnet-5-5_2026-11-15, v8_repeat1_claude-sonnet-5-5_2026-11-15, v9_claude-sonnet-5-5_2026-11-15, v9_repeat1_claude-sonnet-5-5_2026-11-15. Postings in all 4 runs: 150. Items matched case-insensitively after trimming.

## Noise: Jaccard agreement per sector (micro: shared items / all items)

| sector   |   v8 vs v8_repeat |   v9 vs v9_repeat |   v8 vs v9 (mean of 4 cross pairs) |   postings |
|:---------|------------------:|------------------:|-----------------------------------:|-----------:|
| AI/Data  |             0.873 |             0.87  |                              0.774 |         50 |
| IT       |             0.852 |             0.838 |                              0.741 |         50 |
| Legal    |             0.791 |             0.827 |                              0.638 |         50 |
| All      |             0.845 |             0.846 |                              0.727 |        150 |

## Consistent differences (one prompt in both runs, the other prompt in neither) — review sheet rows

| sector   |   v8 only (both runs) |   v9 only (both runs) |   rows |
|:---------|----------------------:|----------------------:|-------:|
| AI/Data  |                    81 |                    85 |    166 |
| IT       |                   121 |                    90 |    211 |
| Legal    |                    98 |                   114 |    212 |
| All      |                   300 |                   289 |    589 |

## Unstable items (found in only one of two identical runs of the same prompt)

| sector   |   v8 |   v9 |   postings |   v8/posting |   v9/posting |
|:---------|-----:|-----:|-----------:|-------------:|-------------:|
| AI/Data  |  174 |  180 |         50 |         3.48 |         3.6  |
| IT       |  231 |  252 |         50 |         4.62 |         5.04 |
| Legal    |  195 |  164 |         50 |         3.9  |         3.28 |
| All      |  600 |  596 |        150 |         4    |         3.97 |

Legal sample sheet: 40 of 359 unstable Legal items (seed 42).
