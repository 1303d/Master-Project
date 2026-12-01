# Teammate handoff — task extraction evaluation + task-to-skill matching (2026-11-30)

Branch `feature/task-extraction-validation` (never merge to `main` without the owner). Private inputs come in a separate
ZIP (PRIVATE TEAM ONLY, shared by Lochan; see the end). Budget/decision record: `docs/budget_decisions.md`.

## 1. Extraction evaluation — DONE (frozen, scored once)
- Set: frozen eval_25 (25 postings: AI/Data 8, IT 8, Legal 9; smoke postings excluded). Model claude-sonnet-5-5,
  prompt `task_extraction_v2`, gate `gate_v2.2`, run folder `data/batch/runs/tasks_v2_claude-sonnet-5-5_eval25/`
  (own run folder + ledger id `task_extraction_v2_eval25`; smoke outputs untouched). 25/25 responses valid, 0
  truncated, 308 tasks (203 accepted, 105 review). Actual cost $0.145.
- Reference: `data/eval/task_gold/locked/task_gold_eval25_reference_v1.xlsx` — **human-authored task lists with
  AI-assisted revisions approved in bulk** (owner-confirmed; individual authors not recorded; not an independent
  row-by-row review; single annotation pass → no agreement ceiling). 305 tasks, E09 zero-task, 14 unsure rows.
- Scorer `task_scoring_v2` (`src/task_scoring.py`, `scripts/score_tasks.py`, rules `docs/task_scoring_rules_v2.md`,
  frozen in `data/task_extraction/eval25_execution_manifest_v2.json`).
- **Headline (primary, kept, strict): P 0.868, R 0.880, F1 0.874 [95 % CI 0.840–0.904]** = agreement with the
  AI-assisted reference, not independent human-gold accuracy. Sensitivity (unsure included) F1 0.878; accepted-only
  F1 0.683 (recall 0.57). E09: model also zero tasks. 13/14 unsure rows matched one-to-one (neutral).
- Known limits: ~2 false matches (E16 B11 via certain-first, E06 B14 via object-list stem overlap); `over_split`
  diagnostic overstates (counts compatibility, not extra predictions); granularity conventions differ between the
  reference (some bulk-approved merges) and prompt rule 4; prompt lacks catch-all and summary-duplicate rules.

## 2. Task-to-skill matching prototype — v3, NOT RUN
- Code `src/task_skill_match.py`, `scripts/match_task_skills.py`, prompt `prompts/task_skill_match_v2.txt`
  (v1 kept), plan `docs/task_skill_match_plan.md`, tests `tests/test_task_skill_match.py`.
- Our tasks (eval25 run) → our canonical skills (10,954, `canonical_er`); Section A / O\*NET maps not used.
- Config: candidate cap **30**, proximity slots 8, chunk 8 tasks → 28 requests; explicit generic stop list only;
  contextual ambiguity cues; tools must be explicit; zero matches allowed; nothing dropped.
- Pilot dry run `data/batch/task_skill/pilot12_dryrun_v3_cap30/` (12 postings, 187 tasks): proposed
  **max_tokens 8,000**, worst case **$1.306**, estimate ≈ $0.64, **run cap $1.40**.
- Blind coverage review prepared (no model output): fill
  `data/batch/task_skill/pilot12_dryrun_v3_cap30/coverage_review_blind_REVIEWER_COPY.xlsx` (82 tasks, 2,137 rows,
  guide `coverage_review_README.md`); the blank is frozen (sha256 `225a4210…`).

## 3. Next commands (macOS: `.venv/bin/python`; Windows: `py`)
```
python -m pytest -q tests                                   # expect 200 passed
python scripts/extract_tasks.py verify-eval                 # frozen config OK
# coverage review: fill the REVIEWER_COPY workbook, then lock it (copy + sha256) before any model run
# ONLY after owner approval of the paid pilot:
python scripts/match_task_skills.py run --from data/batch/task_skill/pilot12_dryrun_v3_cap30 --live --max-tokens 8000 --max-usd 1.40
python scripts/match_task_skills.py collect --from data/batch/task_skill/pilot12_dryrun_v3_cap30 --live --max-tokens 8000
```

## 4. Pending decisions (owner)
1. Approve the paid pilot (cap 30, max_tokens 8,000, `--max-usd 1.40`).
2. "Work" lexical trigger: the stop list covers concept skills only; "Work" is typed as a tool and still triggers.
3. 43 same-sentence candidates (mostly E16 run-on paragraph) still not sent at cap 30: accept or split long sentences.
4. Who does the blind coverage review (≈ 7 h).
5. $50 additional allowance: authorized, **not applied** (baseline of the earlier $10 allowance unknown). The
   **$25 cumulative stop stays** (`spend_tracker.BUDGET = 25.0`).

