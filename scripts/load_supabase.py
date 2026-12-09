"""Load the current serving release and the app-state sample seed into Supabase. Repeatable, free, no paid calls.

  python scripts/load_supabase.py --serving [--replace]        # schema serving from data/serving/serving_v1.sqlite
  python scripts/load_supabase.py --app-state --confirm-shared # schema app_state: migrations + sample seed (= reset)
  python scripts/load_supabase.py --verify                     # row counts + checksums, SQLite vs Supabase

Serving: the 15 tables the API reads (app/repository.py TABLES), same columns and types (INTEGER -> bigint, REAL ->
double precision, TEXT -> text, raw bytes -> bytea), plus a hidden _ord column (row order of the SQLite file), so the
API builds identical frames on both backends. Plus serving.release (taxonomy version, sha256 of the SQLite file, load
time). Read-only per release: --replace drops and reloads the whole schema.
App state: the same migrations as SQLite (sql/migrations, FROZEN.json hash check) in schema app_state, then the sample
seed. The Supabase data is shared by the whole team, so this refuses without --confirm-shared.
Security (both schemas): row-level security on every table, no policies, no rights for anon / authenticated.
Verify: row counts per table equal SQLite, and a checksum of every serving table as the API loads it (values, column
types, row order) matches. Results: reports/integration/supabase_load.json (numbers only).
The connection string comes from env SUPABASE_DB_URL or the secrets file (src/env_file.py); it is never printed.
Other Postgres (e.g. Azure Database for PostgreSQL): set DB_BACKEND=postgres and DATABASE_URL (an admin user); then
no Supabase flag is needed, the app-state schema is APP_STATE_SCHEMA (default app_state_v2) and the results go to
reports/integration/postgres_load.json. Always loaded from the local files only, never copied out of Supabase.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import pg  # noqa: E402
from app.repository import DEFAULT_DB, TABLES, read_pg_table  # noqa: E402

SCHEMA = "serving"
OUT = ROOT / "reports/integration/supabase_load.json"
OUT_PG = ROOT / "reports/integration/postgres_load.json"


def app_schema() -> str:
    """The app-state schema to check: app_state on Supabase (as before), APP_STATE_SCHEMA on generic Postgres."""
    from app import state
    return state.pg_schema() if os.getenv("DB_BACKEND", "").strip().lower() == "postgres" else "app_state"
PG_TYPE = {"INTEGER": "bigint", "REAL": "double precision", "TEXT": "text"}


def sqlite_db() -> Path:
    return Path(os.getenv("SERVING_DB", DEFAULT_DB))


def file_sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def frame_sum(df: pd.DataFrame) -> str:
    """Checksum of a frame as the API sees it: column names, dtypes, values in row order (bytes as hex)."""
    h = hashlib.sha256()
    h.update(json.dumps([[c, str(t)] for c, t in df.dtypes.items()]).encode())
    d = df.copy()
    for c in d.columns:
        if d[c].dtype == object and d[c].map(lambda v: isinstance(v, (bytes, bytearray))).any():
            d[c] = d[c].map(lambda v: v.hex() if isinstance(v, (bytes, bytearray)) else v)
    h.update(d.to_csv(index=False, lineterminator="\n").encode())
    return h.hexdigest()


def columns(c: sqlite3.Connection, t: str) -> list[tuple[str, str]]:
    """(name, Postgres type) per column; a declared-TEXT column that holds bytes becomes bytea."""
    out = []
    for _, name, decl, *_ in c.execute(f"pragma table_info({t})"):
        typ = PG_TYPE.get((decl or "").upper())
        if typ is None:
            raise SystemExit(f"STOP: {t}.{name} has declared type {decl!r}: add it to PG_TYPE")
        if typ == "text" and c.execute(f"select 1 from {t} where typeof({name}) = 'blob' limit 1").fetchone():
            typ = "bytea"
        out.append((name, typ))
    return out


def load_serving(replace: bool) -> dict:
    src = sqlite_db()
    if not src.exists():
        raise SystemExit(f"STOP: {src} not found")
    import psycopg
    s = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    settings = dict(s.execute("select key, value from settings").fetchall())
    with psycopg.connect(pg.url(), connect_timeout=30) as c:
        if c.execute("select 1 from pg_namespace where nspname = %s", (SCHEMA,)).fetchone():
            if not replace:
                raise SystemExit(f"STOP: schema {SCHEMA} exists; use --replace to drop and reload it")
            c.execute(f'drop schema "{SCHEMA}" cascade')
        c.execute(f'create schema "{SCHEMA}"')
        counts = {}
        for t in TABLES:
            cols = columns(s, t)
            ddl = ", ".join(f'"{n}" {typ}' for n, typ in cols)
            c.execute(f'create table "{SCHEMA}"."{t}" (_ord bigint primary key, {ddl})')
            names = ", ".join(["_ord", *(f'"{n}"' for n, _ in cols)])
            n = 0
            with c.cursor().copy(f'COPY "{SCHEMA}"."{t}" ({names}) FROM STDIN') as cp:
                for i, row in enumerate(s.execute(f"select * from {t} order by rowid")):
                    cp.write_row((i, *row))
                    n += 1
            counts[t] = n
            print(f"  {SCHEMA}.{t}: {n:,} rows")
        c.execute(f'create table "{SCHEMA}".release (taxonomy_version text not null, provenance text not null, '
                  f'sqlite_sha256 text not null, loaded_at timestamptz not null)')
        c.execute(f'insert into "{SCHEMA}".release values (%s, %s, %s, now())',
                  (settings["taxonomy_version"], settings["provenance"], file_sha(src)))
        conn = pg.Conn(None, c)
        secured = pg.secure_schema(conn, SCHEMA)
        c.commit()
    return {"tables": counts, "secured": sorted(secured)}


def verify() -> dict:
    import psycopg
    src = sqlite_db()
    s = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    out, ok = {}, True
    with psycopg.connect(pg.url(), connect_timeout=30) as c:
        c.execute("set default_transaction_read_only = on")
        rel = c.execute(f'select taxonomy_version, sqlite_sha256 from "{SCHEMA}".release').fetchone()
        for t in TABLES:
            a = pd.read_sql(f"select * from {t}", s)
            b = read_pg_table(c, SCHEMA, t)
            sa, sb = frame_sum(a), frame_sum(b)
            out[t] = {"sqlite_rows": len(a), "supabase_rows": len(b), "checksum_match": sa == sb,
                      "checksum": sa[:16]}
            ok &= len(a) == len(b) and sa == sb
        app, a_s = {}, pg.check_schema(app_schema())
        if c.execute("select 1 from pg_namespace where nspname = %s", (a_s,)).fetchone():
            for (t,) in c.execute("select tablename from pg_tables where schemaname = %s order by 1", (a_s,)).fetchall():
                app[t] = c.execute(f'select count(*) from "{a_s}"."{t}"').fetchone()[0]
        rls = c.execute("select n.nspname, c.relname, c.relrowsecurity from pg_class c join pg_namespace n "
                        "on n.oid = c.relnamespace where c.relkind = 'r' and n.nspname in ('serving', %s)", (a_s,)
                        ).fetchall()
        pol = c.execute("select count(*) from pg_policies where schemaname in ('serving', %s)", (a_s,)).fetchone()[0]
    return {"serving": out, "serving_all_match": ok, "release_sqlite_sha256_matches": rel[1] == file_sha(src),
            "taxonomy_version": rel[0], "app_state_rows": app,
            "rls": {"tables": len(rls), "with_rls": sum(bool(r[2]) for r in rls), "policies": pol}}


def rows_sum(rows) -> str:
    """Order-free checksum of table rows (values as the app sees them)."""
    return hashlib.sha256(chr(10).join(sorted(repr(tuple(r)) for r in rows)).encode()).hexdigest()


def app_state_sums_supabase() -> dict:
    a_s = app_schema()
    c = pg.connect(a_s)
    try:
        tabs = [r[0] for r in c.execute("select tablename from pg_tables where schemaname = ?", (a_s,))]
        return {t: rows_sum(c.execute(f'select * from "{t}"').fetchall()) for t in sorted(tabs)
                if t != "schema_migrations"}
    finally:
        c.rollback()
        c.close()


def app_state_counts_sqlite() -> dict:
    """Row counts (and checksums, key "_sums") of a fresh SQLite seed (temp file), to compare with Supabase."""
    import tempfile
    import reset_demo
    from app import state
    with tempfile.TemporaryDirectory() as d:
        old = os.environ.get("DB_BACKEND")
        os.environ["DB_BACKEND"] = "sqlite"
        try:
            p = Path(d) / "app_state_v1.sqlite"
            reset_demo.reset(p)
            c = state.connect_sqlite(p)
            tabs = [r[0] for r in c.execute("select name from sqlite_master where type = 'table' order by 1")]
            out = {t: c.execute(f"select count(*) from {t}").fetchone()[0] for t in tabs}
            out["_sums"] = {t: rows_sum(c.execute(f"select * from {t}").fetchall()) for t in tabs
                            if t != "schema_migrations"}
            c.close()
        finally:
            if old is None:
                os.environ.pop("DB_BACKEND", None)
            else:
                os.environ["DB_BACKEND"] = old
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serving", action="store_true")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--app-state", action="store_true")
    ap.add_argument("--confirm-shared", action="store_true")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    if not (a.serving or a.app_state or a.verify):
        ap.error("give --serving, --app-state and/or --verify")
    out = OUT_PG if os.getenv("DB_BACKEND", "").strip().lower() == "postgres" else OUT
    res = json.loads(out.read_text()) if out.exists() else {}
    if a.serving:
        t = time.perf_counter()
        res["serving_load"] = {**load_serving(a.replace), "seconds": round(time.perf_counter() - t, 1),
                               "at": dt.datetime.now().isoformat(timespec="seconds")}
    if a.app_state:
        if not a.confirm_shared:
            raise SystemExit("STOP: the Supabase app state is shared by the whole team; add --confirm-shared")
        if os.getenv("DB_BACKEND", "").strip().lower() != "postgres":
            os.environ["DB_BACKEND"] = "supabase"
        import reset_demo
        res["app_state_load"] = {k: v for k, v in reset_demo.reset(confirm_shared=True).items() if k != "store"}
    if a.verify or a.serving or a.app_state:
        v = verify()
        v["app_state_sqlite_rows"] = app_state_counts_sqlite()
        sums_sqlite = v["app_state_sqlite_rows"].pop("_sums")
        v["app_state_rows_match"] = v["app_state_rows"] == v["app_state_sqlite_rows"]
        if v["app_state_rows"]:
            sums_pg = app_state_sums_supabase()
            v["app_state_checksums"] = {t: sums_pg.get(t) == sums_sqlite[t] for t in sums_sqlite}
            print(f"app_state checksums equal a fresh SQLite seed: {v['app_state_checksums']}")
        res["verify"] = v
        print(f"serving: {len(v['serving'])} tables, counts and checksums all match: {v['serving_all_match']}; "
              f"release sha256 matches the SQLite file: {v['release_sqlite_sha256_matches']}")
        print(f"app_state rows equal a fresh SQLite seed: {v['app_state_rows_match']}  {v['app_state_rows']}")
        print(f"RLS: {v['rls']}")
    out.write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    import egress_guard
    if not egress_guard.take_flag() and egress_guard.local_backend() != "postgres":   # postgres: DATABASE_URL, never Supabase
        raise SystemExit(f"STOP: Supabase load/verify (reads every serving table) uses Supabase egress. {egress_guard.WHY}")
    main()
