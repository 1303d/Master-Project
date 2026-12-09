# Supabase: what is there, how it is loaded, how to check it

For: the team (who reads or resets Supabase) and whoever maintains the backend. Free: no paid calls.
Since 2026-12-06 the demo API runs on Supabase by default (`DB_BACKEND=supabase`); SQLite stays as the fallback
(`DB_BACKEND=sqlite`, same code paths). Runbook: `docs/demo_runbook.md`. Teammates test on SQLite (docs/RUNNING.md).

## Schemas

| Schema | What | Written by | Rows |
|---|---|---|---|
| `serving` | The read-side release the API serves: the 15 tables of `app/repository.py` `TABLES` (same columns and types as `data/serving/serving_v1.sqlite`, plus a hidden `_ord` row-order column) and `release` (taxonomy version, sha256 of the SQLite file, load time). Read once at API start into memory. | `scripts/load_supabase.py --serving [--replace]` | 371,823 in the 15 tables |
| `app_state` | The app's live state (users, requisitions, consent, sample people, ...): the frozen migrations in `sql/migrations` (FROZEN.json hash check), timestamps as `timestamptz`, then the fictional sample seed. | `scripts/load_supabase.py --app-state --confirm-shared` or `scripts/reset_demo.py --confirm-shared` | 425 after a reset |
| `public` | Empty since 2026-12-06 (the old Section B v2 tables were dropped, see below). | - | 0 |

Supabase's own schemas (`auth`, `storage`, ...) are untouched.

## Security

- Every table in `serving` and `app_state` has row-level security on and **no policies**. The roles `anon` and
  `authenticated` have no rights on the schemas or tables. Only the server-side connection (`SUPABASE_DB_URL`, the
  session pooler) reads and writes.
- Neither schema is exposed to the REST API: an anon-key REST read gets 406 "Invalid schema"; SQL as `anon` or
  `authenticated` gets "permission denied" (checked 2026-12-06).
- The browser never talks to Supabase; only the API does. The API loads only `SUPABASE_DB_URL` from the secrets file
  (`src/env_file.py`, `only=`), never an LLM key. Docker gets the DB URL through
  `%USERPROFILE%\secrets\taxonomy_app.env` (written by `scripts/make_app_env.py`, that one value only).
- The Supabase GitHub integration applies only a `supabase/migrations` folder. The repo has none, and its
  "Deploy to production" and "Automatic branching" toggles are off. Our route: `scripts/load_supabase.py`.

## Load and check

```powershell
python scripts/load_supabase.py --serving --replace          # new release: drop and reload schema serving (~70 s)
python scripts/load_supabase.py --app-state --confirm-shared # migrations + sample seed (= a reset of the shared state)
python scripts/load_supabase.py --verify                     # counts + checksums vs SQLite, RLS stats
```

`--verify` writes `reports/integration/supabase_load.json` (numbers only). Result on 2026-12-06:
- `serving`: all 15 tables have the same row count and the same checksum (values, column types, row order, as the
  API builds its frames) as `serving_v1.sqlite`; the stored sha256 matches the SQLite file.
- `app_state`: row counts and content checksums equal a fresh SQLite seed (14 tables).
- RLS on 30 of 30 tables, 0 policies.

Tests on both backends: `python -m pytest -q` (SQLite, the default for tests) and
`$env:DB_BACKEND = "supabase"; python -m pytest -q` (each test store gets its own throwaway schema `t_<hash>`,
dropped at the end; the shared `app_state` is never touched). `tests/test_backends_same_transcript.py` runs the
demo story on both backends and checks the same 45-step transcript.

## The 2026-12-06 clean-up (old Section B data)

Before: `public` held the Sprint 4 v2 run (9 tables, 5 views, from `scripts/load_supabase_v2.py`) and `archive_v1`
the Sprint 1-4 v1 data (20 tables, 3 views, 2 sequences; it included full posting text). Nothing belonged to another
team (checked: writers, reviewers and sources were all Section B).

1. Backup: `python scripts/backup_supabase.py` → `data/supabase_backup_2026-12-06/` (gitignored, local only:
   `full.dump` pg_dump of both schemas, `schema_all.sql`, one CSV per table, `counts.json`). 29 tables, 249,040
   rows; live counts = dump restored into a fresh Postgres = CSV, for every table.
2. Dropped: the schema `archive_v1` (all of it) and, in `public`, the tables entity_resolution, hierarchy, postings,
   reference_links, skill_relations, skill_statements, skills, topic_membership, topics and the views
   v_related_suggestions, v_role_skill_frequency, v_skill_evidence, v_title_to_role, v_vendor_families.
3. Restore if ever needed: `pg_restore` of `full.dump` into a database with the `vector` extension.

Note: `scripts/load_supabase_v2.py` (the old README "Quick start", removed 2026-12-09) still writes the old v2 tables to `public`; run it only
with `--dry-run`.
