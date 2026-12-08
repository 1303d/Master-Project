"""Test session setup.

- Every test run is free: ANTHROPIC_API_KEY (the professor's shared class key) is removed for the whole session, so
  the API and its tests must pass without it (tests/test_no_paid_key.py).
- Backend: tests use DB_BACKEND=sqlite unless DB_BACKEND is set. SQLite runs make ZERO Supabase connections: the
  database URL is not loaded, and any Postgres connection attempt fails the run (Supabase egress, Dec 2026).
- Supabase runs cost egress (free tier: 5 GB a month) and need the explicit flag:
    $env:DB_BACKEND = "supabase"; python -m pytest -q --allow-supabase-egress
  Then every app-state store gets its own throwaway schema (APP_STATE_PG_PER_PATH=1, schema t_<hash>), dropped at
  the end of the session, so tests never touch the shared app_state schema. The serving schema is only read.
  The same flag also enables tests/test_backends_same_transcript.py on any backend (it runs the story on Supabase).
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.setdefault("DB_BACKEND", "sqlite")
sys.path.insert(0, str(ROOT / "src"))
import env_file  # noqa: E402                        only the DB URL enters the test process (when there is one)

EGRESS_FLAG = "--allow-supabase-egress"
ALLOW_EGRESS = EGRESS_FLAG in sys.argv
SUPABASE_ATTEMPTS: list[str] = []          # Postgres connection attempts in a guarded (SQLite) run: must stay empty
if os.environ["DB_BACKEND"] == "supabase" and not ALLOW_EGRESS:
    raise SystemExit("STOP: DB_BACKEND=supabase: a test run against Supabase costs egress (free tier 5 GB a month). "
                     f"Use DB_BACKEND=sqlite, or add {EGRESS_FLAG} for an approved run (docs/demo_runbook.md).")
if ALLOW_EGRESS:
    env_file.load(only=("SUPABASE_DB_URL",))
else:                                          # SQLite run: no database URL, and no Postgres connection can open
    os.environ.pop("SUPABASE_DB_URL", None)
    import psycopg

    def _no_supabase(*a, **kw):
        SUPABASE_ATTEMPTS.append("psycopg connect")
        raise RuntimeError(f"a SQLite test run tried to connect to Postgres/Supabase (needs {EGRESS_FLAG})")
    psycopg.connect = _no_supabase
    psycopg.Connection.connect = classmethod(lambda cls, *a, **kw: _no_supabase())
if os.environ["DB_BACKEND"] == "supabase":
    os.environ["APP_STATE_PG_PER_PATH"] = "1"
    if not os.getenv("SUPABASE_DB_URL"):
        raise SystemExit("DB_BACKEND=supabase needs SUPABASE_DB_URL (environment or the secrets file)")
# no test reads the real secrets file (scripts that call env_file.load() get nothing, so no paid key)
os.environ["TAXONOMY_ENV_FILE"] = str(ROOT / "tests" / "no-secrets-in-tests.env")
env_file.ENV_FILE = Path(os.environ["TAXONOMY_ENV_FILE"])   # the module read the path at import: point it away too


def pytest_addoption(parser):
    parser.addoption(EGRESS_FLAG, action="store_true", help="allow test runs that read from Supabase (egress)")


def pytest_sessionfinish(session, exitstatus):
    if SUPABASE_ATTEMPTS:
        print(f"FAIL: {len(SUPABASE_ATTEMPTS)} Postgres/Supabase connection attempt(s) in a SQLite run")
        session.exitstatus = 1
    if os.environ.get("DB_BACKEND") != "supabase":
        return
    from app import state
    for s in sorted(state.made_schemas):
        state.drop_pg_schema(s)
    from app import pg
    pg.close_pools()
