# Brief for Claude Code: 3-sector evaluation set (180 postings) and prompt testing

Date: 2026-11-15. Owner: Dhanush. Read this whole file before writing code.

> **Change of plan (2026-11-15, later; overrides Task 2 and hard rule 3 below).** The professor approved his
> Anthropic API key for the pipeline. **Production model is now Claude** (Haiku 5.5, Sonnet 5.5 or Opus 5.5),
> decided by the model comparison. The Qwen/Groq v8/v9 runs are abandoned (`data/eval/runs/ABANDONED_qwen/`, never
> compared). The Mistral recheck on 2026-12-01 is cancelled. The 2,000-posting batch stays on hold until step 4.
> - **Step 3 (prompt comparison):** v8 vs v9 on `claude-sonnet-5-5`, all 150 dev, identical settings, Batch API,
>   cached system prompt (`scripts/claude_batch_eval.py`). First block of 10 per prompt, then Dhanush's OK.
> - **Step 4 (model comparison):** the winning prompt on Haiku 5.5, Sonnet 5.5 (reuse) and Opus 5.5; review sheets
>   Haiku vs Sonnet and Opus vs Sonnet, violation table, cost per posting.
> - **Settings:** temperature cannot be set on these models (removed from SDK/API) and is recorded as "not
>   settable"; effort is set explicitly (same for every run); thinking = model default (adaptive).
> - **Spend:** `scripts/spend_tracker.py` → `data/eval/SPEND.md`; projected cost printed before every batch; stop at
>   $25 cumulative unless Dhanush says continue.
> - Unchanged: v8/v9 frozen, surprise set untouched, no LLM judges, Lightcast never read.

## 1. Context

Section B extracts skills from job postings with an LLM. The use case (HR job-description builder) starts
with three sectors: **AI/Data, IT, Legal**. The old prompts (v8, v8a) and gold set covered 8 sectors.
New files in this pack:

| File | What it is |
|---|---|
| `prompts/skill_extraction_v9.txt` | New extraction prompt for the 3 sectors. Same rule numbers and JSON fields as v8 (name, evidence, type) |
| `data/gold/LABELING_RULES_v5.md` | Labelling rules for the 3 sectors (A–F carried over, G rewritten, F5 = label everything, filter scope later) |
| `scripts/sample_gold_3sectors.py` | Sampler for the evaluation set. Tested only on synthetic data in the expected Kaggle layout |

There is no time to build a full new gold set. Instead:

| Set | Postings | Labelled? | Used for |
|---|---|---|---|
| **Development** | 150 (50 per sector) | No | Rerun after every prompt change: difference review + automatic rule checks |
| **Surprise** | 30 (10 per sector) | Yes, by Dhanush, under `data/gold/LABELING_RULES_v5.md` | One final scored run only |
| **Old gold, 3-sector dev subset** | existing | Already labelled (v4 rules) | Early accuracy (F1) check |

## 2. Hard rules (do not break these)

1. **Never use the surprise set for tuning.** No extraction run on it until Dhanush says "final run".
   Refuse a run that includes surprise postings unless an explicit flag (e.g. `--allow-surprise`) is given.
2. **Never use the old gold test split.** Only its dev split.
3. **Same model and settings for every prompt being compared** (model, temperature 0, JSON hint, typed
   flag). Record them in each run's output. Use whichever model the pipeline currently uses for production
   runs; if it is unavailable, ask Dhanush before switching.
4. **No LLM judges.** Differences between prompts are reviewed by Dhanush, not by another model.
5. **The Lightcast libraries are never read by any script here.** Not in the prompt, not in scoring.
6. **Do not modify** the existing gold files, `skill_extraction_v8*.txt`, or past run outputs.
7. Cache keys must include model + prompt + call settings + text (the 2026-10-30 fix). Check this still holds.

## 3. Tasks, in order

### Task 1 — Build the 180-posting set

