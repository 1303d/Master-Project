# EXPLORATORY: label-evidence guardrail and model combinations (dev, 50 postings), 2026-11-05

**Exploratory only: nothing here is adopted.** These ideas were chosen after many dev experiments, so any gain may be luck; a real test needs a rule written first and fresh postings. Gold v4 without model hints; `src/evaluate.py` unchanged; no API calls.

## Guardrail: items flagged (label word stems not all in the evidence)

| run | items | flagged | flagged_share |
|---|---|---|---|
| mistral-large-4-0_v8 | 776 | 78 | 0.101 |
| claude-haiku-5-5_v8 | 671 | 53 | 0.079 |
| qwen_qwen3.8-27b_v8 | 630 | 57 | 0.090 |

20 random flagged Mistral items: `exploratory_guardrail_flagged_mistral_20.csv`.

## Guardrail scores (G1 = flag only = base)

| run | setup | predicted | P_strict | R_strict | F1_strict | P_lenient | R_lenient | F1_lenient |
|---|---|---|---|---|---|---|---|---|
| mistral-large-4-0_v8 | G1 | 776 | 0.653 | 0.734 | 0.691 | 0.738 | 0.829 | 0.781 |
| mistral-large-4-0_v8 | G2 | 748 | 0.623 | 0.674 | 0.648 | 0.743 | 0.805 | 0.773 |
| mistral-large-4-0_v8 | G3 | 775 | 0.603 | 0.676 | 0.637 | 0.711 | 0.797 | 0.752 |
| claude-haiku-5-5_v8 | G1 | 671 | 0.753 | 0.731 | 0.742 | 0.832 | 0.808 | 0.819 |
| claude-haiku-5-5_v8 | G2 | 645 | 0.738 | 0.689 | 0.713 | 0.842 | 0.786 | 0.813 |
| claude-haiku-5-5_v8 | G3 | 655 | 0.733 | 0.695 | 0.713 | 0.824 | 0.781 | 0.802 |
| qwen_qwen3.8-27b_v8 | G1 | 630 | 0.706 | 0.644 | 0.674 | 0.803 | 0.732 | 0.766 |
| qwen_qwen3.8-27b_v8 | G2 | 607 | 0.684 | 0.601 | 0.639 | 0.806 | 0.708 | 0.753 |
| qwen_qwen3.8-27b_v8 | G3 | 624 | 0.668 | 0.603 | 0.634 | 0.771 | 0.696 | 0.732 |

## Guardrail paired bootstrap (2,000 draws)

| comparison | metric | diff | ci95_low | ci95_high | contains_0 |
|---|---|---|---|---|---|
| mistral-large-4-0_v8 G2 - base | strict | -0.044 | -0.065 | -0.024 | no |
| mistral-large-4-0_v8 G2 - base | lenient | -0.008 | -0.018 | 0.001 | yes |
| mistral-large-4-0_v8 G3 - base | strict | -0.054 | -0.077 | -0.033 | no |
| mistral-large-4-0_v8 G3 - base | lenient | -0.029 | -0.044 | -0.017 | no |
| claude-haiku-5-5_v8 G2 - base | strict | -0.029 | -0.046 | -0.015 | no |
| claude-haiku-5-5_v8 G2 - base | lenient | -0.007 | -0.020 | 0.005 | yes |
| claude-haiku-5-5_v8 G3 - base | strict | -0.028 | -0.048 | -0.011 | no |
| claude-haiku-5-5_v8 G3 - base | lenient | -0.017 | -0.036 | -0.001 | no |
| qwen_qwen3.8-27b_v8 G2 - base | strict | -0.034 | -0.053 | -0.019 | no |
| qwen_qwen3.8-27b_v8 G2 - base | lenient | -0.013 | -0.024 | -0.003 | no |
| qwen_qwen3.8-27b_v8 G3 - base | strict | -0.040 | -0.061 | -0.022 | no |
| qwen_qwen3.8-27b_v8 G3 - base | lenient | -0.035 | -0.052 | -0.020 | no |
| Mistral G1 - Haiku G1 | strict | -0.050 | -0.098 | -0.009 | no |
| Mistral G1 - Haiku G1 | lenient | -0.038 | -0.073 | -0.006 | no |
| Mistral G2 - Haiku G2 | strict | -0.065 | -0.113 | -0.022 | no |
| Mistral G2 - Haiku G2 | lenient | -0.040 | -0.073 | -0.011 | no |
| Mistral G3 - Haiku G3 | strict | -0.076 | -0.121 | -0.033 | no |
| Mistral G3 - Haiku G3 | lenient | -0.051 | -0.085 | -0.020 | no |

## Combinations (lenient one-to-one matcher for near-duplicates)

| setup | predicted | P_strict | R_strict | F1_strict | P_lenient | R_lenient | F1_lenient |
|---|---|---|---|---|---|---|---|
| Mistral run 1 | 776 | 0.653 | 0.734 | 0.691 | 0.738 | 0.829 | 0.781 |
| Haiku v8 | 671 | 0.753 | 0.731 | 0.742 | 0.832 | 0.808 | 0.819 |
| Qwen v8 | 630 | 0.706 | 0.644 | 0.674 | 0.803 | 0.732 | 0.766 |
| (a) union Qwen + Mistral | 863 | 0.618 | 0.771 | 0.686 | 0.700 | 0.874 | 0.777 |
| (b) intersection Qwen & Mistral | 543 | 0.783 | 0.615 | 0.689 | 0.877 | 0.689 | 0.771 |
| (c) 2-of-3 vote M1, M2, Qwen | 731 | 0.694 | 0.734 | 0.713 | 0.784 | 0.829 | 0.806 |

## Combinations paired bootstrap (2,000 draws)

| this | baseline | metric | diff | ci95_low | ci95_high | contains_0 |
|---|---|---|---|---|---|---|
| (a) union Qwen + Mistral | Mistral run 1 | strict | -0.005 | -0.016 | 0.006 | yes |
| (a) union Qwen + Mistral | Mistral run 1 | lenient | -0.004 | -0.017 | 0.009 | yes |
| (a) union Qwen + Mistral | Haiku v8 | strict | -0.056 | -0.103 | -0.014 | no |
| (a) union Qwen + Mistral | Haiku v8 | lenient | -0.042 | -0.077 | -0.009 | no |
| (b) intersection Qwen & Mistral | Mistral run 1 | strict | -0.002 | -0.031 | 0.024 | yes |
| (b) intersection Qwen & Mistral | Mistral run 1 | lenient | -0.010 | -0.040 | 0.017 | yes |
| (b) intersection Qwen & Mistral | Haiku v8 | strict | -0.053 | -0.100 | -0.009 | no |
| (b) intersection Qwen & Mistral | Haiku v8 | lenient | -0.048 | -0.082 | -0.015 | no |
| (c) 2-of-3 vote M1, M2, Qwen | Mistral run 1 | strict | 0.022 | 0.008 | 0.035 | no |
| (c) 2-of-3 vote M1, M2, Qwen | Mistral run 1 | lenient | 0.025 | 0.010 | 0.040 | no |
| (c) 2-of-3 vote M1, M2, Qwen | Haiku v8 | strict | -0.028 | -0.072 | 0.012 | yes |
| (c) 2-of-3 vote M1, M2, Qwen | Haiku v8 | lenient | -0.013 | -0.043 | 0.014 | yes |
