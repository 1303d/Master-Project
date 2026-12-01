# Anthropic spend (eval runs)

Prices: official pricing page, checked 2026-11-15. Batch API = 50% off. Budget $25. Rebuilt 2026-11-30 21:03.

**Cumulative: $21.1978** over 3936 responses.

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
| v9a_claude-sonnet-5-5_2026-11-17 / claude-sonnet-5-5 | claude-sonnet-5-5 | 150 | 166,460 | 9,330 | 690,420 | 112,216 | $0.7737 | $0.00516 |
| v9a_repeat1_claude-sonnet-5-5_2026-11-17 / claude-sonnet-5-5 | claude-sonnet-5-5 | 150 | 166,460 | 4,665 | 695,085 | 110,673 | $0.7604 | $0.00507 |
| batch3s_v9a_claude-sonnet-5-5_2026-11-17 / claude-sonnet-5-5 | claude-sonnet-5-5 | 2000 | 2,124,688 | 13,995 | 9,316,005 | 1,362,909 | $9.4220 | $0.00471 |
| surprise_v9a_claude-sonnet-5-5_2026-11-17 / claude-sonnet-5-5 | claude-sonnet-5-5 | 30 | 34,836 | 4,665 | 135,285 | 20,165 | $0.1482 | $0.00494 |
| sprint4_3s_naming / claude-sonnet-5-5 | claude-sonnet-5-5 | 41 | 115,325 | 898 | 35,920 | 28,997 | $0.2632 | $0.00642 |
| sprint4_3s_naming_ev / claude-sonnet-5-5 | claude-sonnet-5-5 | 38 | 109,061 | 898 | 33,226 | 27,479 | $0.2492 | $0.00656 |
| sprint4_3s_naming_sent / claude-sonnet-5-5 | claude-sonnet-5-5 | 35 | 99,866 | 898 | 30,532 | 26,178 | $0.2334 | $0.00667 |
| sprint4_3s_naming_ev_reviewed / claude-sonnet-5-5 | claude-sonnet-5-5 | 12 | 23,405 | 898 | 9,878 | 9,169 | $0.0709 | $0.00591 |
| entity_resolution_v1 / claude-sonnet-5-5 | claude-sonnet-5-5 | 153 | 319,928 | 836 | 127,072 | 190,121 | $1.2780 | $0.00835 |
| sprint4_3s_naming_er / claude-sonnet-5-5 | claude-sonnet-5-5 | 35 | 97,926 | 898 | 30,532 | 25,002 | $0.2256 | $0.00645 |
| sprint4_3s_naming_er_a / claude-sonnet-5-5 | claude-sonnet-5-5 | 11 | 28,077 | 898 | 8,980 | 8,482 | $0.0721 | $0.00655 |
| skill_definition_v1 / claude-sonnet-5-5 | claude-sonnet-5-5 | 27 | 38,864 | 0 | 0 | 33,033 | $0.2040 | $0.00756 |
| sprint4_3s_naming_er_b / claude-sonnet-5-5 | claude-sonnet-5-5 | 23 | 62,237 | 898 | 19,756 | 16,293 | $0.1458 | $0.00634 |
| sprint4_3s_naming_er_c03 / claude-sonnet-5-5 | claude-sonnet-5-5 | 37 | 107,033 | 0 | 33,226 | 28,974 | $0.2536 | $0.00685 |
| sprint4_3s_naming_er_c05 / claude-sonnet-5-5 | claude-sonnet-5-5 | 42 | 125,925 | 0 | 37,716 | 33,911 | $0.2974 | $0.00708 |
| product_of_v1 / claude-sonnet-5-5 | claude-sonnet-5-5 | 103 | 109,123 | 623 | 63,546 | 54,151 | $0.3838 | $0.00373 |
| sprint4_3s_naming_er_tools / claude-sonnet-5-5 | claude-sonnet-5-5 | 27 | 68,684 | 898 | 23,348 | 19,401 | $0.1680 | $0.00622 |
| bucket_check_v1 / claude-sonnet-5-5 | claude-sonnet-5-5 | 19 | 33,822 | 538 | 9,684 | 17,939 | $0.1247 | $0.00656 |
| skill_rerank_v1_dev / claude-sonnet-5-5 | claude-sonnet-5-5 | 10 | 30,371 | 0 | 0 | 3,854 | $0.0496 | $0.00496 |
| task_extraction_v2_pilot30 / claude-sonnet-5-5 | claude-sonnet-5-5 | 5 | 6,954 | 1,996 | 7,984 | 5,649 | $0.0381 | $0.00762 |
| task_extraction_v2_eval25 / claude-sonnet-5-5 | claude-sonnet-5-5 | 25 | 25,318 | 1,996 | 47,904 | 22,964 | $0.1450 | $0.00580 |

## Per model

| model | responses | USD |
|---|---:|---:|
| claude-haiku-5-5 | 181 | $0.1195 |
| claude-sonnet-5-5 | 3574 | $18.9201 |
| claude-opus-5-5 | 181 | $2.1582 |
