# Free-tier models on prompt v8 (dev, 50 postings), 2026-11-04

Rule: `free_models_decision_rule.md` (written before the runs). Gemini free tier: inputs may be used by Google to improve its products (public job postings only). Quotas are per project.

**Not scored (not all 50 dev postings done):** gemini-3.8-flash_v8. See the run notes below.

## Scores

| gold | run | predicted | P_strict | R_strict | F1_strict | P_lenient | R_lenient | F1_lenient |
|---|---|---|---|---|---|---|---|---|
| v4 | claude-haiku-5-5_v8 | 671 | 0.800 | 0.729 | 0.763 | 0.888 | 0.809 | 0.847 |
| v4 | qwen_qwen3.8-27b_v8 | 630 | 0.727 | 0.621 | 0.670 | 0.825 | 0.706 | 0.761 |
| v4 | openai_gpt-oss-120b_v8 | 789 | 0.616 | 0.659 | 0.637 | 0.695 | 0.744 | 0.718 |
| v4 | mistral-large-4-0_v8 | 776 | 0.689 | 0.726 | 0.707 | 0.780 | 0.821 | 0.800 |
| v4_no_model_hints | claude-haiku-5-5_v8 | 671 | 0.753 | 0.731 | 0.742 | 0.832 | 0.808 | 0.819 |
| v4_no_model_hints | qwen_qwen3.8-27b_v8 | 630 | 0.706 | 0.644 | 0.674 | 0.803 | 0.732 | 0.766 |
| v4_no_model_hints | openai_gpt-oss-120b_v8 | 789 | 0.586 | 0.669 | 0.624 | 0.665 | 0.760 | 0.709 |
| v4_no_model_hints | mistral-large-4-0_v8 | 776 | 0.653 | 0.734 | 0.691 | 0.738 | 0.829 | 0.781 |

## Paired bootstrap (2,000 draws; this - baseline)

| gold | this | baseline | metric | diff | ci95_low | ci95_high | contains_0 |
|---|---|---|---|---|---|---|---|
| v4 | openai_gpt-oss-120b_v8 | claude-haiku-5-5_v8 | strict | -0.126 | -0.177 | -0.080 | no |
| v4 | openai_gpt-oss-120b_v8 | claude-haiku-5-5_v8 | lenient | -0.128 | -0.169 | -0.092 | no |
| v4 | openai_gpt-oss-120b_v8 | qwen_qwen3.8-27b_v8 | strict | -0.033 | -0.081 | 0.020 | yes |
| v4 | openai_gpt-oss-120b_v8 | qwen_qwen3.8-27b_v8 | lenient | -0.043 | -0.076 | -0.011 | no |
| v4 | mistral-large-4-0_v8 | claude-haiku-5-5_v8 | strict | -0.056 | -0.102 | -0.014 | no |
| v4 | mistral-large-4-0_v8 | claude-haiku-5-5_v8 | lenient | -0.047 | -0.082 | -0.014 | no |
| v4 | mistral-large-4-0_v8 | qwen_qwen3.8-27b_v8 | strict | 0.037 | 0.003 | 0.077 | no |
| v4 | mistral-large-4-0_v8 | qwen_qwen3.8-27b_v8 | lenient | 0.039 | 0.009 | 0.070 | no |
| v4_no_model_hints | openai_gpt-oss-120b_v8 | claude-haiku-5-5_v8 | strict | -0.117 | -0.169 | -0.069 | no |
| v4_no_model_hints | openai_gpt-oss-120b_v8 | claude-haiku-5-5_v8 | lenient | -0.110 | -0.154 | -0.071 | no |
| v4_no_model_hints | openai_gpt-oss-120b_v8 | qwen_qwen3.8-27b_v8 | strict | -0.049 | -0.101 | 0.008 | yes |
| v4_no_model_hints | openai_gpt-oss-120b_v8 | qwen_qwen3.8-27b_v8 | lenient | -0.057 | -0.094 | -0.020 | no |
| v4_no_model_hints | mistral-large-4-0_v8 | claude-haiku-5-5_v8 | strict | -0.050 | -0.098 | -0.009 | no |
| v4_no_model_hints | mistral-large-4-0_v8 | claude-haiku-5-5_v8 | lenient | -0.038 | -0.073 | -0.006 | no |
| v4_no_model_hints | mistral-large-4-0_v8 | qwen_qwen3.8-27b_v8 | strict | 0.017 | -0.018 | 0.057 | yes |
| v4_no_model_hints | mistral-large-4-0_v8 | qwen_qwen3.8-27b_v8 | lenient | 0.015 | -0.015 | 0.046 | yes |

## Tokens and limits

| run | tokens_in_mean | tokens_out_mean | tokens_total_mean | tokens_2000 | requests_per_day | tokens_per_min | days_at_tokens_per_min | days_by_requests | days_at_observed_groq_TPD |
|---|---|---|---|---|---|---|---|---|---|
| qwen_qwen3.8-27b_v8 | 2037.900 | 480.720 | 2518.620 | 5037240 | 1000 | 8000 | 0.440 | 2.0 | 19.5 |
| openai_gpt-oss-120b_v8 | 2042.560 | 1662.540 | 3705.100 | 7410200 | 1000 | 8000 | 0.640 | 2.0 |  |
| mistral-large-4-0_v8 | 2016.540 | 8676.660 | 10693.200 | 21386400 | not in headers | 20000 | 0.740 |  |  |

## Decision (pre-registered rule)

**no free model reaches Haiku; best free model = mistral-large-4-0_v8 (unless the professor approves Haiku).**
## Run notes

- **gemini-3.8-flash:** 3 of 50 dev postings done, 1 failed (503 high demand), then 429. Google's error names
  quota `GenerateRequestsPerDayPerProjectPerModel-FreeTier` = **20 requests/day** (retry in ~14.6 h). Run stopped
  2026-11-04 by Claude Code; not scored. 50 dev postings = 3 days; 2,000 postings = ~100 days -> not practical (rule 3)
  whatever its score. It can be finished on dev over 3 days with the same command (cache resumes) if wanted.
- **openai/gpt-oss-120b:** 50/50 done, 0 failed, 0 429s, delay 35 s. Groq headers: 1,000 requests/day, 8,000 tokens/min.
  Its tokens/day is not in the headers; `days_at_observed_groq_TPD` assumes Qwen's observed ~258k/day.
  It predicts more items (789 vs Haiku 671): higher recall than Qwen, much lower precision.
- **mistral-large-4-0:** 50/50 done, 0 failed, delay 40 s, 2026-11-04 17:38Z -> ~19:01Z (~83 min for 49 new calls).
  Pinned ID (Large 3 no longer listed). Reasoning model: ~8.7k output tokens per posting, mostly hidden thinking
  (answer read from the `text` blocks). Needs `top_p: 1` with temperature 0. Headers: 20,000 tokens/min and
  50 requests/min; no per-day cap in the headers. 2,000 postings: ~18 h at the token limit, ~57 h at the dev pace.
  Free "Experiment" tier requires the data-training opt-in (public job postings only).
  It beats Qwen on F1 (+.017 strict, v4 no hints) but the interval contains 0, and it uses ~4x Qwen's tokens.
