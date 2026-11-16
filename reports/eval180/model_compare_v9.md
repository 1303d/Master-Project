# Model comparison, prompt v9 (eval180 dev)

## Cost per posting (Batch API, from the spend ledger)

| model             | run_id                                  |   postings |      usd |   out_tokens |   usd/posting |   usd per 1,000 postings |
|:------------------|:----------------------------------------|-----------:|---------:|-------------:|--------------:|-------------------------:|
| claude-haiku-5-5  | v9_claude-haiku-5-5_2026-11-16          |        150 | 0.10039  |     2394.9   |       0.00067 |                     0.67 |
| claude-haiku-5-5  | v9_repeat1_claude-haiku-5-5_2026-11-16  |         30 | 0.019128 |     2261.2   |       0.00064 |                     0.64 |
| claude-opus-5-5   | v9_claude-opus-5-5_2026-11-16           |        150 | 1.80005  |      945.613 |       0.012   |                    12    |
| claude-opus-5-5   | v9_repeat1_claude-opus-5-5_2026-11-16   |         30 | 0.357978 |      932.333 |       0.01193 |                    11.93 |
| claude-sonnet-5-5 | v9_claude-sonnet-5-5_2026-11-15         |        150 | 0.917835 |      969.36  |       0.00612 |                     6.12 |
| claude-sonnet-5-5 | v9_repeat1_claude-sonnet-5-5_2026-11-15 |        150 | 0.92124  |      973.9   |       0.00614 |                     6.14 |

## Noise: Jaccard with its own repeat (30 noise postings, 10 per sector, seed 3)

Sonnet's repeat covers all 150 postings; only the same noise postings are used here.

| sector   |   postings |   haiku vs haiku_repeat |   sonnet vs sonnet_repeat |   opus vs opus_repeat |
|:---------|-----------:|------------------------:|--------------------------:|----------------------:|
| AI/Data  |         10 |                   0.762 |                     0.848 |                 0.937 |
| IT       |         10 |                   0.741 |                     0.861 |                 0.946 |
| Legal    |         10 |                   0.5   |                     0.831 |                 0.802 |
| All      |         30 |                   0.688 |                     0.85  |                 0.908 |

## Consistent-difference rows available for the blinded sheets (near-matches excluded)

**haiku vs sonnet** (sampled 90 rows)

| sector   |   haiku only |   sonnet only |
|:---------|-------------:|--------------:|
| AI/Data  |           93 |           102 |
| IT       |          122 |            84 |
| Legal    |           98 |           130 |

**opus vs sonnet** (sampled 90 rows)

| sector   |   opus only |   sonnet only |
|:---------|------------:|--------------:|
| AI/Data  |         177 |            38 |
| IT       |         176 |            69 |
| Legal    |         139 |            51 |

