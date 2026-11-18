# Addendum: gold v4 (dev) rescore, 2026-11-04

Dev half only (50 postings). No API calls. Scoring = `src/evaluate.py`, unchanged; sectors from `gold_split.csv`; aliases `config/skill_aliases_manual.csv`.

**Gold v4 provenance:** the 77 v3 -> v4 changes were proposed by Claude and GPT and approved by Dhanush; they were **not labelled independently** (`human_verified` = "approved, not independently labelled"). 18 items stay open (`data/gold/still_open_after_v4.csv`).

**Not done: Haiku re-runs at temperature 0 (`v3_t0`, `v8_t0`).** (1) The Anthropic key in `.env` returns 401 invalid x-api-key. (2) Even with a key, Claude Haiku 5.5 rejects non-default sampling values (400), and the installed SDK (1.16) has no `temperature` argument. The Haiku rows below are the existing default-sampling runs (v3, v8 from 2026-10-29/30).

## Change counts (v3 -> v4)

| action | source | count |
|---|---|---|
| ADD | model_review (Claude + GPT) | 46 |
| ADD | rule application | 1 |
| REMOVE | model_review (Claude + GPT) | 16 |
| REMOVE | rule application | 3 |
| REVISE | model_review (Claude + GPT) | 5 |
| REVISE | rule application | 6 |

v4 without model hints drops 46 ADD labels whose source is model_review.

## Scores (runs x gold versions)

| gold | run | gold_items | predicted | P_strict | R_strict | F1_strict | P_lenient | R_lenient | F1_lenient | F1_strict_alias |
|---|---|---|---|---|---|---|---|---|---|---|
| v2 | claude-haiku-5-5_v3 | 675 | 773 | 0.622 | 0.713 | 0.664 | 0.702 | 0.804 | 0.750 | 0.664 |
| v2 | claude-haiku-5-5_v8 | 675 | 671 | 0.700 | 0.696 | 0.698 | 0.784 | 0.779 | 0.782 | 0.704 |
| v2 | qwen_qwen3.8-27b_v3 | 675 | 702 | 0.640 | 0.665 | 0.652 | 0.717 | 0.745 | 0.731 | 0.658 |
| v2 | qwen_qwen3.8-27b_v8 | 675 | 630 | 0.667 | 0.622 | 0.644 | 0.763 | 0.713 | 0.737 | 0.650 |
| v3_proposed | claude-haiku-5-5_v3 | 709 | 773 | 0.668 | 0.728 | 0.696 | 0.748 | 0.815 | 0.780 | 0.696 |
| v3_proposed | claude-haiku-5-5_v8 | 709 | 671 | 0.759 | 0.718 | 0.738 | 0.841 | 0.795 | 0.817 | 0.743 |
| v3_proposed | qwen_qwen3.8-27b_v3 | 709 | 702 | 0.679 | 0.673 | 0.676 | 0.759 | 0.752 | 0.755 | 0.682 |
| v3_proposed | qwen_qwen3.8-27b_v8 | 709 | 630 | 0.719 | 0.639 | 0.677 | 0.819 | 0.728 | 0.771 | 0.683 |
| v4 | claude-haiku-5-5_v3 | 737 | 773 | 0.690 | 0.723 | 0.706 | 0.775 | 0.813 | 0.793 | 0.706 |
| v4 | claude-haiku-5-5_v8 | 737 | 671 | 0.800 | 0.729 | 0.763 | 0.888 | 0.809 | 0.847 | 0.768 |
| v4 | qwen_qwen3.8-27b_v3 | 737 | 702 | 0.692 | 0.659 | 0.675 | 0.772 | 0.735 | 0.753 | 0.681 |
| v4 | qwen_qwen3.8-27b_v8 | 737 | 630 | 0.727 | 0.621 | 0.670 | 0.825 | 0.706 | 0.761 | 0.676 |
| v4_no_model_hints | claude-haiku-5-5_v3 | 691 | 773 | 0.661 | 0.740 | 0.698 | 0.739 | 0.826 | 0.780 | 0.698 |
| v4_no_model_hints | claude-haiku-5-5_v8 | 691 | 671 | 0.753 | 0.731 | 0.742 | 0.832 | 0.808 | 0.819 | 0.747 |
| v4_no_model_hints | qwen_qwen3.8-27b_v3 | 691 | 702 | 0.670 | 0.680 | 0.675 | 0.744 | 0.755 | 0.749 | 0.681 |
| v4_no_model_hints | qwen_qwen3.8-27b_v8 | 691 | 630 | 0.706 | 0.644 | 0.674 | 0.803 | 0.732 | 0.766 | 0.680 |

## Paired bootstrap (2,000 draws, same 50 postings)

| gold | this | baseline | metric | baseline_F1 | this_F1 | diff | ci95_low | ci95_high | contains_0 |
|---|---|---|---|---|---|---|---|---|---|
| v4 | claude-haiku-5-5_v8 | claude-haiku-5-5_v3 | strict | 0.706 | 0.763 | 0.057 | 0.022 | 0.090 | no |
| v4 | claude-haiku-5-5_v8 | claude-haiku-5-5_v3 | lenient | 0.793 | 0.847 | 0.053 | 0.025 | 0.082 | no |
| v4 | qwen_qwen3.8-27b_v8 | claude-haiku-5-5_v8 | strict | 0.763 | 0.670 | -0.093 | -0.143 | -0.048 | no |
| v4 | qwen_qwen3.8-27b_v8 | claude-haiku-5-5_v8 | lenient | 0.847 | 0.761 | -0.086 | -0.119 | -0.054 | no |
| v4_no_model_hints | qwen_qwen3.8-27b_v8 | claude-haiku-5-5_v8 | strict | 0.742 | 0.674 | -0.068 | -0.120 | -0.025 | no |
| v4_no_model_hints | qwen_qwen3.8-27b_v8 | claude-haiku-5-5_v8 | lenient | 0.819 | 0.766 | -0.053 | -0.087 | -0.022 | no |

## Independence (v4 labels split by v2 `suggested_skills`, lenient recall)

`src/bias_check.py` reads only `gold_labels.csv` (v1) and has no gold option, so it cannot run on v4 unchanged; this table does the same split on v4. Model-review ADDs fall in the second part.

| run | gold_part | items | recall_lenient |
|---|---|---|---|
| claude-haiku-5-5_v8 | accepted LLM suggestion | 371 | 0.836 |
| claude-haiku-5-5_v8 | human-added / rewritten / model-review | 366 | 0.784 |
| qwen_qwen3.8-27b_v8 | accepted LLM suggestion | 371 | 0.717 |
| qwen_qwen3.8-27b_v8 | human-added / rewritten / model-review | 366 | 0.705 |
