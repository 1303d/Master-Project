#!/bin/sh
# Demo container start (Dockerfile target "demo"). Free, local, no paid calls, no network needed.
# With arguments it runs them instead (for example: docker compose run --rm api python -m pytest -q).
# Steps: check the mounted serving DB -> session secret (env, else created once on the /state volume) ->
# app-state migrations -> sample seed (skipped when already seeded) -> API on port 8000.
set -e
unset ANTHROPIC_API_KEY
if [ "$#" -gt 0 ]; then exec "$@"; fi
if [ ! -f "$SERVING_DB" ]; then
  echo "STOP: $SERVING_DB not found. Put serving_v1.sqlite in data/serving/ of the repo folder (docs/demo_runbook.md, step 0)." >&2
  exit 1
fi
if [ -z "$APP_SESSION_SECRET" ]; then
  APP_SESSION_SECRET="$(python scripts/session_secret.py)"
  export APP_SESSION_SECRET
fi
python scripts/migrate_app.py
python scripts/seed_sample_app.py
echo "API: http://localhost:8000   docs: http://localhost:8000/docs   CORS: $CORS_ORIGINS"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
