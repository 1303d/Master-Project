# Review score: review_sample_150_BLIND.xlsx

Wrong rate = wrong / (correct + wrong); unsure and blank rows are not in the rate. D = v9 - v8 wrong rate; bootstrap 95% CI over postings (10,000 resamples, seed 42, stratified by sector).

| sector   |   postings |   v8 rows |   v8 correct |   v8 wrong |   v8 unsure |   v8 blank |   v9 rows |   v9 correct |   v9 wrong |   v9 unsure |   v9 blank |   v9 wrong rate |   v8 wrong rate |   D = v9 - v8 |   95% CI low |   95% CI high |
|:---------|-----------:|----------:|-------------:|-----------:|------------:|-----------:|----------:|-------------:|-----------:|------------:|-----------:|----------------:|----------------:|--------------:|-------------:|--------------:|
| AI/Data  |         26 |        25 |           21 |          4 |           0 |          0 |        25 |           23 |          2 |           0 |          0 |           0.08  |           0.16  |         -0.08 |       -0.222 |         0.07  |
| IT       |         25 |        25 |           22 |          3 |           0 |          0 |        25 |           18 |          6 |           1 |          0 |           0.25  |           0.12  |          0.13 |       -0.097 |         0.311 |
| Legal    |         31 |        25 |           16 |          9 |           0 |          0 |        25 |           15 |         10 |           0 |          0 |           0.4   |           0.36  |          0.04 |       -0.21  |         0.267 |
| All      |         82 |        75 |           59 |         16 |           0 |          0 |        75 |           56 |         18 |           1 |          0 |           0.243 |           0.213 |          0.03 |       -0.093 |         0.148 |

Blank verdicts: 0

**Pre-registered decision (data/eval/LOG.md): CI includes 0 but leans toward v8 (D > 0): Dhanush reviews the remaining rows before deciding**
