# Review score: review_opus_vs_sonnet_PRIMARY_BLIND.xlsx

Wrong rate = wrong / (correct + wrong); unsure and blank rows are not in the rate. D = sonnet - opus wrong rate; bootstrap 95% CI over postings (10,000 resamples, seed 42, stratified by sector).

| sector   |   postings |   opus rows |   opus correct |   opus wrong |   opus unsure |   opus blank |   sonnet rows |   sonnet correct |   sonnet wrong |   sonnet unsure |   sonnet blank |   sonnet wrong rate |   opus wrong rate |   D = sonnet - opus |   95% CI low |   95% CI high |
|:---------|-----------:|------------:|---------------:|-------------:|--------------:|-------------:|--------------:|-----------------:|---------------:|----------------:|---------------:|--------------------:|------------------:|--------------------:|-------------:|--------------:|
| AI/Data  |         21 |          15 |              8 |            4 |             3 |            0 |            15 |               11 |              3 |               1 |              0 |               0.214 |             0.333 |              -0.119 |       -0.524 |         0.3   |
| IT       |         21 |          15 |              7 |            4 |             4 |            0 |            15 |               11 |              1 |               3 |              0 |               0.083 |             0.364 |              -0.28  |       -0.68  |         0.083 |
| Legal    |         22 |          15 |              2 |            4 |             9 |            0 |            15 |                4 |              7 |               4 |              0 |               0.636 |             0.667 |              -0.03  |       -0.556 |         0.467 |
| All      |         64 |          45 |             17 |           12 |            16 |            0 |            45 |               26 |             11 |               8 |              0 |               0.297 |             0.414 |              -0.116 |       -0.379 |         0.146 |

Blank verdicts: 0

**Pre-registered decision (data/eval/LOG.md): choose Sonnet (CI for Sonnet wrong - Opus wrong is not entirely above 0; tie goes to the cheaper model)**
