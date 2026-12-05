"""Repository layer: the API reads only through this interface. SQLiteRepository reads data/serving/serving_v1.sqlite
(built by scripts/build_serving_db.py). SupabaseRepository will implement the same methods on Postgres later
(docs/backend_serving_design.md); it is a stub now.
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


class SQLiteRepository:
    """Loads the read-side tables into memory once (the database is small); every method is a pure lookup."""

    def __init__(self, path: Path | str | None = None):
        path = Path(path or os.getenv("SERVING_DB", DEFAULT_DB))
        if not path.exists():
            raise FileNotFoundError(f"{path} not found: run python scripts/build_serving_db.py")
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as c:
            rd = lambda t: pd.read_sql(f"select * from {t}", c)  # noqa: E731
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


class SupabaseRepository:
    """Same interface on Supabase/Postgres (schema in docs/backend_serving_design.md). Not built yet."""

    def __init__(self, *a, **k):
        raise NotImplementedError("SupabaseRepository is planned; use SQLiteRepository")
