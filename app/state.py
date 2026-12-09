"""App-state store (write side), separate from the read-side serving data, so that scripts/build_serving_db.py
(which replaces data/serving/serving_v1.sqlite) never touches it.

Backend (env DB_BACKEND, read at use, no code change): "supabase" (default) = Postgres schema APP_STATE_SCHEMA
(default app_state) through app/pg.py; "postgres" = the same code on any other Postgres (DATABASE_URL, e.g. Azure
Database for PostgreSQL; never a Supabase host); "sqlite" (fallback, no network) = the file APP_STATE_DB. Same code paths: the
API, the seeder and the reset call connect() / migrate() here. SQLite-only settings (WAL, busy timeout) run only on
sqlite. Tests on supabase set APP_STATE_PG_PER_PATH=1: every store path gets its own throwaway schema (t_<hash>), so a
test never touches the shared app_state schema (tests/conftest.py drops them).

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
BACKENDS = ("supabase", "postgres", "sqlite")
PG_BACKENDS = ("supabase", "postgres")
_seen: set[str] = set()
made_schemas: set[str] = set()          # test schemas created by this process (tests/conftest.py drops them)


class MigrationError(RuntimeError):
    pass


def db_path() -> Path:
    return Path(os.getenv("APP_STATE_DB", DEFAULT_DB))


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def backend() -> str:
    b = os.getenv("DB_BACKEND", "supabase").strip().lower() or "supabase"
    if b not in BACKENDS:
        raise RuntimeError(f"DB_BACKEND={b!r}: use one of {BACKENDS}")
    return b


def is_pg() -> bool:
    """True on a Postgres backend (supabase or postgres): same code paths, only the connection string differs."""
    return backend() in PG_BACKENDS


def pg_schema(path: Path | str | None = None) -> str:
    """The Postgres schema of a store: APP_STATE_SCHEMA (default app_state_v2 on branch ui-integration-v2); per path
    only in tests. API 1.3.0 adds migration 0006, which API 1.2.0 (branch ui-integration, the current demo and its
    deployment) cannot run on: its inserts are positional. So v2 never touches the shared schema app_state until the
    team switches the demo to v2 (then set APP_STATE_SCHEMA=app_state, or change this default)."""
    if os.getenv("APP_STATE_PG_PER_PATH") == "1":
        import hashlib
        return "t_" + hashlib.sha1(str(Path(path or db_path()).resolve()).lower().encode()).hexdigest()[:12]
    return os.getenv("APP_STATE_SCHEMA", "app_state_v2")


def exists(path: Path | str | None = None) -> bool:
    """The store is set up (migrations table present)."""
    if backend() == "sqlite":
        return Path(path or db_path()).exists()
    from app import pg
    schema = pg_schema(path)
    if schema in _seen:                      # one round trip saved per request (the network is ~90 ms away)
        return True
    c = pg.connect("public")
    try:
        ok = c.execute("select 1 from pg_tables where schemaname = ? and tablename = 'schema_migrations'",
                       (schema,)).fetchone() is not None
    finally:
        c.rollback()
        c.close()
    if ok:
        _seen.add(schema)
    return ok


def connect(path: Path | str | None = None):
    if is_pg():
        from app import pg
        return pg.connect(pg_schema(path))
    return connect_sqlite(path)


def connect_sqlite(path: Path | str | None = None) -> sqlite3.Connection:
    # one connection per request (FastAPI threadpool). Hard-case load test (20 users): "database is locked" 500s with the
    # default 5 s wait and rollback journal. WAL lets readers and the writer run together; writers wait up to 30 s.
    c = sqlite3.connect(path or db_path(), check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("pragma busy_timeout = 30000")
    c.execute("pragma journal_mode = wal")
    c.execute("pragma foreign_keys = on")
    return c


def render(sql: str, dialect: str = "sqlite") -> str:
    """Placeholders ({TS}) per dialect, and (since 0006) blocks between "-- sqlite-only begin/end" or
    "-- postgres-only begin/end" kept only for that dialect."""
    out, skip = [], None
    for line in sql.splitlines():
        s = line.strip().lower()
        for d in ("sqlite", "postgres"):
            if s == f"-- {d}-only begin":
                skip = d != dialect
            elif s == f"-- {d}-only end":
                skip = None
        if not skip:
            out.append(line)
    sql = "\n".join(out)
    for k, v in DIALECT[dialect].items():
        sql = sql.replace(k, v)
    return sql


FK_OFF = "-- requires: foreign_keys_off"   # SQLite table rebuilds (0006): foreign keys off, checked before commit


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
    dialect = "postgres" if is_pg() else "sqlite"
    ready = False
    if dialect == "postgres":
        from app import pg
        schema = pg_schema(path)
        ready = exists(path)                 # set up already: no CREATE needed (the API's own user has no CREATE right)
        if not ready:
            c0 = pg.connect("public")
            try:
                c0.execute(f'create schema if not exists "{pg.check_schema(schema)}"')
                c0.commit()
            finally:
                c0.close()
        if os.getenv("APP_STATE_PG_PER_PATH") == "1":
            made_schemas.add(schema)
    else:
        path = Path(path or db_path())
        path.parent.mkdir(parents=True, exist_ok=True)
    c = connect(path)
    try:
        if not ready:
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
            text = f.read_text(encoding="utf-8")
            fk_off = dialect == "sqlite" and FK_OFF in text
            if fk_off:
                c.execute("pragma foreign_keys = off")      # outside the transaction (SQLite ignores it inside)
            try:
                c.execute("begin")
                body = "\n".join(l for l in render(text, dialect).splitlines() if not l.lstrip().startswith("--"))
                for stmt in body.split(";"):
                    if stmt.strip():
                        c.execute(stmt)
                if fk_off and c.execute("pragma foreign_key_check").fetchall():
                    raise MigrationError(f"{f.name} left rows whose foreign keys do not match")
                c.execute("insert into schema_migrations values (?, ?, ?)", (f.stem, sha, now()))
                c.execute("commit")
            except Exception:
                c.execute("rollback")
                raise
            finally:
                if fk_off:
                    c.execute("pragma foreign_keys = on")
            applied.append(f.stem)
        if dialect == "postgres" and applied:     # new tables: lock them down (pg.secure_schema); needs the owner
            from app import pg
            pg.secure_schema(c, schema)
            c.commit()
        return applied
    finally:
        c.close()


def truncate_pg_schema(schema: str) -> list[str]:
    """Empty every app-state table of the schema except schema_migrations (reset on DB_BACKEND=postgres: the API's own
    user has TRUNCATE but not DROP). Migrations insert no rows of their own, so this plus the seed equals a fresh store."""
    from app import pg
    if schema in ("serving", "public") or schema.startswith(("pg_", "auth", "storage")):
        raise RuntimeError(f"refusing to empty schema {schema!r}")
    c = pg.connect(pg.check_schema(schema))
    try:
        tabs = [r[0] for r in c.execute("select tablename from pg_tables where schemaname = ? "
                                         "and tablename <> 'schema_migrations' order by tablename", (schema,))]
        if tabs:
            c.execute("truncate table " + ", ".join(f'"{schema}"."{t}"' for t in tabs) + " restart identity cascade")
        c.commit()
        return tabs
    finally:
        c.close()


def drop_pg_schema(schema: str) -> None:
    """Drop a Postgres app-state schema (reset or test cleanup). Never the serving schema."""
    from app import pg
    if schema in ("serving", "public") or schema.startswith(("pg_", "auth", "storage")):
        raise RuntimeError(f"refusing to drop schema {schema!r}")
    c = pg.connect("public")
    try:
        c.execute(f'drop schema if exists "{pg.check_schema(schema)}" cascade')
        c.commit()
        _seen.discard(schema)
    finally:
        c.close()
