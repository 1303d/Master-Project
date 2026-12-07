"""Demo scripts: reset re-seeds app state and never touches the serving DB; the PowerShell scripts exist and only
wrap the Python steps. Free, local. Needs the read-side DB."""
import hashlib
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
SERVING = ROOT / "data/serving/serving_v1.sqlite"
pytestmark = pytest.mark.skipif(not SERVING.exists(), reason="serving DB not built")


def test_reset_reseeds_and_leaves_the_serving_db_alone(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_BACKEND", "sqlite")      # the file reset (supabase: tests/test_backend_switch.py)
    import reset_demo
    from app.main import repo
    p = tmp_path / "app_state.sqlite"
    before = hashlib.sha256(SERVING.read_bytes()).hexdigest()
    reset_demo.reset(p, repo())
    c = sqlite3.connect(p)
    with c:
        c.execute("insert into requisitions select 'X', org_id, owner_user_id, 'rehearsal', role_id, seniority, "
                  "taxonomy_version, status, 1, 'user', created_at, updated_at, details from requisitions limit 1")
    c.close()                                   # Windows: an open connection locks the file
    out = reset_demo.reset(p, repo())
    assert out["seeded"] and out["people"] == 30
    c = sqlite3.connect(p)
    assert c.execute("select count(*) from requisitions").fetchone()[0] == 3         # rehearsal rows gone
    c.close()
    assert hashlib.sha256(SERVING.read_bytes()).hexdigest() == before


@pytest.mark.parametrize("bad", ["data/serving/serving_v1.sqlite", "data/serving/x.sqlite", "notes.txt"])
def test_reset_refuses_anything_but_an_app_state_store(bad, monkeypatch):
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    import reset_demo
    with pytest.raises(SystemExit):
        reset_demo.reset(ROOT / bad)
    assert SERVING.exists()


def test_powershell_scripts_wrap_the_python_steps():
    run = (ROOT / "scripts/run_demo.ps1").read_text(encoding="utf-8")
    for step in ("build_serving_db.py", "migrate_app.py", "seed_sample_app.py", "uvicorn app.main:app", "CORS_ORIGINS",
                 "Remove-Item Env:ANTHROPIC_API_KEY"):
        assert step in run, step
    reset = (ROOT / "scripts/reset_demo.ps1").read_text(encoding="utf-8")
    assert "reset_demo.py" in reset and "build_serving_db" not in reset and "data\serving" not in reset.split("#")[0]
