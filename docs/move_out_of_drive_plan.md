# Plan: move the repo out of Google Drive (not done yet)

**Why:** `C:\master` is a Google Drive sync root. Drive wrote 204 `desktop.ini` files into `.git` (bad refs,
`git fsck` errors; cleaned 2026-11-18), and it can do it again. Syncing large runs (`data/raw` 591 MB, `data/processed`
280 MB) and the cache while scripts write to them also risks half-synced files. Drive sync for the folder is paused
and stays paused until this move is done.

**Target:** `C:\dev\master` (outside every Drive / OneDrive folder). Drive keeps only a **share folder** for files the
team needs (run outputs that are gitignored), copied there on purpose, not synced live.

## What has to move
| part | size | how |
|---|---|---|
| git repo (code, docs, reports, small data) | small | fresh `git clone` from GitHub (`1303d/Master-Project`) |
| `data/raw/` (Kaggle) | 591 MB | copy, or re-download with `src/download_data.py` |
| `data/processed/` (runs, incl. the final run) | 280 MB | copy (not reproducible for free: LLM outputs) |
| `data/batch/runs/` (batch3s extraction) | 11 MB | copy (paid output) |
| `data/reference/` (ESCO, O\*NET, onet_tasks) | 61 MB | copy, or `src/download_reference.py` |
| `cache/` (LLM / API cache) | 43 MB | copy (keeps re-runs free; never change the key formula) |
| `sprint-5/` (Lightcast libraries, private) | < 1 MB | copy; stays gitignored |
| `data/gold/labelling/`, `reports/intrusion_final/key.*` | small | copy (gitignored on purpose) |
| secrets | — | already outside: `%USERPROFILE%\secrets\taxonomy.env`; nothing to move |

## Steps
1. Check the old folder is clean: `git status` (commit or stash everything), `git push`, `git fsck` = clean.
2. `git clone https://github.com/1303d/Master-Project.git C:\dev\master`.
3. Copy the gitignored folders above with
   `robocopy C:\master\data C:\dev\master\data /E /XF desktop.ini /XD .git` (and the same for `cache`, `sprint-5`,
   `data/gold/labelling`, `reports/intrusion_final`). Never copy `.git` or `desktop.ini`.
4. Fix the 2 hard-coded paths: `cd /d C:\master` in `scripts/eval180_runs.cmd` and `scripts/mistral_batch.cmd`
   (→ `cd /d %~dp0..`), plus the comment lines. Update the `C:\master` mentions in `CLAUDE.md`, `docs/HANDOFF.md`
   and `src/env_file.py` (comment only). Python code uses paths relative to the repo, so it needs no change.
5. Check in the new folder: `python -m pytest -q tests old/tests` (expect 51 passed, 1 skipped),
   `python scripts/load_supabase_v2.py --dry-run` (expect the same row counts), `git fsck`.
6. Point VS Code / Claude Code at `C:\dev\master`. Note: Claude Code's project memory is per folder
   (`~\.claude\projects\c--master\memory\`); copy it to the new project's memory folder.
7. Keep `C:\master` read-only for one week as a fallback, then remove it from Drive (do not delete the Drive copy
   until the team has the share folder).
8. Create the Drive share folder (e.g. `Drive\taxonomy_share\`) and copy the final run outputs the team needs into
   it on purpose; never run scripts inside it.

## Rollback
If anything fails in step 5, keep working in `C:\master` (nothing there was changed except the git push in step 1)
and fix the new folder before switching.
