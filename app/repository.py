"""Repository layer: the API reads only through this interface. The serving data is read-only per release, so it is
loaded into memory once at startup and every method is a pure lookup. Two sources, one loader (TableRepository._load):
- SQLiteRepository: data/serving/serving_v1.sqlite (built by scripts/build_serving_db.py; DB_BACKEND=sqlite).
- SupabaseRepository: the same tables in Postgres schema SERVING_SCHEMA (default serving), loaded by
  scripts/load_supabase.py with a hidden row-order column _ord, so both give identical frames (DB_BACKEND=supabase).
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Protocol

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data/serving/serving_v1.sqlite"


def truthy(s: pd.Series) -> pd.Series:
    """SQLite keeps booleans as 0/1 or as the text True/False, depending on the source column."""
    return s.astype(str).isin(["1", "True", "true", "1.0"])


class Repository(Protocol):
    def settings(self) -> dict: ...
    def roles(self) -> pd.DataFrame: ...
    def cells(self, role_group: str) -> pd.DataFrame: ...
    def role_group_stats(self, role_group: str, seniority: str) -> pd.DataFrame: ...
    def representatives(self, role_group: str) -> pd.DataFrame: ...
    def iwas(self) -> pd.DataFrame: ...
    def role_links(self, role_group: str, seniority: str) -> pd.DataFrame: ...
    def cross_links(self) -> pd.DataFrame: ...
    def role_skill_stats(self, role_group: str, seniority: str) -> pd.DataFrame: ...
    def skills(self) -> pd.DataFrame: ...
    def evidence(self, skill_id: str, role_group: str) -> str | None: ...
    def titles(self) -> pd.DataFrame: ...
    def tasks(self) -> pd.DataFrame: ...
    def task_role_iwa(self, role_group: str) -> dict: ...
    def vectors(self, kind: str) -> tuple[list[str], np.ndarray]: ...


TABLES = ["settings", "roles", "role_cells", "role_group_stats", "group_representatives", "iwas",
          "role_group_skill_stats", "group_skill_stats", "role_skill_stats", "skills", "skill_evidence", "titles",
          "tasks", "task_role_iwa", "vectors"]


class TableRepository:
    """Loads the read-side tables into memory once (the data is small); every method is a pure lookup."""

    def _load(self, rd):
        self._settings = dict(rd("settings").itertuples(index=False))
        self._roles, self._cells = rd("roles"), rd("role_cells")
        self._rgs = {k: d.reset_index(drop=True) for k, d in rd("role_group_stats").groupby(["role_group", "seniority"])}
        self._reps = {k: d.reset_index(drop=True) for k, d in rd("group_representatives").groupby("role_group")}
        self._iwas = rd("iwas").set_index("iwa_id")
        rl = rd("role_group_skill_stats")
        rl = rl[truthy(rl.shown)]
        self._rl = {k: d.reset_index(drop=True) for k, d in rl.groupby(["role_group", "seniority"])}
        cl = rd("group_skill_stats")
        self._cl = cl[truthy(cl.shown)].reset_index(drop=True)
        self._rss = {k: d.reset_index(drop=True) for k, d in rd("role_skill_stats").groupby(["role_group", "seniority"])}
        self._skills = rd("skills").set_index("skill_id", drop=False)
        ev = rd("skill_evidence")
        self._ev = dict(zip(zip(ev.skill_id, ev.role_group), ev.quote))
        self._titles, self._tasks = rd("titles"), rd("tasks")
        tri = rd("task_role_iwa")
        self._tri = {k: dict(zip(d.group_id, d.iwa_id)) for k, d in tri.groupby("role_group")}
        v = rd("vectors")
        self._vec = {k: (list(d.key), np.vstack([np.frombuffer(b, dtype=np.float32) for b in d.vec]))
                     for k, d in v.groupby("kind")}
        self.config = json.loads(self._settings["config"])

    def settings(self):
        return self._settings

    def roles(self):
        return self._roles

    def cells(self, role_group):
        return self._cells[self._cells.role_group == role_group]

    def role_group_stats(self, role_group, seniority):
        return self._rgs.get((role_group, seniority), pd.DataFrame())

    def representatives(self, role_group):
        return self._reps.get(role_group, pd.DataFrame())

    def iwas(self):
        return self._iwas

    def role_links(self, role_group, seniority):
        return self._rl.get((role_group, seniority), pd.DataFrame(columns=["iwa_id", "skill_id", "support", "lift"]))

    def cross_links(self):
        return self._cl

    def role_skill_stats(self, role_group, seniority):
        return self._rss.get((role_group, seniority), pd.DataFrame())

    def skills(self):
        return self._skills

    def evidence(self, skill_id, role_group):
        return self._ev.get((skill_id, role_group)) or self._ev.get((skill_id, "all"))

    def titles(self):
        return self._titles

    def tasks(self):
        return self._tasks

    def task_role_iwa(self, role_group):
        return self._tri.get(role_group, {})

    def vectors(self, kind):
        return self._vec[kind]


class SQLiteRepository(TableRepository):
    def __init__(self, path: Path | str | None = None):
        path = Path(path or os.getenv("SERVING_DB", DEFAULT_DB))
        if not path.exists():
            raise FileNotFoundError(f"{path} not found: run python scripts/build_serving_db.py")
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as c:
            self._load(lambda t: pd.read_sql(f"select * from {t}", c))


def read_pg_table(c, schema: str, t: str) -> pd.DataFrame:
    """A serving table from Postgres as pandas reads it from SQLite: same columns, same row order (_ord dropped)."""
    cur = c.execute(f'select * from "{schema}"."{t}" order by _ord')
    cols = [d.name for d in cur.description]
    df = pd.DataFrame([tuple(r) for r in cur.fetchall()], columns=cols)
    df = df.drop(columns="_ord")
    for col, typ in c.execute("select column_name, data_type from information_schema.columns "
                              "where table_schema = %s and table_name = %s", (schema, t)).fetchall():
        if col == "_ord":
            continue
        if typ in ("bigint", "integer"):
            df[col] = df[col].astype("int64") if df[col].notna().all() else df[col].astype("float64")
        elif typ == "double precision":
            df[col] = df[col].astype("float64")
        elif typ == "bytea":
            df[col] = df[col].map(lambda b: bytes(b) if b is not None else None)
    return df


class SupabaseRepository(TableRepository):
    """The same tables from Supabase (schema SERVING_SCHEMA), read once at startup over one direct connection."""

    def __init__(self, schema: str | None = None):
        import psycopg
        from app import pg
        schema = pg.check_schema(schema or os.getenv("SERVING_SCHEMA", "serving"))
        with psycopg.connect(pg.url(), connect_timeout=20) as c:
            c.execute("set default_transaction_read_only = on")
            if not c.execute("select 1 from pg_namespace where nspname = %s", (schema,)).fetchone():
                raise RuntimeError(f"schema {schema} not in Supabase: run python scripts/load_supabase.py --serving")
            self._load(lambda t: read_pg_table(c, schema, t))


# ------------------------------------------------- DB_BACKEND=supabase: local cache per release (Supabase egress)
# The free tier limits egress (5 GB a month). A full load (SupabaseRepository) sends ~372k rows, ~97 MB, at every
# start. So at startup the API reads only the one-row table serving.release (a few KB with the connection) and checks
# that its sqlite_sha256 equals the local copy of the same release (data/serving/serving_v1.sqlite, SERVING_DB).
# Match: the API serves from the local file. No row, no file or a different checksum: the API stops with the reason.
# It never falls back silently: a full load from Supabase needs SERVING_FULL_LOAD=1 (the explicit flag; uvicorn has
# no app flags). The app state stays live in Supabase.

class ServingReleaseMismatch(RuntimeError):
    pass


def file_sha256(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_release(schema: str | None = None) -> dict:
    """The one row of <schema>.release from Supabase (taxonomy_version, sqlite_sha256). A few KB of egress."""
    import psycopg
    from app import pg
    schema = pg.check_schema(schema or os.getenv("SERVING_SCHEMA", "serving"))
    with psycopg.connect(pg.url(), connect_timeout=20) as c:
        c.execute("set default_transaction_read_only = on")
        row = c.execute(f'select taxonomy_version, sqlite_sha256 from "{schema}".release').fetchone()
    if row is None:
        raise LookupError(f"{schema}.release has no row")
    return {"taxonomy_version": row[0], "sqlite_sha256": row[1]}


def full_load_allowed() -> bool:
    return os.getenv("SERVING_FULL_LOAD", "").strip() == "1"


def cached_supabase_repository(path: Path | str | None = None, schema: str | None = None) -> TableRepository:
    """DB_BACKEND=supabase or postgres read side: the local release file, checked against serving.release (see above)."""
    db = "Postgres" if os.getenv("DB_BACKEND", "").strip().lower() == "postgres" else "Supabase"
    path = Path(path or os.getenv("SERVING_DB", DEFAULT_DB))
    fix = ("Fix: put the current release file at SERVING_DB (default data/serving/serving_v1.sqlite; it must match "
           "Supabase serving.release), or start once with SERVING_FULL_LOAD=1 to load all serving tables from Supabase "
           "(~97 MB of egress).")
    try:
        rel = read_release(schema)
    except Exception as e:
        if full_load_allowed():
            return SupabaseRepository(schema)
        raise ServingReleaseMismatch(f"STOP: cannot read serving.release from {db} ({type(e).__name__}: "
                                     f"{str(e)[:120]}). No full load without SERVING_FULL_LOAD=1. {fix}") from None
    if not path.exists():
        problem = f"the local release file {path} is missing"
    else:
        local = file_sha256(path)
        problem = None if local == rel["sqlite_sha256"] else (
            f"checksum mismatch: local {path.name} sha256 {local[:12]}… vs {db} serving.release "
            f"{rel['taxonomy_version']} sha256 {rel['sqlite_sha256'][:12]}…")
    if problem is None:
        r = SQLiteRepository(path)
        r.source = f"local cache {path.name}, matches {db} release {rel['taxonomy_version']} ({rel['sqlite_sha256'][:12]}…)"
        return r
    if full_load_allowed():
        return SupabaseRepository(schema)
    raise ServingReleaseMismatch(f"STOP: {problem}. No full load without SERVING_FULL_LOAD=1. {fix}")
