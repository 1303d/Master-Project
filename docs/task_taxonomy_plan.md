# Task taxonomy plan (branch `feature/task-taxonomy`)

Base (2026-12-02): files copied from Lochan's `feature/task-extraction-validation` at `a926c11` (files only, no history).
- Done there: stage a (extraction, prompt `task_extraction_v2`), stage b (evidence gate `gate_v2.2`), and scorer `task_scoring_v2`.
- Thin slice results: `reports/task_taxonomy/2026-12-03-slice/summary.md` (module letters there follow the brief: f = O*NET map, e = emerging, g = task -> skill).
- Stages without a slice result are **not started**. Codebook: `docs/task_codebook_R1_R20.md` (rule text pending).

## Stages

| stage | what | status |
|---|---|---|
| c. Canonical form | One canonical verb + object per task (verb list, object head, keep tools / laws / documents as qualifiers) | thin slice 2026-12-03 (148 gold tasks): works, caveats |
| d. Cross-posting dedup | Merge the same task across postings (canonical form + embedding check; stable `task_id`) | thin slice 2026-12-03 (148 gold tasks): works |
| e. O\*NET activity mapping | Map tasks to O\*NET work activities (DWA → IWA → GWA); report coverage per level | thin slice 2026-12-03 (148 gold tasks): weak (22% coverage; margin rule). v3 2026-12-04 **frozen**: V8 (soft prior, IWA = mean of top-3), `reports/task_taxonomy/2026-12-04-onet-v3/`; awaits human review |
| f. Emerging-task clusters | Cluster tasks that map to no O\*NET activity (new / emerging work) | thin slice 2026-12-03 (148 gold tasks): list only; not a signal yet |
| g. Stability tests | Seed, 80% subset and embedding-swap tests for stages d-f (same method as `reports/stability/`) | not started |
| h. Task → skill links | Within the posting: link each task to the posting's own extracted skills. Score with lift / support across postings. No LLM matcher. | thin slice 2026-12-03 (148 gold tasks): works; lift Pending |
| i. Level cues + seniority | `responsibility` (perform / assist / lead, already extracted) + seniority from `formatted_experience_level` (raw postings) | not started |

## Evaluation
- Test set: **E14-E25**, relabelled under codebook R1-R20. To be written into `docs/task_extraction_eval_plan.md`.
- The eval25 score (F1 0.874) was measured against an AI-assisted single-pass reference, not independent human gold.

## Open notes
- **Budget:** the "$50 allowance" in Lochan's `docs/budget_decisions.md` (not copied to this branch) is **unconfirmed** until we
  have it in writing. The $25 stop in `scripts/spend_tracker.py` stays.
- **Ledger:** the 15 Nov Opus audit run (~$0.49) and the $3.37 estimate (`reports/api_cost_audit/` on Lochan's branch) are
  **not** in the ledger. That decision is pending with the team.
- **Not copied** (reference only, on Lochan's branch): the task → skill matching prototype (`task_skill_match_v3`), which
  stage h replaces.
- **Windows fixes** (2026-12-02; Lochan's freeze was probably made on a non-Windows machine):
  - `.gitattributes -text` for frozen files, so their hashes match on every OS.
  - `as_posix` path in `scripts/extract_tasks.py` `_rel()`.
  - `O_BINARY` ledger writes in `scripts/spend_tracker.py` `_append()`, so no CRLF rows on Windows.
  - Result: `verify-eval` passes on Windows.
