"""Stage f: map tasks to O*NET Detailed Work Activities (DWA -> IWA -> GWA). Thresholds fixed before the run.

score(task, DWA) = max(cosine(task, DWA title), cosine(task, best O*NET task statement linked to the DWA)).
Keep the top-10 DWAs per task. Assign top-1 if score >= MIN_SCORE AND score(#1) - score(#2) >= MIN_MARGIN,
else "unmatched". IWA and GWA come from the O*NET hierarchy of the assigned DWA.
Inputs: O*NET 31.0 text files ('GWAs to IWAs to DWAs.txt', 'GWAs to IWAs.txt', 'Work Activities.txt',
'Task Statements.txt', 'Tasks to DWAs.txt'). 31.0 has no 'DWA Reference' / 'IWA Reference' files; these hold the same
IDs and titles.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

MIN_SCORE, MIN_MARGIN, TOP_K = 0.60, 0.02, 10
UNMATCHED = "unmatched"


def _read(p: Path) -> pd.DataFrame:
    return pd.read_csv(p, sep="\t", dtype=str, keep_default_na=False)


def load_onet(folder: Path) -> dict:
    h = _read(folder / "GWAs to IWAs to DWAs.txt").rename(columns={
        "GWA Element ID": "gwa_id", "IWA Element ID": "iwa_id", "DWA Element ID": "dwa_id", "DWA Element Name": "dwa"})
    iwa = _read(folder / "GWAs to IWAs.txt").set_index("IWA Element ID")["IWA Element Name"]
    gwa = _read(folder / "Work Activities.txt").drop_duplicates("Element ID").set_index("Element ID")["Element Name"]
    h["iwa"], h["gwa"] = h.iwa_id.map(iwa), h.gwa_id.map(gwa)
    dwas = h.drop_duplicates("dwa_id").sort_values("dwa_id").reset_index(drop=True)
    t2d = _read(folder / "Tasks to DWAs.txt").rename(columns={"O*NET-SOC Code": "soc", "Task ID": "task_id",
                                                              "DWA Element ID": "dwa_id"})
    ts = _read(folder / "Task Statements.txt").rename(columns={"O*NET-SOC Code": "soc", "Task ID": "task_id",
                                                               "Task": "statement"})
    stm = ts[ts.task_id.isin(t2d.task_id)].drop_duplicates("task_id").sort_values("task_id").reset_index(drop=True)
    return {"dwas": dwas, "links": t2d[["soc", "task_id", "dwa_id"]], "statements": stm, "all_statements": ts}


def dwa_scores(task_vecs: np.ndarray, title_vecs: np.ndarray, stmt_vecs: np.ndarray,
               link_stmt: np.ndarray, link_dwa: np.ndarray) -> np.ndarray:
    """(n_tasks, n_dwas) score = max(title cosine, best linked-statement cosine). link_* = index pairs."""
    best = (title_vecs @ task_vecs.T).copy()                       # (n_dwas, n_tasks)
    if len(link_stmt):
        np.maximum.at(best, link_dwa, (stmt_vecs @ task_vecs.T)[link_stmt])
    return best.T


def assign(scores: np.ndarray, dwa_ids: list[str]) -> list[dict]:
    """Per task: top-10 (ids, scores), the assigned DWA or 'unmatched', score and margin."""
    out = []
    for row in scores:
        order = np.lexsort((np.arange(len(row)), -row))[:TOP_K]      # score desc, then DWA order (stable ties)
        s1 = float(row[order[0]])
        s2 = float(row[order[1]]) if len(order) > 1 else 0.0
        ok = s1 >= MIN_SCORE and s1 - s2 >= MIN_MARGIN
        out.append({"top10_ids": [dwa_ids[i] for i in order], "top10_scores": [round(float(row[i]), 4) for i in order],
                    "top1": dwa_ids[order[0]], "score": round(s1, 4), "margin": round(s1 - s2, 4),
                    "dwa_id": dwa_ids[order[0]] if ok else UNMATCHED})
    return out


def map_tasks(tasks: list[str], onet: dict, embed) -> tuple[pd.DataFrame, np.ndarray]:
    d, st, links = onet["dwas"], onet["statements"], onet["links"]
    pos_d = {k: i for i, k in enumerate(d.dwa_id)}
    pos_s = {k: i for i, k in enumerate(st.task_id)}
    lk = links[links.task_id.isin(pos_s) & links.dwa_id.isin(pos_d)].drop_duplicates(["task_id", "dwa_id"])
    scores = dwa_scores(embed(tasks), embed(list(d.dwa)), embed(list(st.statement)),
                        lk.task_id.map(pos_s).to_numpy(), lk.dwa_id.map(pos_d).to_numpy())
    res = pd.DataFrame(assign(scores, list(d.dwa_id)))
    info = d.set_index("dwa_id")
    for col in ("dwa", "iwa_id", "iwa", "gwa_id", "gwa"):
        res[col] = res.dwa_id.map(info[col]).fillna("")
    return res, scores


def occupations_of(dwa_id: str, links: pd.DataFrame) -> set[str]:
    return set(links.soc[links.dwa_id == dwa_id])
