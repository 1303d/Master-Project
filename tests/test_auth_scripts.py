"""Scripts for AUTH_MODE=supabase (branch auth-approval): first admin (one time only), demo accounts (example.com only,
password never printed), nightly cleanup. SQLite store; the Supabase Auth admin API is a fake here, so no account is
made and no e-mail is sent. Free, local."""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
pytestmark = pytest.mark.skipif(not (ROOT / "data/serving/serving_v1.sqlite").exists(), reason="serving DB not built")


@pytest.fixture
def store(tmp_path, monkeypatch):
    import seed_sample_app
    from app import state
    p = tmp_path / "app_state.sqlite"
    monkeypatch.setenv("APP_STATE_DB", str(p))
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    assert seed_sample_app.seed(p)["seeded"]
    c = state.connect(p)
    yield c
    c.close()


class FakeAuth:
    def __init__(self):
        self.users = {}

    def upsert(self, email, password, find):
        assert password == "pw-not-printed"
        return self.users.setdefault(email, str(uuid.uuid4()))


def test_first_admin_only_once(store, capsys):
    import create_first_admin
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    assert create_first_admin.main(["--auth-user-id", a]) == 0
    row = store.execute("select status, role from user_access where auth_user_id = ?", (a,)).fetchone()
    assert tuple(row) == ("approved", "admin")
    assert create_first_admin.main(["--auth-user-id", b]) == 1                 # a second admin: refused
    assert "already exists" in capsys.readouterr().out
    assert store.execute("select count(*) from user_access where role = 'admin'").fetchone()[0] == 1
    assert create_first_admin.main(["--email", "x@example.com"]) == 1          # e-mail lookup needs Supabase


def test_demo_accounts_example_com_only(store, capsys):
    import create_demo_accounts as d
    fake = FakeAuth()
    out = d.run(store, fake, "pw-not-printed")
    assert sorted(fake.users) == sorted(e for e, _, _ in d.ACCOUNTS)
    assert all(e.endswith("@example.com") for e in fake.users)
    rows = {r["auth_user_id"]: r for r in store.execute("select * from user_access").fetchall()}
    got = {e: (rows[u]["status"], rows[u]["role"], rows[u]["person_id"]) for e, u in fake.users.items()}
    assert got == {e: ("approved", r, p) for e, r, p in d.ACCOUNTS}
    assert not any("@" in line or "pw-not-printed" in line for line in out)    # no address, no password
    assert d.run(store, fake, "pw-not-printed") == out                         # safe to run again
    for bad in ("maya@northbeam.io", "maya@example.com.evil.io", "maya@gmail.com"):
        with pytest.raises(SystemExit):
            d.check_demo(bad)
    with pytest.raises(SystemExit):
        d.check_extra("someone@northbeam.io")
    out = d.run(store, fake, "pw-not-printed", ("presenter@realmail.test", "hiring_manager", None))
    assert out[-1] == "extra account: Hiring manager" and not any("realmail" in x for x in out)


def test_demo_admin_never_replaces_an_existing_admin(store):
    import create_demo_accounts as d
    import create_first_admin
    create_first_admin.make_first_admin(store, str(uuid.uuid4()))
    out = d.run(store, FakeAuth(), "pw-not-printed")
    assert any(x.startswith("admin: not made") for x in out)
    assert store.execute("select count(*) from user_access where role = 'admin'").fetchone()[0] == 1


def test_cleanup_script(store, capsys):
    import cleanup_pending
    old = str(uuid.uuid4())
    ts = (datetime.now(timezone.utc) - timedelta(days=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    store.execute("insert into user_access (auth_user_id, status, created_at) values (?, 'pending', ?)", (old, ts))
    store.commit()
    assert cleanup_pending.main(["--dry-run"]) == 0 and "1 pending" in capsys.readouterr().out
    assert cleanup_pending.main([]) == 0 and "Deleted 1" in capsys.readouterr().out
    assert store.execute("select 1 from user_access where auth_user_id = ?", (old,)).fetchone() is None


def test_the_api_never_gets_the_service_role_key():
    import make_app_env
    assert "SUPABASE_SERVICE_ROLE_KEY" not in make_app_env.AUTH_VARS
    for f in list((ROOT / "app").glob("*.py")) + [ROOT / "docker-compose.yml", ROOT / "Dockerfile",
                                                   ROOT / "scripts/docker_entrypoint.sh"]:
        if f.exists():
            assert "SERVICE_ROLE" not in f.read_text(encoding="utf-8"), f.name
    from app import auth
    assert auth.PUBLIC_VARS == ("SUPABASE_URL", "SUPABASE_ANON_KEY")
