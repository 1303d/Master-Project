# data/gold — what each file is

Gold sets and labelling rules for Section B. **Do not edit gold files**; add a new file and log it in
[`data/eval/LOG.md`](../eval/LOG.md). Status: **CURRENT** = use this · superseded = kept for history ·
reference = background only. "Rebase" = the 3-sector rebuild after Sprint 4 ([docs/sprints/rebase](../../docs/sprints/rebase/)).

## Current files (rebase)
| file | what it is | status | sprint | read by |
|---|---|---|---|---|
| `LABELING_RULES_v5.1.md` | labelling rules for the 3-sector gold (what is a skill, ESCO / O\*NET rule book) | **CURRENT** | rebase | `scripts/make_surprise_split.py` |
| `INITIATIVES_LABELING.md` | how to label the initiative gold set | **CURRENT** | rebase | — (guide) |
| `initiatives_30.csv` | the 30 initiative texts with IDs, sector and dev/test split (label columns empty) | **CURRENT** | rebase | `scripts/query_initiative.py` |
| `initiatives_dev_10_gpt.csv` | dev gold, 10 initiatives (GPT draft labels, unverified) | **CURRENT** | rebase | `scripts/score_initiatives.py` |
| `initiatives_test_20_final.csv` | test gold v1, 20 initiatives (LLM labels). **Used up: scored once, never score again** | **CURRENT** (closed) | rebase | `scripts/score_initiatives.py` |
| `initiatives_test_v2_15.csv` | test v2 template, 15 rows, not labelled yet (paused) | **CURRENT** (empty) | rebase | — |
| `lookups/tasks_lookup.csv`, `skills_lookup.csv`, `topics_lookup.csv` | ID lookups for labellers (352 tasks, 10,954 skills, 481 topics) | **CURRENT** | rebase | written by `scripts/task_side.py` |

The extraction gold for the rebase (the 30-posting surprise set, LLM-labelled) is **not here**: it is local-only.

## 100-posting gold set (Sprints 1–2)
| file | what it is | status | sprint | read by |
|---|---|---|---|---|
| `gold_labels.csv` | the 100 hand-corrected postings (LLM-suggested, human-corrected) | **CURRENT** for this set | 1–2 | `src/evaluate.py` (default), `src/gold_tool.py`, `src/extract_skills.py`, `src/bias_check.py`, `src/link_reference.py`, `src/make_gold_sample.py`, old scripts |
| `gold_split.csv` | 50 dev / 50 test split. **The test half is used up: never score on it** | **CURRENT** | 2 | `src/evaluate.py`, `src/extract_skills.py`, `src/bias_check.py`, `scripts/sample_gold_3sectors.py`, `scripts/eval_set_report.py` |
| `gold_labels_v2.csv` | gold with 19 traits removed (rule E) | superseded (sensitivity) | 2 | `src/evaluate.py --gold`, `src/link_reference.py` (writes it) |
| `gold_labels_ruleF.csv` | rule F proposal applied | superseded | 3 | — |
| `gold_labels_v3_dev_proposed.csv`, `gold_labels_v4_dev_proposed.csv` | proposed dev-half fixes after the audits | superseded | 3 | old scripts (`old/scripts/`) |
| `changes_v3_to_v4.csv`, `still_open_after_v4.csv` | change list v3 → v4 and the questions left open | superseded | 3 | old scripts |
| `audit/gold_audit_dev_v3_proposed.xlsx` | blind dev audit workbook | superseded | 3 | old scripts |
| `gold_labels_review.xlsx` | Excel export of `gold_labels.csv` for review | reference | 2 | — |
| `second_annotations.csv` | 3 double-labelled postings (agreement) | reference | 2 | — |
| `LABELING_RULES.md` | first labelling rules | superseded by v5.1 | 1–2 | `src/link_reference.py`, old scripts |
| `LABELING_RULES_v5.md` | rules v5 | superseded by v5.1 | rebase | `scripts/make_surprise_workbook.py` |
| `rules_F_G_proposal.md` | proposal for rules F and G | superseded | 3 | old scripts |
| `AUDIT_CHECKLIST.md` | gold audit checklist | reference | 3 | — |
| `CLAUDE_LABELING_PROMPT.md` | prompt used to draft labels with Claude | reference | 1–2 | — |
| `reference/gold_labels_dhanush_backup_2026-10-09.csv` | backup of `gold_labels.csv` from 2026-10-09 | reference | 1 | — |
| `reference/golden-set-priyanka.txt` | Priyanka's 50 draft labels | reference | 1 | — |

## Local-only (not in git, never commit)
`gold_example.xlsx` and `reference/teammate_gold_draft.xlsx` contain raw posting text (removed from git and its history
on 2026-11-18). `labelling/` holds the working labelling packs.
