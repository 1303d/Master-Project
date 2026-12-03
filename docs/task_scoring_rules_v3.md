# Task scoring rules v3 (FROZEN 2026-12-02)

Code: `src/task_scoring_v3.py`, CLI `scripts/score_tasks_v3.py`. Hashes, thresholds, seed and library versions:
`data/task_extraction/task_scoring_v3_manifest.json`. `python scripts/score_tasks_v3.py verify` fails if a hash differs.
Any change = a new version (v4), with date and reason. Scorer v2 (`src/task_scoring.py`) is kept unchanged.

## Why v3
Gold tasks carry qualifiers ("... by interacting with the end-user", codebook R16 / R19), so matching on task wording is
unfair. v3 matches on WHERE the task is in the posting (evidence) and WHAT is done (main verb).

## Inputs
- Gold: template workbook, sheets E01-E25. B1 = posting_id, B3 = status. Task rows from row 8, columns A-G:
  task_index, task, evidence, section, responsibility, unsure, notes. NONE in the first task cell = no tasks.
- Extractor: `task_statements.csv` from `src/task_extraction.py`. Only rows with status `accepted` or `review` are
  scored. Other statuses (rejected, duplicate) are counted, not scored.
- Posting texts: the frozen eval set (`extract_tasks.eval_postings`, every text hash checked).

## Matching (fixed before any results were seen)
1. Find each evidence quote in the posting text as character spans.
   - Gold: exact find only.
   - Extractor: the gate's locate logic: exact, then case-insensitive, then normalised. Fuzzy is ignored.
   - A quote that appears more than once gives several spans; the best pair counts.
   - Evidence that cannot be found = the task can never match. It still counts (gold: a miss; extractor: a false
     positive) and is reported separately.
2. Evidence match: overlap coefficient = shared characters / length of the shorter span, at least 0.5.
   So an extractor quote that contains a shorter gold quote matches.
3. Main verb: the first word of the task (skipping a leading "to", "also", "then" and -ly adverbs), reduced by a
   rule lemmatiser. spaCy is not a repo dependency, so the rules are: a small irregular-verb table, then strip
   -ies/-ied (to -y), -ing, -ed, -s; undo a doubled last consonant; drop a final e. Every form of a verb gets the
   same key ("manage", "managed", "managing" -> "manag").
4. Strict match = evidence match AND same main verb. Lenient match = evidence match only.
5. One-to-one inside each posting: each gold row and each extractor row is used at most once. The assignment
   maximises the number of matches (Hungarian algorithm, scipy). Among equal counts it prefers higher overlap.
   This matters for split rows (codebook R3): "Design / Develop / Test reports" share one evidence; the verb picks
   the right gold row. Strict and lenient are assigned separately.

## Metrics
- Strict and lenient precision, recall, F1: micro over all tasks, per sector and per posting.
- 95% CI: bootstrap over postings, 2,000 resamples, seed 20261202.
- Recall on gold rows with unsure = n only.
- On strict matches: responsibility accuracy and section accuracy.
- NONE postings: the number of extractor tasks on them (each is a false positive).
- Counts: unlocatable evidence (gold, extractor); duplicates (same task text and same spans in one posting).

## Status rules
- Default: only sheets with status `complete_with_tasks` or `complete_no_tasks` count.
- `--include-in-progress` adds `in_progress` sheets, for tuning runs only. Every output of that mode is labelled
  "TUNING - not a test score".
- Sheets E14-E25 are the test set. The scorer refuses them unless `--test-run` is given. Each test run is appended
  to `data/task_extraction/task_scoring_v3_test_log.jsonl`, so we can see the test set was scored only once.
  `--test-run` cannot be combined with `--include-in-progress`.