Data: Kaggle "LinkedIn Job Postings (2023-2024)" by arshkon
(https://www.kaggle.com/datasets/arshkon/linkedin-job-postings). Dhanush downloads it locally.

1. Check the Kaggle files match what the sampler expects: `postings.csv` (job_id, title, company_name,
   description), `jobs/job_skills.csv` (job_id, skill_abr), `mappings/skills.csv`. If columns differ, adapt
   the sampler and say what you changed.
2. Exclude postings already in the existing gold set (any split), so old and new sets never overlap.
   The sampler's `--gold` option does this, but it also *reuses* gold postings. For this set we do **not**
   reuse: add a `--exclude` option that only removes the IDs, or filter before sampling.
3. Run:
   `python scripts/sample_gold_3sectors.py --data-dir data/raw/linkedin --exclude data/gold/gold_split.csv --per-sector 60 --dev 50 --spares 15 --seed 42 --out data/eval/eval_set_180.csv`
   In the output, `split = dev` → development (150), `test` → **surprise** (30), `spare` → replacements.
   Rename `test` to `surprise` in the saved file to avoid confusion with the old gold test split.
4. Write `data/eval/eval_set_180.csv` and a frozen copy `data/eval/surprise_30.csv` with a SHA-256 hash in
   `data/eval/FROZEN.txt` (date, seed, hash). Later runs check the hash.
5. Print and save a summary: postings per sector × split, per role group, description-length stats.
6. **Quick manual check by Dhanush:** list the 150 dev titles per sector so he can spot wrong-sector
   postings. A bad posting is replaced by the first spare of the same sector (and role group if possible),
   **before** any prompt is run. Log replacements in `data/eval/replacements.csv`.

Sector rules in the sampler: by job title, checked against LinkedIn job function when present
(LGL for Legal, IT for IT). IT excludes software-developer titles (IT scope = infrastructure, operations,
security, support). Role groups are balanced round-robin; one posting per company.

### Task 2 — Run v8 and v9 on the 150 development postings

Use the existing extraction script. Run both prompts on exactly the same 150 postings with the same
settings. Save outputs in the existing format, one folder per run, named with prompt version + model + date.
Report failures; compare only postings that succeeded in **both** runs (same-posting-set rule).

### Task 3 — Comparison tool (`compare_runs.py`)

Inputs: two run outputs (A, B) and the eval set. Outputs:

**(a) Difference-review sheet** `review_<A>_vs_<B>.xlsx`, one row per item extracted by only one prompt:
`sector, posting_id, title, item, type, evidence, found_in (A only / B only), verdict (blank), note (blank)`.
- Match items within a posting case-insensitively after trimming; also flag near-matches
  (same item in other words) in a separate `possible_same` column so Dhanush can mark them as equivalent.
- Add the sentence around the evidence phrase so he can judge without opening the posting.
- `verdict` options (data validation list): `correct`, `wrong`, `unsure`.
- Sort by sector, then posting.

**(b) Rule-violation report** `violations_<run>.csv` + a summary table for both runs, per sector:
| Check | How |
|---|---|
| Certification leaked | item matches a certification pattern: "certified", "certification", "certificate", "license"/"licence", plus a fixed list (CompTIA A+, Network+, Security+, CCNA, CCNP, CISSP, CISM, PMP, ITIL Foundation, Series 7/63/66, bar admission). Write this list in the script, not from any library |
| Trait leaked | item in a fixed trait list (attention to detail, self-starter, team player, detail-oriented, passionate, independent, adaptable, analytical, dependable) |
| Evidence not verbatim | evidence phrase not found in the posting (case-insensitive, whitespace-normalised) |
| Label too long | more than 4 words (report only; long law names can be valid) |
| Duplicate | same item twice in one posting |
| Empty posting | zero items extracted |
| Generic duty word | item in a fixed list (filing, answering phones, data entry, reset passwords, attend meetings) |

Counts per 100 postings, per sector, for each run, side by side.

**(c) After Dhanush fills the verdicts:** `score_review.py` reports, per sector and overall: items only in
A marked correct/wrong, items only in B marked correct/wrong, and a net change ("B adds X correct items and
Y wrong items compared with A"). Report counts with a bootstrap 95% interval over postings.

### Task 4 — Early accuracy check on the old gold

Filter the old gold **dev** split to postings whose sector is AI/Data, IT or Legal (sector from the gold
file; list the mapping you used). Run v8 and v9, score with the existing `evaluate.py` (strict and lenient
F1), paired bootstrap as before. Print the number of postings per sector; the sample is small, so report
it as a direction, not a result. Note misses caused by known rule changes (developer skills in IT postings,
company vs product names).

### Task 5 — Surprise-set labelling template

Create `data/eval/surprise_30_labelling.xlsx` for Dhanush: one row per posting with `posting_id, sector,
title, description, gold_skills (blank), library_check (blank), notes (blank)`. Freeze panes, wrap text,
wide description column. Include a second sheet with the condensed rules from `data/gold/LABELING_RULES_v5.md`
(what counts, what doesn't, rules A–F). Dhanush labels these **before** looking at any prompt output on them.
Then add a scoring path: `evaluate.py` on the surprise set, only with `--allow-surprise`.

## 4. What to report back to Dhanush after each task

- Task 1: the summary table, the title lists, any sampler changes.
- Task 2: run IDs, model and settings, failures.
- Task 3: the violation summary table and how many items are in the review sheet per sector.
- Task 4: F1 for v8 and v9 per sector with intervals and posting counts.
- Keep a `data/eval/LOG.md` with one line per run (date, prompt, model, settings, set, posting count).

## 5. Open decisions (ask Dhanush, do not decide)

1. F5 in the rules: developer skills in IT postings are extracted and filtered later. Confirm before the
   surprise set is labelled.
2. Which model for the comparison runs if the production model is unavailable.
