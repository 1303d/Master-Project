# Task extraction evaluation plan: eval_25 (prepared 2026-11-29, nothing scored yet)

Status: **prepared offline only.** No labels exist yet, no model output exists for these 25 postings, and no
accuracy has been calculated. Nothing in this document is a measured result.

## 1. Evaluation set
- `data/task_extraction/eval_25.csv` + `eval_25_manifest.json` (posting IDs and text hashes only, no text).
- Derived from the frozen 30-posting pilot (`pilot_30.csv`, sha256 `9f6dc60d…`; its manifest is unchanged)
  minus the 5 postings of the live smoke test (`select_limit(pilot, 5)`: li_3904983008, li_3903453780,
  li_3905299156, li_3891276702, li_3899516744). The smoke postings were inspected during gate development, so they
  are **excluded** from evaluation.
- Sector balance: **AI/Data 8, IT 8, Legal 9**. Role groups: every pilot role group is present (IT management /
  DBA and cloud / devops have 1 posting each; the rest 2–3).
- Check at any time: `python scripts/extract_tasks.py verify-eval` (set file, pilot manifest, every text hash,
  no overlap with the smoke postings, frozen config).

## 2. Frozen system under test
Recorded in `eval_25_manifest.json` → `frozen_config`; `run --set eval25 --live` stops if any value differs.

| Item | Value |
|---|---|
| Prompt | `prompts/task_extraction_v2.txt`, sha256 `ccc35656…` |
| Output schema | v2 (task, evidence, section, responsibility), sha256 `1860cfec…` |
| Gate (post-processing) | `gate_v2.2`, `src/task_extraction.py` sha256 `b8c2237e…` |
| Model / settings | claude-sonnet-5-5, effort medium, max_tokens 16000, Message Batches, strict JSON schema, thinking = model default |

Not hashed: the CLI / assembly code (`scripts/extract_tasks.py`) and the batch runner. They do not change model
inputs or gate decisions, but a change there should be noted in the results.

**No further prompt or gate changes on this set.** If anything is tuned after seeing these labels or outputs,
eval_25 becomes a development set and a fresh test set is needed for any claim.

## 3. Blind labelling
- Workbook: `data/eval/task_gold/task_gold_25_eval_v2_blank.xlsx` (local only, gitignored: holds posting text).
  Built by `label-sheets --set eval25`; it never overwrites an existing file.
- Contents: `how_to` (blind rule, completion rule, v2 labelling rules incl. assist wording and responsibility),
  `index` (status and filled-row count per posting, by formula), one sheet per posting `E01–E25` in a fixed
  shuffled order (sectors mixed). Each sheet: posting text, 60 rows of
  `task | evidence (verbatim) | section | responsibility | unsure | notes`, dropdowns for section /
  responsibility / unsure.
- **Completion field** `annotation_status` (cell B3, starts as `not_started`):
  `not_started` / `in_progress` = not labelled (excluded from scoring), `complete_with_tasks`,
  `complete_no_tasks`. An empty sheet is never read as "no tasks". `check-labels` reports contradictions
  (rows filled but `complete_no_tasks`; `complete_with_tasks` with no rows) and non-verbatim evidence.
- Labellers must not see any model output for these postings until their labels are locked. Recommended: two
  labellers label all 25 independently (needed for the agreement ceiling, §5.4); disagreements adjudicated into
  one gold set, with both original files kept.

## 4. Procedure (order matters)
1. Each labeller fills a copy of the blank workbook; run `check-labels` until it reports no problems and every
   sheet is `complete_with_tasks` or `complete_no_tasks`.
2. **Lock**: copy each finished file to `data/eval/task_gold/locked/` and record its sha256 (and the date) in a
   label manifest **before** any model output for eval_25 is generated or viewed by labellers.
3. Adjudication (if two labellers): a third person resolves differences; the adjudicated file is locked the same
   way. Adjudication happens before seeing model output.
4. `verify-eval`, then separate approval for cost and run cap (§7), then `run --set eval25 --live` and
   `collect --live`.
5. Score with the method below, using the thresholds fixed here. Report deviations from this plan explicitly.

## 5. Proposed scoring (one-to-one; not implemented yet)

### 5.1 Matching
For each posting, gold tasks G (from a completed sheet) and model tasks M. A pair (m, g) is **compatible** when
- evidence: strict = the character spans overlap; lenient = both spans lie in the same sentence
  (`sentence_span`), and
- task text: content-stem F1 (the existing `content_stems`, stop words removed) ≥ 0.5 strict / ≥ 0.3 lenient.

Pair weight = stem F1 (tie-break: span overlap). One-to-one assignment by maximum total weight over compatible
pairs (Hungarian, `scipy.optimize.linear_sum_assignment`). Each gold and each model task is used at most once.
Thresholds are fixed now, before labels exist. A sample of matched and unmatched pairs is checked by hand and
reported (matcher sanity check, not re-tuning).

