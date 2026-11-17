# Review score: review_opus_vs_sonnet_SECONDARY_BLIND.xlsx

Wrong rate = wrong / (correct + wrong); unsure and blank rows are not in the rate. D = sonnet - opus wrong rate; bootstrap 95% CI over postings (10,000 resamples, seed 42, stratified by sector).

| sector   |   postings |   opus rows |   opus correct |   opus wrong |   opus unsure |   opus blank |   sonnet rows |   sonnet correct |   sonnet wrong |   sonnet unsure |   sonnet blank |   sonnet wrong rate |   opus wrong rate |   D = sonnet - opus |   95% CI low |   95% CI high |
|:---------|-----------:|------------:|---------------:|-------------:|--------------:|-------------:|--------------:|-----------------:|---------------:|----------------:|---------------:|--------------------:|------------------:|--------------------:|-------------:|--------------:|
| AI/Data  |         21 |          15 |              9 |            5 |             1 |            0 |            15 |               11 |              4 |               0 |              0 |               0.267 |             0.357 |              -0.09  |       -0.471 |         0.314 |
| IT       |         21 |          15 |             10 |            4 |             1 |            0 |            15 |               13 |              1 |               1 |              0 |               0.071 |             0.286 |              -0.214 |       -0.541 |         0.075 |
| Legal    |         22 |          15 |              7 |            8 |             0 |            0 |            15 |                6 |              8 |               1 |              0 |               0.571 |             0.533 |               0.038 |       -0.347 |         0.367 |
| All      |         64 |          45 |             26 |           17 |             2 |            0 |            45 |               30 |             13 |               2 |              0 |               0.302 |             0.395 |              -0.093 |       -0.316 |         0.131 |

Blank verdicts: 0

**Pre-registered decision (data/eval/LOG.md): choose Sonnet (CI for Sonnet wrong - Opus wrong is not entirely above 0; tie goes to the cheaper model)**
