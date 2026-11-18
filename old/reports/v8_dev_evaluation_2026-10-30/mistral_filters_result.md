# Mistral v8 precision fixes (dev, 50 postings, gold v4 without model hints), 2026-11-05

Rule: `mistral_filters_decision_rule.md` (written before the results). Strict scoring, `src/evaluate.py`.
Rule-violation share is a gold-free heuristic (word lists): compare runs, not absolute values.

Dropped items per filter: trait 2, zone 2, rule-list 1 (of 776); list in `mistral_filters_dropped.csv`.
Two-run agreement: 81.1% of base items also in the repeat run (strict match).

## Scores

| variant | predicted | P_strict | R_strict | F1_strict | rule_violation_share | viol_trait | viol_setting | viol_business | viol_routine |
|---|---|---|---|---|---|---|---|---|---|
| mistral-large-4-0_v8 | 776 | 0.653 | 0.734 | 0.691 | 0.023 | 3 | 7 | 0 | 8 |
| F1 trait | 774 | 0.655 | 0.734 | 0.692 | 0.021 | 1 | 7 | 0 | 8 |
| F2 zone | 774 | 0.652 | 0.731 | 0.689 | 0.023 | 3 | 7 | 0 | 8 |
| F3 rule-list | 775 | 0.654 | 0.734 | 0.692 | 0.022 | 2 | 7 | 0 | 8 |
| F123 | 771 | 0.655 | 0.731 | 0.691 | 0.019 | 0 | 7 | 0 | 8 |
| A agree | 629 | 0.760 | 0.692 | 0.724 | 0.019 | 1 | 6 | 0 | 5 |
| A+F123 | 626 | 0.760 | 0.689 | 0.723 | 0.018 | 0 | 6 | 0 | 5 |
| mistral-large-4-0_v8_r1 | 794 | 0.655 | 0.753 | 0.700 | 0.028 | 1 | 12 | 0 | 9 |
| claude-haiku-5-5_v8 | 671 | 0.753 | 0.731 | 0.742 | 0.024 | 1 | 5 | 0 | 10 |
| qwen_qwen3.8-27b_v8 | 630 | 0.706 | 0.644 | 0.674 | 0.029 | 1 | 5 | 1 | 11 |

## Against the base (paired bootstrap, 2,000 draws)

| variant | dP | dR | dF1 | F1_ci95_low | F1_ci95_high | passes_rule |
|---|---|---|---|---|---|---|
| F1 trait | 0.002 | 0.000 | 0.001 | 0.000 | 0.002 | no |
| F2 zone | -0.001 | -0.003 | -0.002 | -0.006 | 0.000 | no |
| F3 rule-list | 0.001 | 0.000 | 0.000 | 0.000 | 0.002 | no |
| F123 | 0.002 | -0.003 | -0.000 | -0.005 | 0.003 | no |
| A agree | 0.107 | -0.042 | 0.033 | 0.008 | 0.060 | no |
| A+F123 | 0.107 | -0.045 | 0.032 | 0.006 | 0.058 | no |

## Decision (pre-registered rule)

**no variant passes the rule; keep plain Mistral v8.**

Chosen setup vs Haiku v8 (strict F1): -0.050 [-0.098, -0.009].
## Exploratory (NOT part of the pre-registered rule; computed after seeing the results)

A agree vs Haiku v8, strict F1: -0.017 [-0.051, +0.014] (interval contains 0). A agree fails the rule on recall
(-0.042 vs the allowed -0.020) although strict F1 rises +0.033 [+0.008, +0.060]. Changing the rule now would be
post-hoc; any decision to use agreement needs a new rule and fresh data (not these 50 dev postings).
Repeat run cost: 50 calls, 100,827 in + 409,108 out tokens (~10.2k per posting; agreement doubles batch tokens).