### 5.2 Extraction quality (separate from review flags)
Three model views, scored separately:
- **raw**: every model item with a schema-valid shape (rejected rows count as model output),
- **kept**: accepted + review,
- **accepted only**: what would pass without a human.

Per view: TP = matched pairs; precision = TP / |M|; recall = TP / |G|; F1. Micro over all postings (main),
macro over postings, and per sector. No-task postings reported as a 2×2 table (gold no-task × model no-task)
rather than folded into F1.

Diagnostics outside F1 (so one-to-one stays strict but splitting errors are visible):
- **over-merge**: a matched model task is also compatible with another, unmatched gold task (it needed splitting),
- **over-split**: a gold task is compatible with 2+ model tasks (one matched, the rest unmatched),
- **responsibility** on matched pairs: agreement and confusion matrix (perform / assist / lead),
- **section** on matched pairs (secondary).

### 5.3 Review-flag quality (separate question: did review catch the problems?)
On kept model rows, define a row as **problematic** if it is unmatched (false positive), an over-merge, or its
responsibility disagrees with the matched gold task. Then, with "review" as the prediction:
- review precision = problematic / reviewed,
- review recall = reviewed / problematic,
- **accepted-error rate** = problematic / accepted (the number that matters for auto-acceptance),
- per flag: `qualification_evidence` against unmatched rows; `coordinated_*` and `activity_in_clause` against
  over-merge; `responsibility_*` / `assist_wording_dropped` against responsibility disagreement; evidence /
  support flags against unmatched rows.

Fewer review rows is not evidence of better accuracy; only these label-based numbers are.

### 5.4 Agreement ceiling and uncertainty
- Two labellers: score labeller A vs labeller B with the same matcher (inter-annotator F1 and responsibility
  agreement). Model scores are read against this ceiling; model vs each labeller is also reported.
- 25 postings is small: 95% bootstrap intervals over postings (fixed seed, 10,000 resamples) for every headline
  number. Differences inside the interval are not called improvements.

## 6. What this set cannot tell us
- The smoke findings (vague tasks accepted, missed duties, zero-task requirement-only postings) are expectations
  to check, not results.
- One posting each for IT management / DBA and cloud / devops: no per-role-group conclusions.

## 7. Cost and run cap for the later live run (not approved, not run)
- Worst case for the 25 (input at the 5-minute cache-write rate, 16,000 output tokens each, batch 50 %, prices
  from `spend_tracker.PRICES`, checked 2026-11-15): **$2.0706** ($2.00 of it output; max $0.0842 per posting).
- Run cap: the run folder `tasks_v2_claude-sonnet-5-5_pilot30` has spent $0.038094 (smoke), so a full submission
  makes the run total $2.1087, **above the current $0.50 cap**. The run cap must be raised explicitly for this
  run (or the run split under the cap), with approval.
- Budget: $21.052789 spent + $2.0706 = $23.1233 of $25 in the worst case.
- For orientation only: the smoke run cost $0.0076 per posting on average; ×25 ≈ $0.19. This is an observation
  from 5 postings, not a bound.

## 8. Update 2026-12-02 (Dhanush): codebook R1-R20, tuning / test split

The sections above are Lochan's original plan, kept unchanged. This section replaces them where they differ.

- **Codebook:** `docs/task_codebook_R1_R20.md` is frozen as of 2026-12-02. It is used for both gold labelling and the
  extractor prompt. Any change needs a new version, with date and reason.
- **E01-E13 = TUNING set.** The codebook rules were written from errors in these postings, so they cannot serve as a test.
- **E14-E25 = TEST set.** These are relabelled under R1-R20 and scored once, at the end. Nothing is tuned on them.
- **Lochan's eval25 F1 (0.874)** is an internal result: single-pass gold under a different rulebook. It must not be
  reported as a final score.
- **Task → skill matching needs its own test postings.** 12 of the 25 were used as its development pilot:
  E03 E04 E05 E13 E14 E16 E17 E19 E20 E21 E23 E24. That includes 8 of the 12 extraction test postings
  (E14 E16 E17 E19 E20 E21 E23 E24). This is fine for extraction scoring, but those postings cannot test matching.
- **Scorer matching:** evidence overlap + main verb, not exact task text. This is a **required change**: the current
  `task_scoring_v2` (`src/task_scoring.py`) matches on evidence overlap + content-stem F1 of the task text. The new
  rule needs a new scorer version, frozen before the test set is scored.

## 9. Update 2026-12-03 (Dhanush): the task TEST set is E14-E25 only

- `data/eval/FROZEN.txt` forbids extraction runs on the 30 surprise postings. So the task TEST set is **E14-E25 only
  (12 postings)**. It is scored once, with scorer v3 `--test-run`, after their R1-R20 labels exist.
- The S01-S30 sheets in `data/eval/task_gold/task_gold_TEST_blank.xlsx` (the surprise postings) are **not labelled and
  not used**.
- The E14-E25 outputs of the full run (frozen config `data/task_extraction/extraction_v3_1_manifest.json`) are sealed
  under `data/quarantine/` (`src/task_quarantine.py`) and opened only for that one scoring.
