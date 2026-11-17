# Handoff for Lochan: Sprint 5 skill extraction (2026-11-17)

Full history: `data/eval/LOG.md` (every run, rule and decision, in order). Use the Python 3.11 full path
(`C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe`); `py` points to a venv without pandas.

## What is locked
- **Prompt v9a** (`prompts/skill_extraction_v9a.txt`; changes in `prompts/v9a_CHANGES.md`) + **claude-sonnet-5-5**.
- Settings: Anthropic Message Batches API, effort medium, cached system prompt, thinking default, strict JSON schema
  (skill / evidence / type). Temperature cannot be set on these models.
- Labelling rules: `data/gold/LABELING_RULES_v5.1.md` (G and the new v5.1 rows are PROPOSED until the team confirms).
- Do not edit v8 / v9 / v9a prompts, the gold files or past run outputs.

## Production batch (batch3s)
- 2,000 postings: IT 667, Legal 667, AI/Data 666, from the 3-sector pool, with eval180 and the old gold excluded.
  IDs: `data/batch/batch3s_2000_ids.csv` (in git). Text: `data/batch/batch3s_2000.csv` (local only, contacts masked;
  rebuild with `scripts/make_batch3s.py`).
- Driver: `scripts/run_batch3s.py` (4 chunks of 500). Progress: `data/batch/batch3s_status.md`; the last line is
  DONE or STOPPED. Cost rule: each chunk must cost ≤ $0.00676 per posting, and cumulative spend must stay under $25.
- Outputs: `data/batch/runs/batch3s_v9a_claude-sonnet-5-5_<date>/` → `typed_*.csv` (one row per skill, with type),
  `statements_*.csv`, `extraction_postings_*.csv` (status per posting), `batches.json` (batch IDs), `run.json` (settings).
  Raw responses are cached in `cache/anthropic/` (never change the cache-key formula).

## Spend
- `data/eval/SPEND.md` (rebuild: `python scripts/spend_tracker.py`); per-response ledger in `data/eval/spend_ledger.csv`.
- Hard stop: $25 cumulative, on the professor's key. The key lives only in `%USERPROFILE%\secrets\taxonomy.env`
  (never in the repo; never print or commit it).

## If a batch fails or stops
1. Check: `python scripts/claude_batch_eval.py status <ARGS>`, where
   `<ARGS>` = `--prompt v9a --model claude-sonnet-5-5 --postings data/batch/batch3s_2000.csv --tag batch3s`.
2. Collect what has ended: `python scripts/claude_batch_eval.py collect <ARGS>`. Failed postings are listed in
   `batches.json` (`failed`) and are not cached.
3. Resume: run `python scripts/run_batch3s.py` again. It skips cached postings, waits for pending batches and
   resubmits only what is missing. If it STOPPED on the cost rule, ask Dhanush before rerunning.

## Open task: surprise set (final check)
- 30 postings (`data/eval/surprise_30.csv`, frozen: `python scripts/eval_set_report.py --check`). **Humans label only**,
  with no AI tools, no model output and no LLM suggestions. Workbooks (local only, not in git):
  `data/eval/surprise_labelling_Dhanush.xlsx`, `_Priyanka.xlsx`, `_Lochan.xlsx` (10 each, 3–4 per sector; sheet
  "Rules" = rules v5.1 + v9a decisions). Fill `gold_skills` (`;`-separated); write `-` for a posting with no skills.
- Then **one** final run of v9a + Sonnet on the 30 postings, only when Dhanush says "final run". Scoring is built:
  `python src/evaluate.py --allow-surprise --run <run folder>` (strict, lenient, strict+alias; per sector; miss/extra
  lists). It refuses blank labels and unfinished postings. Still to build: an `--allow-surprise` option in
  `scripts/claude_batch_eval.py` (it refuses surprise IDs today). Never tune anything on the surprise set.
