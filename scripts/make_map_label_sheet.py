"""Blinded label sheet for the task group -> skill map (plan: reports/integration/map_eval_plan.md, section 2).
Free, local. Run once; refuses to overwrite a sheet that already exists (labels may be in it).

  python scripts/make_map_label_sheet.py
  -> reports/integration/map_label_sheet.csv  (row_id, role, task_group, skill, label: empty)   <- label this
  -> reports/integration/map_label_key.csv    (answer key: real/decoy, link scope, rank, IDs)  <- do NOT open

Real rows: from the full-data top-5 lists (reports/integration/map_stability_skills.csv), sampled per (link scope,
rank) cell, round-robin across role groups. Decoys: for a sampled (role, IWA group), a random skill mentioned in >= 3
postings of the role group with no explicit link to that IWA group in that role. Seed 20261211; rows shuffled.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
OUT = ROOT / "reports/integration"
SHEET, KEY = OUT / "map_label_sheet.csv", OUT / "map_label_key.csv"
SEED = 20261211
# (link scope, rank) -> rows; role-level links are few and mostly rank 1 (pool: 72/16/7/4/4)
CELLS = {("role", 1): 20, ("role", 2): 10, ("role", 3): 4, ("role", 4): 4, ("role", 5): 4,
         ("all_roles", 1): 9, ("all_roles", 2): 9, ("all_roles", 3): 9, ("all_roles", 4): 8, ("all_roles", 5): 8}
N_DECOYS = 15


def round_robin(pool: pd.DataFrame, n: int, rng) -> pd.DataFrame:
    """n rows, one role group at a time (random role order, random row within a role)."""
    by = {r: list(rng.permutation(d.index)) for r, d in pool.groupby("role_group")}
    order, picked = list(rng.permutation(sorted(by))), []
    while len(picked) < n and any(by.values()):
        for r in order:
            if by[r] and len(picked) < n:
                picked.append(by[r].pop())
    return pool.loc[picked]


def main():
    if SHEET.exists():
        sys.exit(f"STOP: {SHEET} exists (it may hold labels); delete it on purpose to rebuild")
    import map_stability as MS
    rng = np.random.default_rng(SEED)
    sk = pd.read_csv(OUT / "map_stability_skills.csv", dtype={"skill_id": str})
    real = pd.concat([round_robin(sk[(sk.link_scope == s) & (sk["rank"] == k)], n, rng) for (s, k), n in CELLS.items()])
    real = real.assign(kind="real")

    posts, tk, lk, m_all = MS.load()
    ex = lk[lk.link_type == "explicit"].merge(tk[["task_id", "group_id"]], on="task_id")
    names = m_all.drop_duplicates("skill_id").set_index("skill_id").skill_name
    units = real.drop_duplicates(["role_group", "iwa_id"])
    units = units.loc[rng.permutation(units.index)]
    decoys, used_roles = [], {}
    for u in units.itertuples():
        if len(decoys) == N_DECOYS:
            break
        if used_roles.get(u.role_group, 0) >= 2:               # spread decoys across roles
            continue
        rp = set(posts.posting_id[posts.role_group == u.role_group])
        cnt = m_all[m_all.posting_id.isin(rp)].drop_duplicates(["posting_id", "skill_id"]).skill_id.value_counts()
        linked = set(ex.skill_id[ex.posting_id.isin(rp) & (ex.group_id == u.iwa_id)])
        cand = sorted(s for s in cnt[cnt >= 3].index if s not in linked)
        if not cand:
            continue
        s = cand[rng.integers(len(cand))]
        decoys.append({"role_group": u.role_group, "iwa_id": u.iwa_id, "iwa": u.iwa, "skill_id": s,
                       "skill_name": names[s], "kind": "decoy", "link_scope": "", "rank": "",
                       "stays_in_top5_share": ""})
        used_roles[u.role_group] = used_roles.get(u.role_group, 0) + 1
    rows = pd.concat([real, pd.DataFrame(decoys)], ignore_index=True)
    rows = rows.loc[rng.permutation(len(rows))].reset_index(drop=True)
    rows["row_id"] = [f"M{i + 1:03d}" for i in range(len(rows))]
    rows[["row_id", "role_group", "iwa", "skill_name"]].rename(
        columns={"role_group": "role", "iwa": "task_group", "skill_name": "skill"}).assign(label="").to_csv(
        SHEET, index=False, encoding="utf-8-sig")
    rows[["row_id", "kind", "link_scope", "rank", "role_group", "iwa_id", "skill_id", "skill_name"]].to_csv(
        KEY, index=False, encoding="utf-8")
    print(SHEET, len(rows), "rows:", (rows.kind == "real").sum(), "real,", (rows.kind == "decoy").sum(), "decoys")
    print(rows.groupby(["kind", "link_scope"]).size().to_string())
    print("roles:", rows.role_group.value_counts().to_dict())


if __name__ == "__main__":
    main()
