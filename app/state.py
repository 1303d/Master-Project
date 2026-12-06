"""App-state store (write side): a SQLite file of its own, separate from the read-side serving DB, so that
scripts/build_serving_db.py (which replaces data/serving/serving_v1.sqlite) never touches it.

Migrations: sql/migrations/NNNN_name.sql, applied in order, each in one transaction, recorded with its sha256 (line endings normalised to LF)
in schema_migrations. An applied file that was edited later stops the runner. Postgres-compatible SQL; the only dialect
token is {TS} (SQLite: text, ISO-8601 UTC; Postgres: timestamptz).
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "sql/migrations"
DEFAULT_DB = ROOT / "data/app_state/app_state_v1.sqlite"
DIALECT = {"sqlite": {"{TS}": "text"}, "postgres": {"{TS}": "timestamptz"}}


class MigrationError(RuntimeError):
    pass


def db_path() -> Path:
    return Path(os.getenv("APP_STATE_DB", DEFAULT_DB))


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    # one connection per request (FastAPI threadpool). Hard-case load test (20 users): "database is locked" 500s with the
    # default 5 s wait and rollback journal. WAL lets readers and the writer run together; writers wait up to 30 s.
    c = sqlite3.connect(path or db_path(), check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("pragma busy_timeout = 30000")
    c.execute("pragma journal_mode = wal")
    c.execute("pragma foreign_keys = on")
    return c


def render(sql: str, dialect: str = "sqlite") -> str:
    for k, v in DIALECT[dialect].items():
        sql = sql.replace(k, v)
    return sql


def file_sha(f: Path) -> str:
    return hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()  # same on CRLF checkouts


def check_frozen(folder: Path = MIGRATIONS) -> None:
    """FROZEN.json lists pushed migrations with their sha256. Any edit (or a missing file) stops the runner, on every
    database, fresh or not: a change after freezing must be a new NNNN_*.sql file."""
    fz = folder / "FROZEN.json"
    if not fz.exists():
        return
    for stem, sha in json.loads(fz.read_text(encoding="utf-8"))["frozen"].items():
        f = folder / f"{stem}.sql"
        if not f.exists():
            raise MigrationError(f"frozen migration {f.name} is missing")
        if file_sha(f) != sha:
            raise MigrationError(f"frozen migration {f.name} was edited (sha256 differs from FROZEN.json); "
                                 "revert it and add a new migration instead")


def migrate(path: Path | str | None = None, folder: Path = MIGRATIONS) -> list[str]:
    """Apply missing migrations; return the versions applied now."""
    check_frozen(folder)
    path = Path(path or db_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    c = connect(path)
    try:
        c.execute("create table if not exists schema_migrations (version text primary key, "
                  "file_sha256 text not null, applied_at text not null)")
        c.commit()
        done = dict(c.execute("select version, file_sha256 from schema_migrations").fetchall())
        applied = []
        for f in sorted(folder.glob("[0-9][0-9][0-9][0-9]_*.sql")):
            sha = file_sha(f)
            if f.stem in done:
                if done[f.stem] != sha:
                    raise MigrationError(f"{f.name} changed after it was applied (sha256 differs); "
                                         "add a new migration instead")
                continue
            try:
                c.execute("begin")
                body = "\n".join(l for l in render(f.read_text(encoding="utf-8")).splitlines()
                                 if not l.lstrip().startswith("--"))
                for stmt in body.split(";"):
                    if stmt.strip():
                        c.execute(stmt)
                c.execute("insert into schema_migrations values (?, ?, ?)", (f.stem, sha, now()))
                c.execute("commit")
            except Exception:
                c.execute("rollback")
                raise
            applied.append(f.stem)
        return applied
    finally:
        c.close()
