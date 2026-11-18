# Direct path vs task path — DEV only (10 GPT-labelled initiatives)

Choice rule (pre-registered): highest dev skill nDCG@10; tie → simpler. Alias sheet only. Test not touched.

| method | skill nDCG@10 | skill Recall@10 | settings |
|---|---|---|---|
| task-only | 0.221 | 0.237 | β 0.0, T 3, w_task 0.5, w_ds 0.0, w_dt 0.0 |
| direct-only | 0.490 | 0.390 | β 0.2, T 3, w_task 0.0, w_ds 0.5, w_dt 0.0 |
| fusion | 0.389 | 0.349 | β 0.05, T 8, w_task 0.5, w_ds 1.0, w_dt 0.5 |
| fusion + re-rank | 0.442 | 0.377 | best fusion + claude-sonnet-5-5 re-rank of top 50 |
