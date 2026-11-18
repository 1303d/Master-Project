# Mistral v8: extras review and pre-batch findings (dev, 2026-11-05)

Dev half only (50 postings), gold v4 without model hints, `src/evaluate.py` unchanged. Batch model decision below.

## Findings

| Finding | Number | Impact |
|---|---|---|
| Mistral v8 extras reviewed (30 random of 269 strict extras, seed 0) | 12 rewordings of a gold item, 11 real skills missing from the gold, 7 wrong | About 8% of Mistral's items are wrong (7/30 x 269/776). Most of the strict-precision gap is wording or gold incompleteness. **Plain Mistral v8 is the batch model.** |
| Rule violations (traits, settings, outcomes, routine duties; word-list heuristic) | 2.3% of items (Haiku 2.4%, Qwen 2.9%) | Mistral will not create more junk topics than Haiku. |
| Repeat run, identical settings (`--repeat 1`) | strict F1 .700 vs .691 | One run varies by about .01; smaller differences are noise. |
| Label-evidence guardrail (G2 trim, G3 evidence as label) | strict F1 -.03 to -.05 for all three models | Dropped. Most flagged items are legitimate normalisations ("verbally" -> "verbal communication"). |
| Verification pass | not tested | Too few wrong items to justify it. |
| Two-run agreement; 2-of-3 vote (M1, M2, Qwen) | exploratory: agreement F1 .724; vote .713 (gap to Haiku -.028 [-.072, +.012]) | Kept as candidates for a fresh-postings test under `agreement_decision_rule_v2.md`. Not used now. |
| Mistral miss zones (lenient misses: Mistral 118, Haiku 133, Qwen 185) | requirement 44%, duty 31%, elsewhere 20%, not in text 5%; list items 60% | Same pattern as Haiku (39 / 33 / 23%); no zone dominates, so no systematic blind spot. |

The 30 marks were made by Dhanush (with Claude Desktop); the counts above are as he reported them. The review file
`mistral_extras_30_for_review.csv` lists the 30 items; its `your_mark` column was not filled in on disk.

Files: `mistral_extras_30_for_review.csv`, `mistral_filters_result.md`, `exploratory_guardrail_combos.md`,
`mistral_miss_zones.csv` / `_summary.csv`; scripts `scripts/mistral_filters_eval.py`,
`scripts/guardrail_combos_eval.py`, `scripts/mistral_miss_zones.py`.

## Pre-flight checks for the 2,000-posting batch

| Check | Result |
|---|---|
| Code and prompt | `scripts/mistral_batch.cmd` stops unless `src/extract_skills.py` and `prompts/skill_extraction_v8.txt` equal commit `c37101f`. Lochan's code (later, Sprint 4): branch `feature/sprint4-gold-validation-intrusion-v2` at `4389ed7`, used unchanged. |
| Gold overlap | 0 gold posting ids, 0 identical gold texts in `extraction_sample_2000.csv`. |
| Duplicates | 21 near-duplicate groups (same company and title, word-set Jaccard >= 0.9): 47 postings, 26 extra copies. All are extracted; the first posting of each group is canonical for counting (`data/processed/batch_v8_mistral/near_duplicate_groups.json`). |
| Empty / short | 0 empty, 0 under 300 characters (shortest 304, median 2,821). |
| Not English | 1 French posting (n=765, Swiss federal job), 1 English + Spanish (n=941). Kept; reported. |
| Output limit | The Mistral request sends no max-tokens field (same as the dev run), so the model's own maximum applies. Dev answers peaked at 13.8k output tokens. A cut-off answer fails JSON parsing and is logged as FAILED (counted by `scripts/batch_status.py`), never silently kept. Not changed. |
| Shards | Shuffle seed 20261105, 3 shards (667 / 667 / 666), interleaved so any finished prefix is random (`reports/batch_v8_mistral_manifest.json`). |
| Keys | Waiting for Dhanush to confirm the rotated keys; then one test call (`--list-models`, no tokens). |
