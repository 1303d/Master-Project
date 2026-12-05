# Task row status policy

Code: `src/task_row_policy.py`, run by `scripts/apply_task_row_policy.py`. Each version is its own file in `config/`.

- **v1** (`config/task_row_policy_v1.yaml`, 2026-12-05): flags in three groups, INFORMATIONAL / AUTO-FIX / BLOCKING.
  AUTO-FIX set responsibility to the R13 code rule (`src/task_extraction_v3.responsibility_r13`). Kept for the record.
- **v1.1** (`config/task_row_policy_v1_1.yaml`, 2026-12-05, current): the four responsibility flags
  (r13_responsibility_disagrees, responsibility_mismatch, responsibility_ambiguous, assist_wording_dropped) moved to
  INFORMATIONAL. `responsibility` = the model's label; the R13 code label is kept in `responsibility_rule_v1` for
  later analysis only.

**Note (2026-12-05):** R13 code rule failed its validation (8/30 wrong in the auto-fix sample: phrases like 'under
the supervision of' or 'management team' trigger lead; 'leadership' is missed; it reads the whole evidence, not the
task's own verb). The model label is kept; rule v2 is post-demo work.

Usable rows = accepted + informational (+ auto_fixed in v1). Blocked rows (blocking flags or a `rejected_*` status)
stay in the data, are left out of statistics, and go to `data/processed/tasks_v1/review_queue.csv` (local only).
Numbers: `reports/task_taxonomy/tasks_v1/row_policy_metrics_v1_1.json`.
