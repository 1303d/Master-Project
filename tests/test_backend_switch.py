"""DB_BACKEND switch (supabase default, sqlite fallback): chosen at startup, no code change; the shared Supabase reset
needs --confirm-shared; SQLite-only settings only on sqlite; Docker gets only the DB URL. Free."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import state  # noqa: E402


def test_default_is_supabase_and_bad_values_stop(monkeypatch):
    monkeypatch.delenv("DB_BACKEND", raising=False)
    assert state.backend() == "supabase"
    monkeypatch.setenv("DB_BACKEND", " SQLite ")
    assert state.backend() == "sqlite"
    monkeypatch.setenv("DB_BACKEND", "mysql")
    with pytest.raises(RuntimeError):
        state.backend()


def test_shared_reset_refuses_without_confirm_shared():
    env = {k: v for k, v in os.environ.items() if k not in ("APP_STATE_PG_PER_PATH", "ANTHROPIC_API_KEY")}
    env.update(DB_BACKEND="supabase", SUPABASE_DB_URL="postgresql://refused.invalid/x")   # never contacted
    out = subprocess.run([sys.executable, str(ROOT / "scripts/reset_demo.py")], env=env, capture_output=True,
                         text=True, timeout=300)
    assert out.returncode != 0 and "--confirm-shared" in out.stderr and "shared by the whole team" in out.stderr


def test_sqlite_only_settings_run_only_on_sqlite(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    c = state.connect(tmp_path / "s.sqlite")
    assert c.execute("pragma journal_mode").fetchone()[0] == "wal"
    c.close()
    src = (ROOT / "app/state.py").read_text(encoding="utf-8")
    pg_branch = src[src.index("def connect(path"):src.index("def connect_sqlite")]
    assert "pragma" not in pg_branch and "return connect_sqlite(path)" in pg_branch
    assert "pragma" not in (ROOT / "app/pg.py").read_text(encoding="utf-8")


def test_docker_gets_only_the_db_url():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "DB_BACKEND: ${DB_BACKEND:-supabase}" in compose
    assert "taxonomy_app.env" in compose and "required: false" in compose
    assert "secrets/taxonomy.env" not in compose and "ANTHROPIC" not in compose
    entry = (ROOT / "scripts/docker_entrypoint.sh").read_text(encoding="utf-8")
    assert 'DB_BACKEND="${DB_BACKEND:-supabase}"' in entry and "unset ANTHROPIC_API_KEY" in entry
    mk = (ROOT / "scripts/make_app_env.py").read_text(encoding="utf-8")
    assert 'only=("SUPABASE_DB_URL",)' in mk


@pytest.mark.skipif(os.getenv("DB_BACKEND") != "supabase", reason="Supabase run only (DB_BACKEND=supabase pytest)")
def test_supabase_reset_reseeds_its_schema_and_leaves_serving_alone(tmp_path):
    import reset_demo
    from app import pg
    from app.main import repo

    def release():
        c = pg.connect("serving")
        try:
            return tuple(c.execute("select sqlite_sha256, loaded_at from release").fetchone())
        finally:
            c.close()
    before = release()
    p = tmp_path / "app_state.sqlite"                     # a throwaway test schema (APP_STATE_PG_PER_PATH=1)
    reset_demo.reset(p, repo())
    c = state.connect(p)
    original = c.execute("select title from requisitions where req_id = 'S-REQ-1'").fetchone()[0]
    c.execute("update requisitions set title = 'rehearsal change' where req_id = 'S-REQ-1'")
    c.commit()
    c.close()
    out = reset_demo.reset(p, repo())
    assert out["seeded"] and out["store"] == "supabase:" + state.pg_schema(p) != "supabase:app_state"
    c = state.connect(p)
    assert c.execute("select count(*) from requisitions").fetchone()[0] == 3
    assert c.execute("select title from requisitions where req_id = 'S-REQ-1'").fetchone()[0] == original
    c.close()
    assert release() == before
