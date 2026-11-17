# Review score: review_v9_vs_v9a_natural_notes.xlsx

Wrong rate = wrong / (correct + wrong); unsure and blank rows are not in the rate. Statistic: net benefit of v9a; bootstrap 95% CI over postings (10,000 resamples, seed 42, stratified by sector).

| sector   |   postings |   v9 rows |   v9 correct |   v9 wrong |   v9 unsure |   v9 blank |   v9a rows |   v9a correct |   v9a wrong |   v9a unsure |   v9a blank |   v9 wrong rate |   v9a wrong rate |   net benefit of v9a |   95% CI low |   95% CI high |
|:---------|-----------:|----------:|-------------:|-----------:|------------:|-----------:|-----------:|--------------:|------------:|-------------:|------------:|----------------:|-----------------:|---------------------:|-------------:|--------------:|
| AI/Data  |         20 |        15 |            5 |          5 |           5 |          0 |         15 |             7 |           3 |            5 |           0 |           0.5   |            0.3   |               40     |      -88.278 |       180.455 |
| IT       |         21 |        15 |           10 |          2 |           3 |          0 |         15 |             9 |           3 |            3 |           0 |           0.167 |            0.25  |              -53.667 |     -156.086 |        54.524 |
| Legal    |         19 |        15 |            6 |          7 |           2 |          0 |         15 |             9 |           3 |            3 |           0 |           0.538 |            0.25  |               69.615 |      -64.206 |       205.707 |
| All      |         60 |        45 |           21 |         14 |          10 |          0 |         45 |            25 |           9 |           11 |           0 |           0.4   |            0.265 |               55.824 |     -162.214 |       277.932 |

Blank verdicts: 0

**Pre-registered decision (data/eval/LOG.md): choose v9a (CI for the net benefit of v9a is not entirely below 0; ties go to v9a)**
