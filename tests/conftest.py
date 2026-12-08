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


# AUTH_MODE=supabase (branch auth-approval): the full suite also runs with the sign-in gate on:
#   $env:AUTH_MODE = "supabase"; python -m pytest -q
# - Every API request gets an approved test token, signed with a throwaway local key (no Supabase Auth, no e-mail).
#   The suite user is approved here without a user_access row (each test makes its own store); the real approval
#   path is tested in tests/test_auth_supabase.py and scripts/ui_auth_e2e.py.
# - Tests that sign in as a persona (POST /session) are skipped with a reason: persona sign-in is off in this mode by
#   design. They run in the default mode (AUTH_MODE=personas).
import pytest  # noqa: E402

AUTH_SUPABASE = os.getenv("AUTH_MODE", "").strip().lower() == "supabase"
PERSONA_MODULES = {"test_api_contract", "test_api_v13", "test_employee_persona", "test_reasons_standards",
                   "test_session_restart", "test_write_api", "test_demo_flow", "test_backends_same_transcript",
                   "test_warmup"}       # a subprocess without the test key; the warm-up does not depend on the mode
OWN_AUTH_MODULES = {"test_auth_supabase", "test_auth_scripts"}
SUITE_SUB = "00000000-0000-4000-8000-00000000a001"
if AUTH_SUPABASE:
    os.environ["SUPABASE_URL"] = "https://suite-test.supabase.co"      # never the real project in tests
    os.environ["SUPABASE_ANON_KEY"] = "suite-test-anon"


def pytest_collection_modifyitems(config, items):
    if not AUTH_SUPABASE:
        return
    skip = pytest.mark.skip(reason="persona sign-in is off in AUTH_MODE=supabase; runs in AUTH_MODE=personas")
    for it in items:
        if it.module.__name__.rsplit(".", 1)[-1] in PERSONA_MODULES:
            it.add_marker(skip)


_SUITE = {"on": False, "key": None}


def _suite_token() -> str:
    import time
    import jwt
    t = int(time.time())
    return jwt.encode({"sub": SUITE_SUB, "role": "authenticated", "aud": "authenticated", "iat": t, "exp": t + 3600,
                       "iss": os.environ["SUPABASE_URL"] + "/auth/v1"}, _SUITE["key"], algorithm="ES256")


if AUTH_SUPABASE:                          # the token is added when a request is sent (clients made at module level too)
    from fastapi.testclient import TestClient
    _send = TestClient.request

    def _request(self, method, url, **kw):
        if _SUITE["on"] and "authorization" not in {k.lower() for k in self.headers} |                 {k.lower() for k in (kw.get("headers") or {})}:
            kw["headers"] = {**(kw.get("headers") or {}), "Authorization": "Bearer " + _suite_token()}
        return _send(self, method, url, **kw)
    TestClient.request = _request


@pytest.fixture(autouse=True)
def _suite_user(request, monkeypatch):
    if not AUTH_SUPABASE or request.module.__name__.rsplit(".", 1)[-1] in OWN_AUTH_MODULES:
        yield
        return
    from cryptography.hazmat.primitives.asymmetric import ec
    from app import auth
    if _SUITE["key"] is None:
        _SUITE["key"] = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(auth, "_test_key", _SUITE["key"].public_key())
    real_row = auth.access_row
    monkeypatch.setattr(auth, "access_row", lambda c, uid, create=False: (
        {"auth_user_id": uid, "status": "approved", "role": "hr", "person_id": None} if uid == SUITE_SUB
        else real_row(c, uid, create)))
    _SUITE["on"] = True
    yield
    _SUITE["on"] = False
