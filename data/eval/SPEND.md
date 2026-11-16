# Anthropic spend (eval runs)

Prices: official pricing page, checked 2026-11-15. Batch API = 50% off. Budget $25. Rebuilt 2026-11-16 01:06.

**Cumulative: $5.8911** over 963 responses.

## Per run

| run | model | responses | input | cache write | cache read | output | USD | USD/response |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| api_check_2026-11-15 / claude-haiku-5-5 | claude-haiku-5-5 | 1 | 18 | 0 | 0 | 4 | $0.0000 | $0.00000 |
| api_check_2026-11-15 / claude-sonnet-5-5 | claude-sonnet-5-5 | 1 | 18 | 0 | 0 | 4 | $0.0001 | $0.00008 |
| api_check_2026-11-15 / claude-opus-5-5 | claude-opus-5-5 | 1 | 18 | 0 | 0 | 4 | $0.0002 | $0.00015 |
| v8_claude-sonnet-5-5_2026-11-15 / claude-sonnet-5-5 | claude-sonnet-5-5 | 150 | 166,460 | 2,486 | 370,414 | 139,545 | $0.8858 | $0.00591 |
| v9_claude-sonnet-5-5_2026-11-15 / claude-sonnet-5-5 | claude-sonnet-5-5 | 150 | 166,460 | 2,796 | 416,604 | 145,404 | $0.9178 | $0.00612 |
| v9_repeat1_claude-sonnet-5-5_2026-11-15 / claude-sonnet-5-5 | claude-sonnet-5-5 | 150 | 166,460 | 2,796 | 416,604 | 146,085 | $0.9212 | $0.00614 |
| v8_repeat1_claude-sonnet-5-5_2026-11-15 / claude-sonnet-5-5 | claude-sonnet-5-5 | 150 | 166,460 | 2,486 | 370,414 | 140,087 | $0.8885 | $0.00592 |
| v9_claude-haiku-5-5_2026-11-16 / claude-haiku-5-5 | claude-haiku-5-5 | 150 | 166,460 | 2,796 | 416,604 | 359,235 | $0.1004 | $0.00067 |
| v9_claude-opus-5-5_2026-11-16 / claude-opus-5-5 | claude-opus-5-5 | 150 | 166,460 | 2,796 | 416,604 | 141,842 | $1.8001 | $0.01200 |
| v9_repeat1_claude-haiku-5-5_2026-11-16 / claude-haiku-5-5 | claude-haiku-5-5 | 30 | 34,939 | 0 | 83,880 | 67,836 | $0.0191 | $0.00064 |
| v9_repeat1_claude-opus-5-5_2026-11-16 / claude-opus-5-5 | claude-opus-5-5 | 30 | 34,939 | 0 | 83,880 | 27,970 | $0.3580 | $0.01193 |

## Per model

| model | responses | USD |
|---|---:|---:|
| claude-haiku-5-5 | 181 | $0.1195 |
| claude-sonnet-5-5 | 601 | $3.6134 |
| claude-opus-5-5 | 181 | $2.1582 |
