"""A SQLite test run makes ZERO Supabase connections (Supabase egress, Dec 2026). Free, local, no network."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
pytestmark = [pytest.mark.skipif(os.getenv("DB_BACKEND") != "sqlite" or "--allow-supabase-egress" in sys.argv,
                                 reason="SQLite runs only"),
              pytest.mark.skipif(not (ROOT / "data/serving/serving_v1.sqlite").exists(), reason="serving DB not built")]

PROBE = """
import json, socket, sys
sys.path[:0] = [{root!r}, {src!r}]
outside = []
real_gai, real_connect = socket.getaddrinfo, socket.socket.connect
def gai(host, *a, **kw):
    if host not in ("localhost", "127.0.0.1", "::1", "testserver"):
        outside.append(str(host))
    return real_gai(host, *a, **kw)
def connect(self, addr):
    if isinstance(addr, tuple) and addr[0] not in ("127.0.0.1", "::1"):
        outside.append(str(addr[0]))
    return real_connect(self, addr)
socket.getaddrinfo, socket.socket.connect = gai, connect
from fastapi.testclient import TestClient
from app.main import app
with TestClient(app) as c:                                # startup: serving load + warm-up
    assert c.post("/session", json={{"user_id": "u-hm"}}).status_code == 200
    for m, p, b in (("GET", "/roles", None), ("POST", "/roles/match", {{"title": "data engineer"}}),
                    ("GET", "/requisitions", None), ("GET", "/roles/data-engineer/tasks", None),
                    ("POST", "/requisitions", {{"title": "Probe", "role_id": "data-engineer"}})):
        assert c.request(m, p, json=b).status_code in (200, 201), p
print("RESULT" + json.dumps(outside))
"""


def test_the_guard_is_on_in_this_run():
    import psycopg
    import conftest
    assert "SUPABASE_DB_URL" not in os.environ                   # the URL is never loaded on SQLite
    assert psycopg.connect.__name__ == "_no_supabase"           # any Postgres connection attempt fails the run
    assert conftest.SUPABASE_ATTEMPTS == []                     # none so far (sessionfinish checks the whole run)


def test_sqlite_api_run_opens_no_outside_connection(tmp_path):
    """The API on DB_BACKEND=sqlite, started and used, with a (fake) database URL set: no connection leaves the PC."""
    import seed_sample_app
    db = tmp_path / "app_state.sqlite"
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    env.update(DB_BACKEND="sqlite", APP_STATE_DB=str(db), HF_HUB_OFFLINE="1", AUTH_MODE="personas",   # persona probe
               SUPABASE_DB_URL="postgresql://u:p@db.egress-probe.invalid:5432/postgres")   # must never be used
    os.environ["APP_STATE_DB"], old = str(db), os.environ.get("APP_STATE_DB")
    try:
        assert seed_sample_app.seed(db)["seeded"]
    finally:
        os.environ.pop("APP_STATE_DB") if old is None else os.environ.__setitem__("APP_STATE_DB", old)
    out = subprocess.run([sys.executable, "-c", PROBE.format(root=str(ROOT), src=str(ROOT / "src"))], env=env,
                         capture_output=True, text=True, timeout=600, encoding="utf-8")
    line = next((l for l in out.stdout.splitlines() if l.startswith("RESULT")), None)
    assert out.returncode == 0 and line, out.stderr[-2000:]
    assert json.loads(line[len("RESULT"):]) == []
