"""DB_BACKEND=supabase read side (Supabase egress fix, Dec 2026): the API serves the local release file after checking
it against the one-row serving.release; it never downloads the serving tables unless SERVING_FULL_LOAD=1.
No network: serving.release and the full load are stand-ins here. Free, local."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
DB = ROOT / "data/serving/serving_v1.sqlite"
pytestmark = pytest.mark.skipif(not DB.exists(), reason="serving DB not built")


@pytest.fixture
def R(monkeypatch):
    from app import repository as R
    calls = {"release": 0, "full": 0}
    sha = R.file_sha256(DB)

    def release(schema=None):
        calls["release"] += 1
        return {"taxonomy_version": "v1", "sqlite_sha256": R._fake_sha}

    def full(schema=None):
        calls["full"] += 1
        return "FULL LOAD"
    R._fake_sha = sha
    monkeypatch.setattr(R, "read_release", release)
    monkeypatch.setattr(R, "SupabaseRepository", full)
    monkeypatch.delenv("SERVING_FULL_LOAD", raising=False)
    monkeypatch.setenv("DB_BACKEND", "supabase")       # these cases are about the Supabase release (names in messages)
    R.calls, R.sha = calls, sha
    yield R
    del R._fake_sha


def test_match_serves_the_local_file_with_one_tiny_read(R):
    r = R.cached_supabase_repository(DB)
    assert isinstance(r, R.SQLiteRepository) and "matches Supabase release v1" in r.source
    assert R.calls == {"release": 1, "full": 0}                   # no serving table downloaded
    assert len(r.roles()) == 13


def test_mismatch_stops_with_the_reason_no_silent_full_load(R, tmp_path):
    R._fake_sha = "0" * 64
    with pytest.raises(R.ServingReleaseMismatch, match=r"checksum mismatch: local serving_v1\.sqlite sha256 "
                                                         rf"{R.sha[:12]}… vs Supabase serving\.release v1 sha256 000000000000…"):
        R.cached_supabase_repository(DB)
    with pytest.raises(R.ServingReleaseMismatch, match="is missing"):
        R.cached_supabase_repository(tmp_path / "none.sqlite")
    assert R.calls["full"] == 0


def test_release_row_unreadable_stops(R, monkeypatch):
    def broken(schema=None):
        raise ConnectionError("network down")
    monkeypatch.setattr(R, "read_release", broken)
    with pytest.raises(R.ServingReleaseMismatch, match=r"cannot read serving\.release .*ConnectionError.*SERVING_FULL_LOAD=1"):
        R.cached_supabase_repository(DB)
    assert R.calls["full"] == 0


def test_full_load_only_with_the_explicit_flag(R, monkeypatch, tmp_path):
    monkeypatch.setenv("SERVING_FULL_LOAD", "1")
    R._fake_sha = "0" * 64
    assert R.cached_supabase_repository(DB) == "FULL LOAD"
    monkeypatch.setattr(R, "read_release", lambda schema=None: (_ for _ in ()).throw(ConnectionError("x")))
    assert R.cached_supabase_repository(DB) == "FULL LOAD"
    assert R.calls["full"] == 2


def test_api_startup_on_supabase_uses_the_cache(R, monkeypatch):
    """repo() on DB_BACKEND=supabase goes through the release check (lifespan prints the source)."""
    from app import main
    monkeypatch.setenv("DB_BACKEND", "supabase")
    main.repo.cache_clear()
    try:
        r = main.repo()
        assert isinstance(r, R.SQLiteRepository) and R.calls == {"release": 1, "full": 0}
    finally:
        main.repo.cache_clear()


def test_api_answers_say_their_backend():
    from fastapi.testclient import TestClient
    from app.main import app
    from app import state
    r = TestClient(app).get("/roles")
    assert r.headers["X-Data-Backend"] == state.backend()          # sqlite in a normal run; postgres on Azure


def test_scripts_refuse_supabase_without_the_flag(monkeypatch):
    import egress_guard as G
    monkeypatch.setenv("DB_BACKEND", "supabase")
    with pytest.raises(SystemExit, match="STOP: demo flow .*--allow-supabase-egress"):
        G.check_local(False, "demo flow")
    G.check_local(True, "demo flow")                          # the explicit flag
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    G.check_local(False, "demo flow")
    for said in ("supabase", None):
        monkeypatch.setattr(G, "api_backend", lambda base, said=said: said)
        with pytest.raises(SystemExit, match="STOP: UI e2e"):
            G.check_api("http://localhost:8000", False, "UI e2e")
    monkeypatch.setattr(G, "api_backend", lambda base: "sqlite")
    G.check_api("http://localhost:8000", False, "UI e2e")
    argv = ["x", "--allow-supabase-egress", "--api", "y"]
    assert G.take_flag(argv) and argv == ["x", "--api", "y"]


@pytest.mark.parametrize("script", ["backup_supabase.py", "load_supabase.py", "load_supabase_v2.py"])
def test_supabase_scripts_refuse_without_the_flag(script):
    import subprocess
    import os
    env = {**os.environ, "DB_BACKEND": "supabase"}             # (DB_BACKEND=postgres is exempt: never Supabase)
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--help"], capture_output=True, text=True,
                         timeout=120, env=env)
    assert out.returncode != 0 and "--allow-supabase-egress" in (out.stdout + out.stderr)
