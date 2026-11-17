# Review score: review_v9_vs_v9a_CLAUDE.xlsx

Wrong rate = wrong / (correct + wrong); unsure and blank rows are not in the rate. Statistic: net benefit of v9a; bootstrap 95% CI over postings (10,000 resamples, seed 42, stratified by sector).

| sector   |   postings |   v9 rows |   v9 correct |   v9 wrong |   v9 unsure |   v9 blank |   v9a rows |   v9a correct |   v9a wrong |   v9a unsure |   v9a blank |   v9 wrong rate |   v9a wrong rate |   net benefit of v9a |   95% CI low |   95% CI high |
|:---------|-----------:|----------:|-------------:|-----------:|------------:|-----------:|-----------:|--------------:|------------:|-------------:|------------:|----------------:|-----------------:|---------------------:|-------------:|--------------:|
| AI/Data  |         20 |        15 |            4 |         11 |           0 |          0 |         15 |             8 |           7 |            0 |           0 |           0.733 |            0.467 |               89.267 |      -10.412 |       187.269 |
| IT       |         21 |        15 |            7 |          8 |           0 |          0 |         15 |             8 |           7 |            0 |           0 |           0.533 |            0.467 |               21     |      -84.89  |       122.867 |
| Legal    |         19 |        15 |            6 |          9 |           0 |          0 |         15 |            11 |           4 |            0 |           0 |           0.6   |            0.267 |               87.667 |      -30.471 |       207.406 |
| All      |         60 |        45 |           17 |         28 |           0 |          0 |         45 |            27 |          18 |            0 |           0 |           0.622 |            0.4   |              199.978 |       20.972 |       379.236 |

Blank verdicts: 0

**Pre-registered decision (data/eval/LOG.md): choose v9a (CI for the net benefit of v9a is not entirely below 0; ties go to v9a)**
