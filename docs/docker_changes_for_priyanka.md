# Docker: what changed in your PR #1 setup, and why (branch `docker-demo`)

For: Priyanka, to review. Your PR #1 (`docker-setup` @ `6688aab`, built on `main` @ `647517c`) was merged into
`docker-demo` (from `feature/integration`) with no conflicts. Your branch and `main` were not touched. Goal: the
Friday demo API runs on any machine with Docker, offline, with no paid calls.

## What stays as you built it

- `python:3.11-slim`, CPU-only torch first, `requirements.txt` before the code (layer caching), `PIP_NO_CACHE_DIR=1`.
- Your image is still the default: `docker build -t taxonomy .` then `docker run --rm taxonomy` runs the tests. It is
  the last stage, `pipeline`, with your empty `/secrets/taxonomy.env` placeholder (mount the real file read-only).

## What changed

| change | why |
|---|---|
| `Dockerfile` split into stages: `base` (your pip steps), `demo`, `pipeline` (your image) | One file, two uses. `demo` adds what the API needs and nothing the pipeline needs. |
| `demo`: downloads `BAAI/bge-small-en-v1.5` at the pinned revision (read from `src/task_taxonomy/embed.py`) at build time, then sets `HF_HUB_OFFLINE=1` | The running demo needs no network. Checked: `/tasks/match` answers with `--network none`. |
| `demo`: entrypoint `scripts/docker_entrypoint.sh` | Checks the serving DB, sets the session secret, runs the app-state migrations and the sample seed, starts uvicorn on 0.0.0.0:8000. With arguments it runs them instead (tests). |
| `docker-compose.yml` (new) | One command to start; port `127.0.0.1:8000` only (not the venue Wi-Fi); a **named volume** `app_state` at `/state` for the app-state SQLite and the session secret, so both survive a restart. |
| Serving DB **mounted read-only** (`./data/serving`), never in the image | It holds masked evidence quotes and task wordings from postings. The repo rule is: no posting text in git or images. |
| `APP_SESSION_SECRET`, `CORS_ORIGINS`, `API_PORT` come from the environment (shell or a local `.env` next to the compose file) | Nothing is baked in. Without `APP_SESSION_SECRET`, the entrypoint creates one once on the volume (`scripts/session_secret.py`), so sign-ins survive `docker compose restart`. |
| `.dockerignore` is now an **allowlist** (only `app/ src/ scripts/ config/ sql/ prompts/ tests/ old/src/ docs/api/`, `requirements.txt`, `pytest.ini`) | A blocklist misses new local folders (`data/serving`, `data/app_state` with the secret, `data/gold`, `data/eval`, `exports/`, teammates' copies). Checked: every file in the image is a git-tracked file. |
| `sed` strips CR from the entrypoint in the image | A Windows clone (`core.autocrlf=true`) checks the script out with CRLF; `sh` would fail on it. |
| `config/docker_constraints.txt` (pip `-c`): pandas 2.2.3, numpy 2.2.6 | Unpinned, the image got pandas 3.1.2; two pipeline tests failed with it (string dtype change). The pins are the versions the suite passes with on Windows. `requirements.txt` is unchanged. |
| `scripts/demo_flow.py --url` (small addition) | Runs the demo story over HTTP against the container and compares it with the committed transcript. |

Not changed: API behaviour, serving DB contents, display rules, thresholds, `requirements.txt`.

## Checks (2026-12-06)

- Image `taxonomy-demo`: 3.64 GB (torch CPU + the full `requirements.txt`; your pipeline image is about the same).
  No `.env`, keys, secrets, SQLite files or posting text inside (file list compared with `git ls-files`).
- Demo story (42 calls) over HTTP against the container = `docs/api/demo_transcript.json`.
- Full suite inside the container (repo mounted, `C:\master\data` mounted read-only): 455 passed, 1 failed, 1 skipped,
  1 xfailed. The failure and the skip need posting files by a hard-coded Windows path (`C:\master\data\batch\...`);
  posting text is correctly not in the container. Host (Windows): 457 passed, 1 xfailed.
- Fresh clone from GitHub, runbook only: build, start, `/docs` 1.1.2 (re-run 2026-12-06), reset, demo story: all OK. Details:
  `docs/releases/demo-2026-12-11.md`.

## Open points for you

- The `demo` image carries the whole pipeline `requirements.txt` (litellm, umap, leidenalg, ...). A
  `requirements-api.txt` would make it much smaller. Not done, to keep the demo change small.
- Your PR still targets `main`. The demo uses `docker-demo` → `feature/integration` instead.
