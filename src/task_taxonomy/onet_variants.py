"""O*NET mapping v2 variants (2026-12-04). Rules fixed before the run; nothing is tuned on review data.

DWA score per task = the v1 score (task_taxonomy.onet_map.dwa_scores: max of the cosine to the DWA title and to its best
linked O*NET task statement). No margin rule. A level counts as "assigned" when its score >= onet_map.MIN_SCORE.

V1 baseline   top-1 DWA over all DWAs; its IWA.
V2 IWA-first  IWA score = max over its DWAs; take the top-1 IWA, then the best DWA inside it.
V3            V2, but only DWAs linked to O*NET occupations mapped to the posting's role group
              (all DWAs when the role group has no mapping).
V4            V2 on the ensemble score = mean of the bge-small and MiniLM DWA scores.
V5            V3 + V4.
V6            V2 with bge-base-en-v1.5 (model-size check).
Selection: highest IWA-level stability among variants whose occupation consistency >= V1's; tie = the simpler variant
(SIMPLICITY order). Ensemble stability = the lower of its two drop-one-model agreements.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from task_taxonomy.onet_map import MIN_SCORE, dwa_scores

VARIANTS = ("V1", "V2", "V3", "V4", "V5", "V6")
SIMPLICITY = ("V1", "V2", "V6", "V3", "V4", "V5")   # fewer parts first: 1 model / no prior before priors / ensembles


def score_matrix(tasks: list[str], onet: dict, embed) -> np.ndarray:
    """(n_tasks, n_dwas) v1 DWA scores, columns in onet['dwas'] order."""
    d, st, links = onet["dwas"], onet["statements"], onet["links"]
    pos_d = {k: i for i, k in enumerate(d.dwa_id)}
    pos_s = {k: i for i, k in enumerate(st.task_id)}
    lk = links[links.task_id.isin(pos_s) & links.dwa_id.isin(pos_d)].drop_duplicates(["task_id", "dwa_id"])
    return dwa_scores(embed(tasks), embed(list(d.dwa)), embed(list(st.statement)),
                      lk.task_id.map(pos_s).to_numpy(), lk.dwa_id.map(pos_d).to_numpy())


def prior_mask(role_groups: list[str], socs_by_group: dict, links: pd.DataFrame, dwa_ids: list[str]):
    """(mask n_tasks x n_dwas, role groups that fell back to all DWAs)."""
    pos = {k: i for i, k in enumerate(dwa_ids)}
    by_group, fallback = {}, set()
    for g in set(role_groups):
        socs = socs_by_group.get(g)
        allowed = np.zeros(len(dwa_ids), dtype=bool)
        if socs:
            allowed[[pos[d] for d in links.dwa_id[links.soc.isin(socs)] if d in pos]] = True
        if not allowed.any():
            allowed[:], _ = True, fallback.add(g)
        by_group[g] = allowed
    return np.stack([by_group[g] for g in role_groups]), sorted(fallback)


def _gap(a: float, b: float) -> float:
    """a - b; NaN when there is no runner-up (b = -inf: only one candidate under the occupation prior)."""
    return float(a - b) if np.isfinite(b) else np.nan


def _top(row: np.ndarray, k: int):
    order = np.lexsort((np.arange(len(row)), -row))[:k]           # score desc, ties by position (stable)
    return order


def v1(scores: np.ndarray, dwas: pd.DataFrame, mask=None) -> pd.DataFrame:
    s = np.where(mask, scores, -np.inf) if mask is not None else scores
    out = []
    for row in s:
        o = _top(row, 2)
        out.append({"dwa_id": dwas.dwa_id.iloc[o[0]], "iwa_id": dwas.iwa_id.iloc[o[0]], "score": float(row[o[0]]),
                    "dwa_margin": _gap(row[o[0]], row[o[1]]) if len(o) > 1 else np.nan})
    return _finish(pd.DataFrame(out), s, dwas)


def iwa_first(scores: np.ndarray, dwas: pd.DataFrame, mask=None) -> pd.DataFrame:
    s = np.where(mask, scores, -np.inf) if mask is not None else scores
    iwa_ids = sorted(dwas.iwa_id.unique())
    col = pd.Series(range(len(iwa_ids)), index=iwa_ids)[dwas.iwa_id].to_numpy()
    iw = np.full((len(s), len(iwa_ids)), -np.inf)
    for j in range(len(iwa_ids)):
        iw[:, j] = s[:, col == j].max(axis=1)
    out = []
    for r in range(len(s)):
        o = _top(iw[r], 3)
        inside = np.where(col == o[0])[0]
        best = inside[_top(s[r, inside], 2)]
        out.append({"iwa_id": iwa_ids[o[0]], "dwa_id": dwas.dwa_id.iloc[best[0]], "score": float(iw[r, o[0]]),
                    "iwa_margin": _gap(iw[r, o[0]], iw[r, o[1]]),
                    "dwa_margin": _gap(s[r, best[0]], s[r, best[1]]) if len(best) > 1 else np.nan,
                    "top3_iwa": [iwa_ids[i] for i in o], "top3_iwa_scores": [round(float(iw[r, i]), 4) for i in o]})
    return _finish(pd.DataFrame(out), s, dwas)


def _finish(res: pd.DataFrame, s: np.ndarray, dwas: pd.DataFrame) -> pd.DataFrame:
    res["assigned"] = res.score >= MIN_SCORE
    if "top3_iwa" not in res:                                    # V1: top-3 distinct IWAs in DWA-score order
        iw = dwas.iwa_id.to_numpy()
        res["top3_iwa"] = [list(dict.fromkeys(iw[_top(row, len(row))]))[:3] for row in s]
    return res


def consistency(res: pd.DataFrame, role_groups: list[str], socs_by_group: dict, links: pd.DataFrame) -> float:
    """Share of assigned tasks whose DWA links to an O*NET occupation mapped to the posting's role group."""
    soc_of = links.groupby("dwa_id").soc.agg(set)
    ok = [bool(soc_of.get(d, set()) & set(socs_by_group.get(g, ()))) for d, g, a in
          zip(res.dwa_id, role_groups, res.assigned) if a]
    return round(float(np.mean(ok)), 4) if ok else float("nan")


def agreement(a: pd.Series, b: pd.Series) -> float:
    return round(float(np.mean(a.to_numpy() == b.to_numpy())), 4)


def select(table: pd.DataFrame) -> str:
    """table: variant, iwa_stability, consistency. Highest IWA stability among consistency >= V1; tie = simpler."""
    v1c = float(table.set_index("variant").consistency["V1"])
    ok = table[table.consistency >= v1c - 1e-12].copy()
    ok["_s"] = ok.variant.map({v: i for i, v in enumerate(SIMPLICITY)})
    return ok.sort_values(["iwa_stability", "_s"], ascending=[False, True]).variant.iloc[0]
