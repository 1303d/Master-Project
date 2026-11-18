# Skill Taxonomy (Section B)

Taxonomy of Work capstone (Northeastern × Workhuman). Section B builds the **skill** taxonomy from job postings:
extract → resolve → cluster → name → hierarchy → link to references; Section A builds the task taxonomy.
End goal (brief): *given a business initiative, return the tasks and skills it needs, with supporting postings.*

**Status (2026-11-18):** Sprint 3–4 closed. Final layout = concept hierarchy + Tools branch + Cross-sector flag on
10,954 entity-resolved skills from 2,000 postings (AI/Data, IT, Legal). Working state and next steps:
[docs/HANDOFF.md](docs/HANDOFF.md). Every rule and number: [data/eval/LOG.md](data/eval/LOG.md).
Sprint 1–4 v1 code, prompts and reports are archived in [old/](old/) (same structure; not maintained).

## Setup (Windows)
1. Python 3.11: `C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe` (`py` may point to a venv
   without pandas). `python -m pip install -r requirements.txt`.
2. Keys: copy `.env.example` to `%USERPROFILE%\secrets\taxonomy.env` (outside the repo; path in `src/env_file.py`,
   override with `TAXONOMY_ENV_FILE`). Never commit it. Paid calls go through the Batch API and are cached in `cache/`;
   spend is logged in `data/eval/spend_ledger.csv` ($25 stop).
3. Data: `python src/download_data.py`, `python src/clean_postings.py`, `python src/download_reference.py`.
   Run outputs live in `data/processed/` (gitignored, shared via Drive).

## Pipeline (in order)
| step | code | output |
|---|---|---|
| Extraction eval (180 postings, prompt v8 → v9 → v9a) | `scripts/run_eval180.py`, `scripts/claude_batch_eval.py`, `scripts/score_review.py`, `src/evaluate.py` | `reports/eval180/` |
| Production extraction (batch3s, 2,000 postings; v9a + claude-sonnet-5-5) | `scripts/make_batch3s.py`, `scripts/run_batch3s.py`, `scripts/batch_status.py` | `data/batch/runs/…` |
| Skill prep + aliases (R1–R4) | `src/prepare_skills.py`, `src/normalize_aliases.py` | `<run>/canonical*/` |
| Entity resolution (11,839 → 10,954) | `scripts/entity_resolution.py` | `<run>/canonical_er/` |
| Embed + cluster + stability (bge-small, UMAP, HDBSCAN) | `src/embed_skills.py`, `src/cluster_skills.py`, `src/cluster_stability.py` | `canonical_er/clusters/` |
| Cross-sector library (library-3s) | `src/build_library.py` | `canonical_er/library_3s*/` |
| Reference linking (ESCO, O\*NET, Lightcast names) | `src/link_reference.py` | `skill_links*.csv` |
| Naming + Ward hierarchy | `scripts/sprint4_3s.py` | `<run>/sprint4_er*/`, `reports/sprint4_3s*/` |
| Comparison of rebuilds (A / B / C) | `scripts/final_compare.py` | `reports/sprint34_final/` |
| Tool layer (vendor families, reference categories) | `scripts/tool_layer.py`, `scripts/tool_layer_v2.py`, `scripts/product_of_llm.py` | `<run>/sprint4_er_final/` (**final layout**) |
| Skill relations (plan + dry run) | `scripts/skill_relations.py` | `<run>/relations_draft/` |
| Task side (O\*NET) + noise display | `scripts/task_side.py` | `<run>/tasks/`, `noise_display.csv` |
| Initiative → tasks → skills | `scripts/task_map.py`, `scripts/query_initiative.py`, `scripts/score_initiatives.py`, `scripts/direct_path.py` | `reports/initiatives/` |
| Intrusion test (human check) | `src/intrusion_test.py` | `reports/intrusion_final/` |

`<run>` = `data/processed/sprint3_batch3s_2026-11-18/` (pointer: `FINAL_RUN.json`). Data model:
[docs/data_model.md](docs/data_model.md).

## Tests
`python -m pytest -q tests old/tests` (old/tests = archived Sprint 1–4 checks; the old-gold-split test is skipped by rule).

## Rules that always apply
Raw statements are never overwritten; stable `canonical_skill_id`; never use the old gold test split or the
surprise set for tuning; log rules in LOG.md before running; Lightcast names stay out of public outputs; posting
text and contact details stay local.