## 5. State at handoff
- Tests: **200 passed** (full suite, offline). `verify-eval`: OK.
- Ledger (`data/eval/spend_ledger.csv`, tracked): **$21.197822** cumulative, **$0.00** pending; no task-skill spend.

## 6. Required local inputs (gitignored; in the private ZIP; sha256)
| path | sha256 |
|---|---|
| `data/batch/batch3s_2000.csv` | `c8712fa5af769a39a23de638519f8ebd71274e0e10ba49ca5c4dad98e7ccb828` |
| `data/eval/task_gold/locked/task_gold_eval25_reference_v1.xlsx` | `d935d654d0e50c67afe07b839660585abee237d885a6b28c9ffbcaf56bdd2861` |
| `data/eval/task_gold/locked/label_manifest_reference_v1.json` | `a416e1ccce989ed551fa176ab32fd34a164981362765afbb547c861fded09dd5` |
| `data/batch/runs/tasks_v2_claude-sonnet-5-5_eval25/task_statements.csv` | `7b96b07e119252da546269532376f88fa91125d848fbfa98a51b1596fe7b1728` |
| `data/eval/task_scoring/task_scoring_v2_tasks_v2_claude-sonnet-5-5_eval25/results.json` | `c57d7c3fdb6b7ba08bb4b8873a1b57be6c8d532744710a664c367ca099337ee2` |
| `data/processed/sprint3_batch3s_2026-11-18/canonical_er/unique_skills.csv` | `f36318c1f8c761c5e552655a5c32735c90b8daf98a4dbeda331c398e020389b6` |
| `data/processed/sprint3_batch3s_2026-11-18/canonical_er/entity_resolution.csv` | `d99fff96c3eed6c89a40ae531b9114d5e1dd80528b7905374f2ff50dc14d9395` |
| `data/processed/sprint3_batch3s_2026-11-18/canonical_er/embeddings/vectors.npy` | `444279f0985f01b28ac1aca2fae08c9fb6838fc6c23207ef072d0ca03c094361` |
| `data/processed/sprint3_batch3s_2026-11-18/canonical_er/embeddings/skill_index.csv` | `fa6af7c348ef090a27291c711c64ea29df872abe6845280d3f72dc23f6901dec` |
| `data/processed/sprint3_batch3s_2026-11-18/sprint4_er_final/skill_membership.csv` | `2dc87241216eda6bcf96f93d7378334ae0a80936606257d01b39a0fcd0c840ef` |
| `data/processed/sprint3_batch3s_2026-11-18/sprint4_er_final/noise_display.csv` | `9c6aeb471b0ddadf4b076c25d350a04bd202b40727f985f2cc9848637eb59ed1` |
| `data/processed/sprint3_batch3s_2026-11-18/prepared_mentions.csv` | `ea17ca0ee363ab3e90d04ee58ba5d4eccadf834d3999545eb278dda86a57dc98` |
| `data/batch/runs/batch3s_v9a_claude-sonnet-5-5_2026-11-17/typed_claude-sonnet-5-5_batch3s_v9a.csv` | `0f8d3ed9b5fa3f95e6e24e574fe6168d6bc7cd6aed89769a3ed8ecd330e3ba7b` |
| `data/batch/task_skill/pilot12_dryrun_v3_cap30/payloads.jsonl` | `3665d42c9181d76d4e3146235093cb5ac208b644aa5ccfd0edc459307b92597b` |
| `data/batch/task_skill/pilot12_dryrun_v3_cap30/coverage_review_blind.xlsx` | `225a4210e7d733d6f1681b952265ba870a5fa2d736fa93fecb4f73201094d01f` |

Plus (in the ZIP, all hashed in its `SHA256SUMS.txt`): eval25 + smoke run folders, the read-only smoke snapshot,
the rest of the v3_cap30 dry run, the archived v1/v2 matching code, `PROVENANCE.md`, `BUDGET_CHANGES.md`.
Also needed: embedding model `BAAI/bge-small-en-v1.5` rev `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` (HF cache) and,
for paid runs only, your own copy of the secrets file `~/secrets/taxonomy.env` (path in `src/env_file.py`).

## 7. Private — not in Git, not in the ZIP
Secrets file / API keys; `.venv`; API response caches (`cache/`) and raw model answers; posting-text files and label /
review workbooks other than those in the ZIP; Lightcast reference workbooks `sprint-5/*.xlsx` (Lightcast labels must
never appear in commits, reports or shared outputs); earlier dry runs v1/v2/cap20 and the label-preparation folders
(local only).
