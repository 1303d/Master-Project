# Proposal: how `unsure` gold rows affect eval_25 scoring (prepared 2026-11-30, NOT implemented, NOT approved)

> **Superseded 2026-11-30 by `docs/task_scoring_rules_v1.md`** (approved in principle; implemented as an explicit two-stage assignment: certain rows first, then unsure rows).

Applies to the frozen labels `data/eval/task_gold/locked/task_gold_eval25_reference_v1.xlsx`
(sha256 `d935d654…2861`): 25 postings, 305 tasks, 1 zero-task posting (E09), **14 rows with unsure = y** (4.6 %).
Extends `docs/task_extraction_eval_plan.md` §5; every threshold there stays as fixed. Decided before any model output
for eval_25 exists (none existed at freeze time).

## Sets
- `G_c` = certain gold rows (unsure ≠ y): 291. `G_u` = unsure gold rows: 14. `M` = model rows of one view (raw / kept / accepted).
- Compatibility of a pair (m, g) = plan §5.1 (evidence overlap / same sentence + content-stem F1 ≥ 0.5 strict / 0.3 lenient).

## Matching (both result types)
One-to-one assignment over `G_c ∪ G_u` together (Hungarian, plan §5.1 weights), with **certain rows first**:
pair weight = stem F1 + 1 for a certain row, stem F1 for an unsure row. So an unsure row can never take a prediction
away from a compatible certain row, and no prediction is both a TP and neutral.

## Primary result: unsure rows excluded
- TP = predictions assigned to a certain row. FN = certain rows left unassigned.
- **Neutral** (not TP, not FP, removed from the precision denominator):
  (a) predictions assigned to an unsure row, and
  (b) unassigned predictions that are compatible with any unsure row.
- FP = all other predictions.
- precision = TP / (|M| − neutral); recall = TP / |G_c|; F1 from these. Unsure rows are never FN.
- Responsibility / section agreement, over-merge, over-split: on certain pairs only.

## Sensitivity result: unsure rows included
All 305 rows are ordinary gold; standard one-to-one scoring of plan §5.2 (no neutral class).

## Reporting
- Primary and sensitivity side by side for every view (raw / kept / accepted), micro and macro, per sector, each with
  the 95 % bootstrap interval of plan §5.4 (same seed, 10,000 resamples over postings).
- Also report: number of neutral predictions; how many of the 14 unsure rows the model matched.
- E09 (zero tasks) is outside F1 and goes in the 2×2 no-task table (plan §5.2); unsure rows do not affect it.
- If primary and sensitivity disagree beyond the bootstrap interval, say so; do not pick the better one.

## Conditions
- Scoring code does not exist yet. It must be written and tested on synthetic data, and its sha256 added to
  the label manifest, BEFORE any model output for eval_25 is scored. No tuning after seeing outputs.
- Score once, after all 25 postings are collected (no partial scoring against a baseline).
- Limitation to state: a single annotation pass (human-authored labels with AI-assisted revisions approved in bulk),
  so there is no inter-annotator agreement ceiling (plan §5.4 cannot be computed).
