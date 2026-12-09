"""Postgres access for DB_BACKEND=supabase or DB_BACKEND=postgres (any other Postgres, e.g. Azure): sqlite3-style connections from a pool, so app/write.py,
app/state.py and the seeder run the same code on both backends.

- Placeholders: "?" becomes "%s". Rows behave like sqlite3.Row: row[0], row["col"], dict(row), unpacking.
- Values come back as SQLite gives them: timestamps as "YYYY-MM-DDTHH:MM:SSZ" text (UTC), dates as
  "YYYY-MM-DD", numeric as int or float.
- One pool per process; a connection's search_path follows the schema it is asked for. The connection string comes from env SUPABASE_DB_URL (a hosted
  deploy sets it) or the secrets file via src/env_file.py, loading only that name. It is never printed or logged.
  DB_BACKEND=postgres reads DATABASE_URL instead (same rules) and refuses a Supabase host: that backend never
  connects to Supabase (egress limit, Dec 2026).
- Server-side only: the browser never talks to Supabase. Every app table has row-level security on and no policy.
"""
from __future__ import annotations

import datetime as dt
import decimal
import os
import re
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_pool = None
_lock = threading.Lock()
SCHEMA_OK = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def env_name() -> str:
    """The env variable holding the connection string: DATABASE_URL on DB_BACKEND=postgres, else SUPABASE_DB_URL."""
    b = os.getenv("DB_BACKEND", "supabase").strip().lower() or "supabase"
    return "DATABASE_URL" if b == "postgres" else "SUPABASE_DB_URL"


def is_supabase_url(u: str) -> bool:
    from urllib.parse import urlsplit
    try:
        host = (urlsplit(u).hostname or "").lower()
    except ValueError:
        host = ""
    return "supabase" in host or "supabase" in u.lower().split("@")[-1]


def url() -> str:
    name = env_name()
    if not os.getenv(name, "").strip():
        sys.path.insert(0, str(ROOT / "src"))
        import env_file
        env_file.load(name, only=(name,))
    u = os.environ[name].strip()
    if name == "DATABASE_URL" and is_supabase_url(u):
        raise RuntimeError("DB_BACKEND=postgres must not point at Supabase (DATABASE_URL has a Supabase host); "
                           "use DB_BACKEND=supabase for that, with its egress rules")
    return u


def check_schema(name: str) -> str:
    if not SCHEMA_OK.match(name):
        raise ValueError(f"bad schema name {name!r}")
    return name


def conv(v):
    if isinstance(v, dt.datetime):
        return v.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(v, dt.date):
        return v.isoformat()                  # date columns: "YYYY-MM-DD", as SQLite stores them
    if isinstance(v, decimal.Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, memoryview):
        return v.tobytes()
    return v


class Row:
    """Like sqlite3.Row: index or name access, keys(), iteration over values (so dict(rows) works on 2 columns)."""
    __slots__ = ("_n", "_v")

    def __init__(self, names, values):
        self._n, self._v = names, values

    def __getitem__(self, k):
        return self._v[k] if isinstance(k, (int, slice)) else self._v[self._n.index(k)]

    def keys(self):
        return list(self._n)

    def __iter__(self):
        return iter(self._v)

    def __len__(self):
        return len(self._v)

    def __repr__(self):
        return f"Row({dict(zip(self._n, self._v))})"


def row_factory(cur):
    names = [d.name for d in cur.description] if cur.description else []
    return lambda values: Row(names, tuple(conv(v) for v in values))


def q(sql: str) -> str:
    return sql.replace("%", "%%").replace("?", "%s")


class Conn:
    """The sqlite3.Connection subset the app uses."""

    def __init__(self, pool, raw):
        self._pool, self._c = pool, raw

    def execute(self, sql, params=()):
        s = sql.strip().lower()
        if s in ("begin", "begin transaction"):
            return None                       # psycopg opens the transaction on the next statement
        if s == "commit":
            self._c.commit()
            return None
        if s == "rollback":
            self._c.rollback()
            return None
        cur = self._c.cursor(row_factory=row_factory)
        cur.execute(q(sql) if params else sql, tuple(params) if params else None)
        return cur

    def executemany(self, sql, seq):
        seq = [tuple(x) for x in seq]
        cur = self._c.cursor(row_factory=row_factory)
        if seq:
            cur.executemany(q(sql), seq)
        return cur

    def commit(self):
        self._c.commit()

    def rollback(self):
        self._c.rollback()

    def close(self):
        if self._c is not None:
            try:
                if self._c.info.transaction_status != 0:      # a read left a transaction open: end it here
                    self._c.rollback()
            finally:
                self._pool.putconn(self._c)
                self._c = None

    @property
    def raw(self):
        return self._c


def pool():
    """ONE pool per process (Supabase's session pooler allows few clients). Each connection switches its
    search_path only when the schema changes (Conn), so the demo (always app_state) pays no extra round trip."""
    global _pool
    with _lock:
        if _pool is None:
            from psycopg_pool import ConnectionPool
            _pool = ConnectionPool(url(), min_size=1, max_size=int(os.getenv("PG_POOL_MAX", "8")), open=True,
                                   kwargs={"connect_timeout": 20}, timeout=60)
        return _pool


def connect(schema: str) -> Conn:
    schema = check_schema(schema)
    p = pool()
    raw = p.getconn()
    try:
        if getattr(raw, "_app_schema", None) != schema:
            raw.execute(f'set search_path to "{schema}", extensions')
            raw.commit()
            raw._app_schema = schema
    except Exception:
        p.putconn(raw)
        raise
    return Conn(p, raw)


def close_pools():
    global _pool
    with _lock:
        if _pool is not None:
            _pool.close()
        _pool = None


def schema_exists(schema: str) -> bool:
    c = connect("public")
    try:
        return c.execute("select 1 from pg_namespace where nspname = ?", (schema,)).fetchone() is not None
    finally:
        c.rollback()
        c.close()


def secure_schema(c: Conn, schema: str) -> list[str]:
    """Supabase: row-level security on every table of the schema, no policies; anon and authenticated get no rights.
    Only the server-side role (postgres, via the pooler) reads and writes. Every server: no rights for PUBLIC on the
    schema (other Postgres, e.g. Azure: the API's own user gets explicit grants, scripts/azure_pg_setup.py).
    Returns the tables of the schema."""
    schema = check_schema(schema)
    tabs = [r[0] for r in c.execute("select tablename from pg_tables where schemaname = ?", (schema,))]
    roles = [r[0] for r in c.execute("select rolname from pg_roles where rolname in ('anon', 'authenticated')")]
    if roles:      # Supabase: its public API roles exist, so RLS with no policy shuts them out. Other Postgres (Azure)
        for t in tabs:  # has no such roles; RLS there would also hide rows from the API's own (non-owner) user, so
            c.execute(f'alter table "{schema}"."{t}" enable row level security')  # rights come from grants instead
        who = ", ".join(roles)
        c.execute(f'revoke all on all tables in schema "{schema}" from {who}')
        c.execute(f'revoke all on schema "{schema}" from {who}')
        c.execute(f'alter default privileges in schema "{schema}" revoke all on tables from {who}')
    c.execute(f'revoke all on schema "{schema}" from public')
    return tabs
