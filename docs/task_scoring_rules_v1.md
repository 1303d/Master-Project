# Task scoring rules v1 (`task_scoring_v1`) — FROZEN 2026-11-30, before any model output for eval_25

Code: `src/task_scoring.py` (rules + constants) and `scripts/score_tasks.py` (loading + guards). Their sha256 are in
`data/task_extraction/eval25_execution_manifest_v1.json`; the scorer refuses to run if either file changes.
Labels: reference v1 (`data/eval/task_gold/locked/task_gold_eval25_reference_v1.xlsx`, sha256 `d935d654…2861`).
Supersedes the weight-offset mechanism in `task_extraction_unsure_scoring_proposal.md` with an explicit two-stage
assignment (approved: certain matches are assigned before remaining predictions can match unsure rows).

## 1. Inputs
- Gold: every task row of a sheet; evidence must be an exact substring of the posting (all occurrences are its spans).
  `unsure = y` marks an unsure row (14 of 305). Sheets with `complete_no_tasks` (E09) have no rows.
- Predictions: rows of the eval25 run's `task_statements.csv`; spans from `evidence_start/end` and `all_starts`
  (rows whose evidence was not located have no span and can never match).
- Views: **raw** = every row except `rejected_schema`; **kept** = `accepted` + `review`; **accepted** = `accepted`.

## 2. Pair compatibility (per posting)
- content-stem F1 = 2·|A∩B| / (|A|+|B|) over `task_extraction.content_stems` of the two task texts.
- **strict**: evidence spans overlap AND stem F1 ≥ 0.5.
- **lenient**: spans overlap or lie in the same sentence (`task_extraction.sentence_span`) AND stem F1 ≥ 0.3.
- Pair weight = stem F1 + 0.0001 × span-overlap fraction (tie-break only).
- Assignment = one-to-one, maximum total weight (Hungarian, `scipy.optimize.linear_sum_assignment`).

## 3. Unsure rows
**Primary (unsure excluded)**
1. Stage 1: assign predictions to CERTAIN rows only.
2. Stage 2: assign the remaining predictions to UNSURE rows.
3. Neutral = predictions assigned in stage 2 + remaining predictions compatible with any unsure row.
4. TP = stage-1 pairs; FP = predictions − TP − neutral; FN = certain rows not assigned. Unsure rows are never FN.
   Precision = TP / (TP + FP); recall = TP / (TP + FN).

**Sensitivity (unsure included)**: one assignment over all rows; no neutral class.

## 4. Aggregation and reporting
- Postings with gold `complete_no_tasks` are outside P/R/F1; a 2×2 table (gold no-task × model no-task) covers all 25.
- Micro (headline) and macro (mean over postings with a defined value) P/R/F1; micro per sector.
- 95 % percentile bootstrap of micro P/R/F1: 10,000 resamples of postings, seed 25.
- Diagnostics: over-merge (a matched prediction also compatible with another unmatched scored row), over-split (a
  scored row compatible with ≥ 2 predictions), responsibility and section agreement + confusion on matched pairs,
  number of neutral predictions, unsure rows matched (primary).
- Every combination is reported: 2 policies × 3 views × 2 modes = 12 result sets, primary and sensitivity side by side.
  A gap between them larger than the bootstrap interval is reported, not resolved by choosing one.

## 5. Guards (scripts/score_tasks.py)
Stops unless: labels sha256 = reference v1; scoring code sha256 = execution manifest; the execution manifest links
reference v1; `verify-eval` passes; the run folder is the eval25 folder; all 25 postings are collected (`done` /
`no_tasks`, no partial scoring); every output row has the frozen gate version; results folder does not exist yet.

## 6. Known limits
Single annotation pass (human-authored labels with AI-assisted revisions approved in bulk): no inter-annotator ceiling.
25 postings: small; read differences against the bootstrap intervals.
