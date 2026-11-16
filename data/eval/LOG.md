# eval180 run log

One line per run (or block). Settings in each run folder's `run.json`.

| date | prompt | model | settings | set | postings | folder / status |
|---|---|---|---|---|---|---|
| 2026-11-15 | v8 | qwen/qwen3.8-27b (Groq) | typed skill/knowledge/tool, temp 0, reasoning hidden, delay 40 | dev_150 (masked) | 17 done | ABANDONED (plan changed to Claude); never compared |
| 2026-11-15 | v9 | qwen/qwen3.8-27b (Groq) | same as above | dev_150 (masked) | 10 done | ABANDONED; never compared |
| 2026-11-15 | v8 | claude-sonnet-5-5 | Batch API, cached system (5m), typed strict JSON, effort medium, thinking adaptive (default), max_tokens 16000, temperature not settable | dev_150 first 10 | block 1: 10/10 done, 0 failed, 243 items, $0.0606 (msgbatch_01MhnHMGoaFoeDhKBRQtS8Er) | runs/v8_claude-sonnet-5-5_2026-11-15 |
| 2026-11-15 | v9 | claude-sonnet-5-5 | same as v8 row | dev_150 first 10 | block 1: 10/10 done, 0 failed, 248 items, $0.0633 (msgbatch_01MqjNCWPDLrTqyFx3S3pVUU) | runs/v9_claude-sonnet-5-5_2026-11-15 |
