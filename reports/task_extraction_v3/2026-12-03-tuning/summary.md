# Task extraction v3 — tuning on E01-E13 (2026-12-03) — TUNING, not a test score

Prompt `prompts/task_extraction_v3.txt`, model `claude-sonnet-5-5`, Message Batches, cached system prompt, effort medium,
adaptive thinking (model default), max_tokens 8,000. Code: `scripts/extract_tasks_v3.py`, `src/task_extraction_v3.py`.
Only E01-E13 were sent. E14-E25, the 30 surprise postings and the 2,000 were not run.
No posting text is in this folder; the `.xlsx` files here are gitignored (task text and evidence).

## 1. Ledger (key2)
- New ledger `data/eval/spend_ledger_key2.csv`; every row has `key_label` = key2 (`scripts/spend_keys.py`).
  The old ledger `data/eval/spend_ledger.csv` (key1: 3,936 rows, $21.1978) is unchanged.
- Key2 team budget $25 (PROVISIONAL, pending the professor's confirmation). This prompt's hard cap is $1.00
  (`PROMPT_CAP`, not overridable): every submission was checked under the key2 lock with worst-case reservations.
- Spent on key2 (source: key2 ledger): run 1 $0.088580 (13 responses), run 2 $0.089762 (13) = **$0.178342**.
  Cap checks printed at submission: run 1 $0.5844 of $1.00; run 2 $0.0886 spent + $0.5844 new = $0.6730 of $1.00.

## 2. Job-ID join check (`join_check.json`, free)
- `batch3s_2000.csv`: 2,000 rows, 2,000 unique ids, all `li_` prefix, no whitespace.
- eval25 25/25, E01-E13 13/13, E14-E25 12/12 inside batch3s; gold sheet ids = the eval25 label order.
- Skill mentions (`prepared_mentions.csv`): 39,821 rows, all 39,821 have a posting_id in batch3s (1,995 postings).
- Surprise 30: same `li_` format, **0/30 in batch3s** (a separate held-out sample, not a format problem).
- No format mismatch, so the task loader was not changed.

## 3. Prompt v3 and gate
- R1-R20 copied word for word from `docs/task_codebook_R1_R20.md` (tested). 14 decided examples, all invented;
  a test checks that none appears in the eval25 posting texts. Injection guard kept.
- Output per task: task, evidence, section, responsibility, unsure, notes, rules_applied; per posting: no_tasks (R15).
- **temperature: not sent.** Claude Sonnet 5.5 rejects non-default sampling values (API returns 400), so 0 is not
  allowed. Run-to-run variation is measured in section 6 instead.
- gate_v3.0 = gate_v2.2 + `r11_evidence_not_exact`, `r11_verb_not_in_evidence`, `r13_responsibility_disagrees:<computed>`
  (R13 recomputed from the wording), `r3_two_main_verbs` (R3/R16), `no_tasks_conflict`. Flags only; flagged rows = review.
- UI level mapping in code: assist -> "With support", perform -> "Independently", lead -> "Leads others";
  skill level = "Pending".

## 4. Dry run (`dry_run.json`, no API call)
Input = (prompt + posting chars) / 3.5; output LOW = the v2 eval25 output of the same posting, HIGH = 2x LOW.
- E01-E13: $0.0892 (low) to $0.1433 (high); worst case $0.5637. Actual run 1: $0.0886 (count_tokens input 51,526).
- **Full 2,000: $14.80 (low) to $23.99 (high), $20.48 with the system prompt cached.** That is most of the
  provisional $25 key2 budget, which 16 students share.

## 5. Tuning run 1 (`run1_score_TUNING.json`, scorer v3 --include-in-progress)
| | P | R | F1 | 95% CI F1 |
|---|---|---|---|---|
| strict | 0.9008 | 0.7973 | **0.8459** | 0.7037-0.9204 |
| lenient | 0.9618 | 0.8514 | **0.9032** | 0.7678-0.9638 |
- 148 gold, 131 extractor tasks (80 accepted, 51 review). Responsibility 0.9831, section 0.9915 on strict matches.
- E09 (gold NONE): `no_tasks` true, 0 rows.
- Gate flags (rows): coordinated_objects 29, long_task_text 11, coordinated_verbs 6, r3_two_main_verbs 6,
  qualification_evidence 4, requirement_section 3, activity_in_clause 3, r13_responsibility_disagrees 3,
  responsibility_mismatch 2, weak_support 1, coordinated_activities 1. No r11 flags: all evidence was exact.
- Run 2 for reference (`run2_score_TUNING.json`): strict F1 0.8997, lenient F1 0.9550.

## 6. Run-to-run agreement (`agreement_run2_vs_run1.json`)
- Run 2 scored against run 1: strict F1 **0.9485** (CI 0.8201-1.0), lenient F1 **0.9485**; run 1 131 tasks, run 2 141.
- Only in run 1: 2 tasks. Only in run 2: 12 tasks, all in E07 (run 1 returned 1 task for E07, run 2 returned 13;
  gold has 15). 10 of 13 postings matched exactly (E05, E07, E08 differ). The E07 drop is the main source of run 1's lower recall.

## 7. Error analysis, run 1 vs gold (`run1_errors_TUNING.json`)
30 misses, 13 extras. Groups (fixed order, first match): verb choice (lenient match only) 17 (8 misses, 9 extras),
other 16 (13 / 3), R3/R16 splitting 5 (5 / 0), R6 vague 3 (3 / 0), R20 including 1, R12 requirements 1 (extra).
14 of the 30 misses are E07 (the run-1 drop above). R7-R10 exclusions: 0 extras. Examples (ids):
verb choice E01:B35 + run-1 li_3889761039:task:26; other E07:B10, E07:B11; splitting E01:B39, E03:B13;
R6 vague E01:B12, E01:B8; R20 E07:B14. Text in `run1_errors_detail.xlsx` (local only). The prompt was not changed.

## 8. Full-run guard (prepared, not run)
`src/task_quarantine.py`: E14-E25 and surprise-30 outputs are kept out of `task_statements.csv` / `posting_status.csv`,
sealed as gzip `task_statements.sealed` under `data/quarantine/` (gitignored), and their requests use their own run
folder and cache there. `open_sealed` opens only with --test-run, all E14-E25 sheets counted, an empty scorer test
log, and no earlier open; it checks the seal's sha256 and logs the open. Live sets with held-out ids are refused now.
