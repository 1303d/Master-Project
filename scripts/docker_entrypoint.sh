#!/bin/sh
# Demo container start (Dockerfile target "demo"). Free, no paid calls. DB_BACKEND=supabase (default) needs the
# network and SUPABASE_DB_URL; DB_BACKEND=postgres (Azure) needs DATABASE_URL; DB_BACKEND=sqlite needs no network.
# With arguments it runs them instead (for example: docker compose run --rm api python -m pytest -q).
# Steps: check the mounted serving DB -> session secret (env, else created once on the /state volume) ->
# app-state migrations -> sample seed (skipped when already seeded) -> API on port 8000.
set -e
unset ANTHROPIC_API_KEY
if [ "$#" -gt 0 ]; then exec "$@"; fi
DB_BACKEND="${DB_BACKEND:-supabase}"
export DB_BACKEND
# Both backends serve from the local release file (supabase: checked against the one-row serving.release, no full
# download: Supabase egress). SERVING_FULL_LOAD=1 is the explicit, costly exception (~97 MB per start).
if [ ! -f "$SERVING_DB" ] && [ "$SERVING_FULL_LOAD" != "1" ]; then
  echo "STOP: $SERVING_DB not found. Put serving_v1.sqlite in data/serving/ of the repo folder (docs/demo_runbook.md, step 0)." >&2
  exit 1
fi
if [ "$DB_BACKEND" = "postgres" ] && [ -z "$DATABASE_URL" ]; then
  echo "STOP: DB_BACKEND=postgres needs DATABASE_URL (Azure Postgres: a Container Apps secret)." >&2
  exit 1
fi
if [ "$DB_BACKEND" = "supabase" ] && [ -z "$SUPABASE_DB_URL" ]; then
  echo "STOP: DB_BACKEND=supabase needs SUPABASE_DB_URL (python scripts/make_app_env.py on the demo laptop)." >&2
  echo "      For local testing without keys: set DB_BACKEND=sqlite, then docker compose up -d (README)." >&2
  exit 1
fi
if [ -z "$APP_SESSION_SECRET" ]; then
  APP_SESSION_SECRET="$(python scripts/session_secret.py)"
  export APP_SESSION_SECRET
fi
python scripts/migrate_app.py
python scripts/seed_sample_app.py
echo "API: http://localhost:8000   docs: http://localhost:8000/docs   backend: $DB_BACKEND   CORS: $CORS_ORIGINS"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
