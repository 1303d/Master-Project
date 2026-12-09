"""DB_BACKEND=postgres (generic Postgres, e.g. Azure; DATABASE_URL) and the hosted-demo pieces of API 1.3.2:
/health, the access code (ACCESS_CODE: no code, no data; also closes /docs) and POST /admin/reset (RESET_TOKEN).
Runs on SQLite: no database connection is opened here. Free."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import pg, state  # noqa: E402

SERVING_DB = ROOT / "data/serving/serving_v1.sqlite"


def test_postgres_is_a_backend_on_the_pg_code_paths(monkeypatch):
    monkeypatch.setenv("DB_BACKEND", "postgres")
    assert state.backend() == "postgres" and state.is_pg()
    monkeypatch.setenv("DB_BACKEND", "supabase")
    assert state.is_pg()
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    assert not state.is_pg()


def test_postgres_reads_database_url_and_refuses_supabase(monkeypatch):
    monkeypatch.setenv("DB_BACKEND", "postgres")
    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://u:p@db.abc.supabase.co:5432/postgres")
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@example.postgres.database.azure.com:5432/postgres")
    assert pg.env_name() == "DATABASE_URL" and "azure" in pg.url()
    for bad in ("postgresql://u:p@aws-0-us-east-1.pooler.supabase.com:6543/postgres",
                "postgresql://u:p@db.abc.supabase.co/postgres"):
        monkeypatch.setenv("DATABASE_URL", bad)
        with pytest.raises(RuntimeError, match="must not point at Supabase"):
            pg.url()
    monkeypatch.setenv("DB_BACKEND", "supabase")
    assert pg.env_name() == "SUPABASE_DB_URL"


def test_egress_guard_flags_only_supabase(monkeypatch):
    import egress_guard
    monkeypatch.setenv("DB_BACKEND", "postgres")
    egress_guard.check_local(False, "probe")               # no SystemExit: Azure Postgres is not Supabase
    monkeypatch.setenv("DB_BACKEND", "supabase")
    with pytest.raises(SystemExit):
        egress_guard.check_local(False, "probe")


@pytest.fixture()
def client(monkeypatch, tmp_path):
    if not SERVING_DB.exists():
        pytest.skip("serving DB not built")
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.setenv("APP_STATE_DB", str(tmp_path / "app_state.sqlite"))
    return TestClient(app)


def test_health_is_open_and_needs_no_code(client, monkeypatch):
    monkeypatch.setenv("ACCESS_CODE", "s3cret-code")
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"ok": True}


def test_no_access_code_means_no_data(client, monkeypatch):
    monkeypatch.setenv("ACCESS_CODE", "s3cret-code")
    monkeypatch.delenv("ACCESS_CODE_REQUIRED", raising=False)            # default: required
    for path in ("/roles", "/docs", "/openapi.json", "/personas"):
        r = client.get(path)
        assert r.status_code == 401 and r.json() == {"detail": "access code required"}, path
        assert r.headers["X-Data-Backend"] == state.backend()
    assert client.get("/roles", headers={"X-Access-Code": "wrong"}).status_code == 401
    ok = client.get("/roles", headers={"X-Access-Code": "s3cret-code"})
    assert ok.status_code == 200 and ok.json()["data"]


def test_without_access_code_env_the_api_stays_open(client, monkeypatch):
    monkeypatch.delenv("ACCESS_CODE", raising=False)
    assert client.get("/roles").status_code == 200


def test_access_code_not_required_opens_data_but_not_docs(client, monkeypatch):
    monkeypatch.setenv("ACCESS_CODE", "s3cret-code")
    monkeypatch.setenv("ACCESS_CODE_REQUIRED", "false")
    for headers in ({}, {"X-Access-Code": "wrong"}, {"X-Access-Code": "s3cret-code"}):   # links with or without #access=
        assert client.get("/roles", headers=headers).status_code == 200
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 401, path
    assert client.get("/docs", headers={"X-Access-Code": "s3cret-code"}).status_code == 200
    monkeypatch.setenv("ACCESS_CODE_REQUIRED", "true")
    assert client.get("/roles").status_code == 401


@pytest.fixture()
def limited(client, monkeypatch):
    from app import main
    main.RATE_HITS.clear()
    monkeypatch.delenv("ACCESS_CODE", raising=False)
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "5")
    monkeypatch.setenv("RATE_LIMIT_WRITE_PER_MIN", "2")
    monkeypatch.setenv("RATE_LIMIT_HOP_PER_MIN", "8")
    yield client
    main.RATE_HITS.clear()


def test_rate_limit_per_client_returns_429(limited):
    a = {"X-Forwarded-For": "198.51.100.7, 203.0.113.1"}                # visitor, then the proxy (Netlify)
    assert [limited.get("/roles", headers=a).status_code for _ in range(6)] == [200] * 5 + [429]
    r = limited.get("/roles", headers=a)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1 and r.json()["detail"].startswith("too many")
    b = {"X-Forwarded-For": "198.51.100.8, 203.0.113.1"}                # another visitor behind the same proxy
    assert limited.get("/roles", headers=b).status_code == 200
    assert limited.get("/health", headers=a).status_code == 200        # not limited


def test_rate_limit_is_lower_on_writes(limited):
    a = {"X-Forwarded-For": "198.51.100.9, 203.0.113.2"}
    codes = [limited.post("/session", json={"email": "x@example.org", "password": "no"}, headers=a).status_code
             for _ in range(3)]
    assert 429 not in codes[:2] and codes[2] == 429
    assert limited.get("/roles", headers=a).status_code == 200          # reads still allowed
    r = limited.post("/roles/match", json={"title": "Data Engineer"}, headers=a)
    assert r.status_code == 200                                         # a search, not a write


def test_forged_forwarded_for_is_caught_by_the_hop_limit(limited):
    codes = [limited.get("/roles", headers={"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.3"}).status_code
             for i in range(10)]                                         # a new fake visitor each time, one real hop
    assert codes[:8] == [200] * 8 and codes[8:] == [429, 429]


def test_rate_limit_off_by_default(client, monkeypatch):
    from app import main
    main.RATE_HITS.clear()
    for k in ("RATE_LIMIT_PER_MIN", "RATE_LIMIT_WRITE_PER_MIN", "RATE_LIMIT_HOP_PER_MIN", "ACCESS_CODE"):
        monkeypatch.delenv(k, raising=False)
    assert all(client.get("/roles").status_code == 200 for _ in range(30))


def test_admin_reset_needs_the_token(client, monkeypatch):
    monkeypatch.setenv("ACCESS_CODE", "s3cret-code")       # the reset has its own token; no access code needed
    monkeypatch.delenv("RESET_TOKEN", raising=False)
    assert client.post("/admin/reset").status_code == 404                 # unset token: the endpoint is off
    monkeypatch.setenv("RESET_TOKEN", "tok-123")
    assert client.post("/admin/reset", headers={"X-Reset-Token": "nope"}).status_code == 403
    r = client.post("/admin/reset", headers={"X-Reset-Token": "tok-123"})
    assert r.status_code == 200 and r.json()["ok"] and r.json()["seeded"]


def test_ui_asks_for_the_code_once_and_sends_it():
    js = (ROOT / "ui/js/api.js").read_text(encoding="utf-8")
    assert "'X-Access-Code'" in js and "rs_access" in js and "window.prompt" in js
    assert "now !== sent" in js and "codeAsked" in js                    # parallel 401s: one prompt only
    assert "history.replaceState" in js and "'access'" in js             # access link, removed from the address bar
    assert "clearCode()" in js                                           # a rejected code is not kept
