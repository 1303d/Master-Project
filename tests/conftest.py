"""Test session setup.

- Every test run is free: ANTHROPIC_API_KEY (the professor's shared class key) is removed for the whole session, so
  the API and its tests must pass without it (tests/test_no_paid_key.py).
- Backend: tests use DB_BACKEND=sqlite unless DB_BACKEND is set. To run the suite on Supabase:
    $env:DB_BACKEND = "supabase"; python -m pytest -q
  Then every app-state store gets its own throwaway schema (APP_STATE_PG_PER_PATH=1, schema t_<hash>), dropped at
  the end of the session, so tests never touch the shared app_state schema. The serving schema is only read.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.setdefault("DB_BACKEND", "sqlite")
sys.path.insert(0, str(ROOT / "src"))
import env_file  # noqa: E402                        only the DB URL enters the test process (when there is one)

env_file.load(only=("SUPABASE_DB_URL",))
if os.environ["DB_BACKEND"] == "supabase":
    os.environ["APP_STATE_PG_PER_PATH"] = "1"
    if not os.getenv("SUPABASE_DB_URL"):
        raise SystemExit("DB_BACKEND=supabase needs SUPABASE_DB_URL (environment or the secrets file)")
# no test reads the real secrets file (scripts that call env_file.load() get nothing, so no paid key)
os.environ["TAXONOMY_ENV_FILE"] = str(ROOT / "tests" / "no-secrets-in-tests.env")
env_file.ENV_FILE = Path(os.environ["TAXONOMY_ENV_FILE"])   # the module read the path at import: point it away too


def pytest_sessionfinish(session, exitstatus):
    if os.environ.get("DB_BACKEND") != "supabase":
        return
    from app import state
    for s in sorted(state.made_schemas):
        state.drop_pg_schema(s)
    from app import pg
    pg.close_pools()
