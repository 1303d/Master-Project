"""Write side (app state): migrations, seeder, endpoints, privacy. Free, local; sample data only.
API tests need the read-side DB (python scripts/build_serving_db.py) and are skipped without it.
"""
import re
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import state  # noqa: E402

SERVING_DB = ROOT / "data/serving/serving_v1.sqlite"
needs_db = pytest.mark.skipif(not SERVING_DB.exists(), reason="serving DB not built (python scripts/build_serving_db.py)")
APP_TABLES = {"orgs", "users", "user_roles", "requisitions", "requisition_items", "requisition_status_log", "people",
              "recognition_events", "consent", "candidate_labels", "intro_requests", "engagement_metrics",
              "org_standard_skills", "user_access"}   # user_access: 0008 (auth-approval)


def tables(p):
    """Tables of the store (SQLite file or its Postgres schema, by DB_BACKEND)."""
    c = state.connect(p)
    try:
        if state.backend() == "sqlite":
            return {r[0] for r in c.execute("select name from sqlite_master where type = 'table'")}
        return {r[0] for r in c.execute("select tablename from pg_tables where schemaname = ?", (state.pg_schema(p),))}
    finally:
        c.close()


def db_errors():
    """Database errors of the backend under test."""
    if state.backend() == "sqlite":
        return sqlite3.Error
    import psycopg
    return psycopg.Error


# ---------------------------------------------------------------- migrations
def test_migrations_apply_in_order_then_noop(tmp_path):
    p = tmp_path / "a.sqlite"
    assert state.migrate(p) == ["0001_app_core", "0002_requisitions", "0003_people_sample", "0004_engagement_sample",
                                "0005_company_standard", "0006_v13_statuses_details",
                                "0007_employee_persona", "0008_user_access"]
    assert state.migrate(p) == []
    assert APP_TABLES | {"schema_migrations"} == tables(p)


def test_0005_upgrades_a_1_0_store_and_keeps_its_rows(tmp_path):
    """A store made with 0001-0004 (API 1.0.0) gets 0005 on the next migrate; its rows stay, user_note is empty."""
    old = tmp_path / "mig"
    old.mkdir()
    for f in state.MIGRATIONS.glob("000[1-4]_*.sql"):
        shutil.copy(f, old / f.name)
    p = tmp_path / "a.sqlite"
    state.migrate(p, old)
    t = state.now()                                      # a valid time on both backends
    c = state.connect(p)
    c.execute("insert into orgs values ('o', 'O', 'sample', ?)", (t,))
    c.execute("insert into users values ('u', 'o', 'U', null, 'sample', ?)", (t,))
    c.execute("insert into requisitions values ('q', 'o', 'u', 'T', 'r', 'all', 'v1', 'Draft', 1, 'user', ?, ?)", (t, t))
    c.execute("insert into requisition_items values ('i', 'q', 'skill', 's', 'added_by_user', 'added_by_user', "
              "'old text', 0)")
    c.commit()
    c.close()
    assert state.migrate(p) == ["0005_company_standard", "0006_v13_statuses_details",
                                  "0007_employee_persona", "0008_user_access"]  # 0006-0008: API 1.3-1.4
    c = state.connect(p)
    assert [tuple(r) for r in c.execute("select reason, user_note from requisition_items").fetchall()] ==         [("old text", None)]
    c.close()


def test_edited_migration_stops_the_runner(tmp_path):
    mig = tmp_path / "mig"
    shutil.copytree(state.MIGRATIONS, mig)
    p = tmp_path / "a.sqlite"
    state.migrate(p, mig)
    f = mig / "0001_app_core.sql"
    f.write_text(f.read_text(encoding="utf-8") + "\n-- edited\n", encoding="utf-8")
    with pytest.raises(state.MigrationError):
        state.migrate(p, mig)


def test_line_endings_do_not_change_the_hash(tmp_path):
    mig = tmp_path / "mig"
    shutil.copytree(state.MIGRATIONS, mig)
    p = tmp_path / "a.sqlite"
    state.migrate(p, mig)
    for f in mig.glob("*.sql"):
        f.write_bytes(f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert state.migrate(p, mig) == []


def test_failed_migration_rolls_back(tmp_path):
    mig = tmp_path / "mig"
    shutil.copytree(state.MIGRATIONS, mig)
    (mig / "0099_bad.sql").write_text("create table ok_t (a text);\ncreate table broken (;\n", encoding="utf-8")
    p = tmp_path / "a.sqlite"
    with pytest.raises(db_errors()):
        state.migrate(p, mig)
    assert "ok_t" not in tables(p)
    c = state.connect(p)
    assert "0099_bad" not in {r[0] for r in c.execute("select version from schema_migrations")}
    c.close()


def test_migrations_stay_postgres_compatible():
    for f in sorted(state.MIGRATIONS.glob("*.sql")):
        t = "\n".join(l for l in f.read_text(encoding="utf-8").lower().splitlines() if not l.lstrip().startswith("--"))
        for bad in ("autoincrement", "rowid", "pragma", "without rowid", "datetime(", "strftime", "jsonb", "[]"):
            assert bad not in t, (f.name, bad)
        assert not re.search(r"\b(timestamp|timestamptz|datetime)\b", t), f"{f.name}: use {{TS}} for times"
        assert re.match(r"^\d{4}_[a-z0-9_]+\.sql$", f.name)


# ---------------------------------------------------------------- frozen migrations (pushed 2026-12-05)
def test_frozen_manifest_covers_0001_to_0005_and_matches_the_files():
    import json
    fz = json.loads((state.MIGRATIONS / "FROZEN.json").read_text(encoding="utf-8"))["frozen"]
    assert set(fz) >= {"0001_app_core", "0002_requisitions", "0003_people_sample", "0004_engagement_sample",
                       "0005_company_standard"}
    state.check_frozen()                                     # the committed files are unchanged


def test_edited_frozen_migration_refused_even_on_a_fresh_database(tmp_path):
    mig = tmp_path / "mig"
    shutil.copytree(state.MIGRATIONS, mig)
    f = mig / "0002_requisitions.sql"
    f.write_text(f.read_text(encoding="utf-8").replace("length(title) between 1 and 200",
                                                       "length(title) between 1 and 300"), encoding="utf-8")
    with pytest.raises(state.MigrationError, match="frozen"):
        state.migrate(tmp_path / "fresh.sqlite", mig)
    assert not (tmp_path / "fresh.sqlite").exists()


def test_missing_frozen_migration_refused(tmp_path):
    mig = tmp_path / "mig"
    shutil.copytree(state.MIGRATIONS, mig)
    (mig / "0003_people_sample.sql").unlink()
    with pytest.raises(state.MigrationError, match="missing"):
        state.migrate(tmp_path / "fresh.sqlite", mig)


def test_change_after_freeze_goes_in_a_new_migration(tmp_path):
    mig = tmp_path / "mig"
    shutil.copytree(state.MIGRATIONS, mig)
    p = tmp_path / "a.sqlite"
    state.migrate(p, mig)
    (mig / "0005_example.sql").write_text("alter table people add column team text;\n", encoding="utf-8")
    assert state.migrate(p, mig) == ["0005_example"]
