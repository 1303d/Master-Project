# Task extraction v3.1 — full run on batch3s_2000 + stability subset (2026-12-04)

Frozen config: `data/task_extraction/extraction_v3_1_manifest.json` (verify OK before every live step).
Model claude-sonnet-5-5, prompt v3.1, max_tokens 8,000, effort medium, gate_v3.1, completeness + one retry.
Script `scripts/extract_full_v3_1.py`. Numbers below are from `full_run_report.json` and `dry_run.json` (this folder)
and the key2 ledger. Not a gold score. No posting text in this folder.

## 1. Cost (key2 ledger)
- First answers $15.466071 + retries $0.553298 + stability $0.848024 + stability retries $0.042996 =
  **$16.910389** for this job (cap $30). The dry run expected $17.54.
- key2 total recorded: $17.301258. No team cap on key2 (confirmed 2026-12-03).
- Two send calls failed with a network error (server disconnected). The API batch list showed that no batch was
  created either time, so both reservations were released by hand (abandoned intents). Nothing was sent twice.

## 2. Postings (1,988 open + 12 held out)
- Open: complete 1,886, retried_ok 1, **needs_review 101**, failed (no answer) 0.
- E14-E25: 12/12 answered and **sealed** under `data/quarantine/` (171 rows, sha256 1e334be8…); 0 of their rows
  in `task_statements.csv`.
- Rows: accepted 13,676, review 11,061, rejected_duplicate 16, rejected_evidence_not_found 3.
- no_tasks true: 90 postings (R15).

## 3. Tasks kept per posting, by sector (open postings)
| sector | postings | tasks | mean | median |
|---|---|---|---|---|
| AI/Data | 664 | 8,092 | 12.19 | 11 |
| IT | 663 | 9,569 | 14.43 | 14 |
| Legal | 661 | 7,076 | 10.70 | 10 |
| all | 1,988 | 24,737 | 12.44 | 11 |

## 4. Gate flags (rows used)
coordinated_objects 5,782; long_task_text 1,500; coordinated_verbs 1,420; r3_two_main_verbs 1,420;
r13_responsibility_disagrees 1,062; coordinated_activities 817; requirement_section 691; qualification_evidence 638;
responsibility_ambiguous 567; activity_in_clause 538; responsibility_mismatch 491; **verb_not_in_evidence 357**;
assist_wording_dropped 259; ambiguous_location 175; weak_support 173; lead_not_in_evidence 57; low_support 42;
evidence_not_exact 11; r11_evidence_not_exact 11; reads_like_qualification 3; fuzzy_location 1.

## 5. Completeness gate on unseen data
- 102 of 1,988 open postings flagged incomplete (5.1%), all `too_few_tasks`. No cut-offs, no broken JSON.
- The retry fixed **1 of 102**. Retry task counts match the first answer (median change 0, range -6 to +2).
  Flagged postings: median 22 duty sentences, 7 tasks (ratio 0.33).
- So the model is consistent on these postings. The flag reflects the duty-sentence counter (built on 13 tuning
  postings), or a stable choice of the model; a second try does not change it. The 101 needs_review postings keep
  their tasks (the attempt with more tasks); 8 of them have 0 tasks.

## 6. Stability subset (100 postings, seed 20261204, not E01-E25; rep 2 scored against rep 1)
- Strict F1 **0.9586** (CI 0.9449-0.9711), lenient F1 **0.9717** (CI 0.9602-0.9821).
- Flagged incomplete: 4% in rep 1, 4% in rep 2 (the same 4 postings both times).
- **Retry fixed 1 of the 8 flagged answers** (rep 1: 0 of 4; rep 2: 1 of 4). This is the unseen-data check of the
  completeness gate: it does not hold up.
- Tasks per posting (median): rep 1 AI/Data 13, IT 17, Legal 11.5, all 13; rep 2 AI/Data 13, IT 16, Legal 10.5, all 13.

## 7. Flags for you (nothing changed; the config stays frozen)
- The completeness retry is mostly wasted ($0.60 here). Options: drop the retry and keep the flag as a review list,
  or rebuild the duty counter on new labelled postings (a new config version).
- The 101 needs_review postings need a human look, not more retries.
- E14-E25 can be scored once with scorer v3 `--test-run` after their R1-R20 labels exist.
