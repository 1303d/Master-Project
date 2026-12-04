"""O*NET mapping v3 (2026-12-04): soft occupation prior, IWA = mean of its top-3 DWAs, chance-corrected stability.
Rules fixed before the run; nothing is tuned on review data. Last mapping round before freezing.

DWA score = the v1 score (onet_map.dwa_scores: max of the cosine to the DWA title and to its best linked O*NET task
statement), + BONUS when the DWA links to an occupation in the posting's role-group set (config/role_onet_map_v2.csv).
All DWAs stay possible. No score floor: every task gets a top-3; "unmatched" is decided by the reviewers.

V4  ensemble (mean of bge-small and MiniLM DWA scores); IWA score = max of its DWAs (same as O*NET v2).
V7  V4 + soft prior.
V8  V7, but IWA score = mean of its top IWA_TOP DWA scores (all of them when it has fewer); then the best DWA inside
    the top IWA.
Reference only (not eligible): V1 (bge-small, top DWA, its IWA) and V5 (O*NET v2 choice: hard prior + ensemble).

Stability = agreement of the top IWA (DWA) when one model of the ensemble is dropped (each in turn; the lower counts;
V1: bge-small vs MiniLM). Chance-corrected = (observed - expected) / (1 - expected), expected = mean over tasks of
1 / (number of IWAs / DWAs that are possible for the task). Soft prior: all of them; hard prior: the allowed ones.
Selection: the highest chance-corrected IWA stability among ELIGIBLE (rounded to 4 decimals); tie = the simpler
(ELIGIBLE order). Occupation consistency is reported but not used (circular with the prior).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BONUS = 0.05
IWA_TOP = 3
ELIGIBLE = ("V4", "V7", "V8")          # simplicity order: no prior, prior, prior + mean-of-top-3
REFERENCE = ("V1", "V5")


def bonus_matrix(role_groups: list[str], socs_by_group: dict, links: pd.DataFrame, dwa_ids: list[str]) -> np.ndarray:
    """(n_tasks x n_dwas): BONUS where the DWA links to an occupation in the task's role-group set, else 0."""
    pos = {k: i for i, k in enumerate(dwa_ids)}
    rows = {}
    for g in set(role_groups):
        b = np.zeros(len(dwa_ids))
        b[[pos[d] for d in links.dwa_id[links.soc.isin(socs_by_group.get(g, ()))] if d in pos]] = BONUS
        rows[g] = b
    return np.stack([rows[g] for g in role_groups])


def iwa_matrix(s: np.ndarray, col: np.ndarray, n_iwa: int, agg: str) -> np.ndarray:
    """IWA scores from DWA scores s (-inf = not possible). agg 'max' or 'mean3' (mean of the top IWA_TOP possible)."""
    out = np.full((len(s), n_iwa), -np.inf)
    for j in range(n_iwa):
        sub = s[:, col == j]
        if agg == "max":
            out[:, j] = sub.max(axis=1)
            continue
        top = -np.sort(-sub, axis=1)[:, :IWA_TOP]
        ok = np.isfinite(top)
        cnt = ok.sum(axis=1)
        out[:, j] = np.where(cnt > 0, np.where(ok, top, 0).sum(axis=1) / np.maximum(cnt, 1), -np.inf)
    return out


def _order(row: np.ndarray, k: int) -> np.ndarray:
    return np.lexsort((np.arange(len(row)), -row))[:k]           # score desc, ties by position


def rank(scores: np.ndarray, dwas: pd.DataFrame, agg: str = "max", mask=None) -> pd.DataFrame:
    """Per task: top IWA, the best DWA inside it, top-3 IWAs (+ scores, + best DWA inside each), candidate counts."""
    s = np.where(mask, scores, -np.inf) if mask is not None else scores
    iwa_ids = np.array(sorted(dwas.iwa_id.unique()))
    col = pd.Series(range(len(iwa_ids)), index=iwa_ids)[dwas.iwa_id].to_numpy()
    iw = iwa_matrix(s, col, len(iwa_ids), agg)
    out = []
    for r in range(len(s)):
        o = [j for j in _order(iw[r], 3) if np.isfinite(iw[r, j])]
        best = []
        for j in o:
            inside = np.where(col == j)[0]
            best.append(inside[_order(s[r, inside], 1)[0]])
        out.append({"iwa_id": iwa_ids[o[0]], "dwa_id": dwas.dwa_id.iloc[best[0]], "score": float(iw[r, o[0]]),
                    "dwa_score": float(s[r, best[0]]),
                    "top3_iwa": [iwa_ids[j] for j in o], "top3_iwa_scores": [round(float(iw[r, j]), 4) for j in o],
                    "top3_dwa": [dwas.dwa_id.iloc[b] for b in best],
                    "n_iwa_possible": int(np.isfinite(iw[r]).sum()), "n_dwa_possible": int(np.isfinite(s[r]).sum())})
    return pd.DataFrame(out)


def corrected(observed: float, expected: float) -> float:
    return round((observed - expected) / (1 - expected), 4)


def stability(main: pd.DataFrame, swaps: list[pd.DataFrame], level: str) -> dict:
    """level 'iwa' or 'dwa'. The lower of the swap agreements, its expected value and the chance-corrected value."""
    key, n = f"{level}_id", f"n_{level}_possible"
    exp = float(np.mean(1 / main[n].to_numpy()))
    obs = min(float(np.mean(main[key].to_numpy() == s[key].to_numpy())) for s in swaps)
    return {"raw": round(obs, 4), "expected": round(exp, 6), "corrected": corrected(obs, exp)}


def consistency(res: pd.DataFrame, role_groups: list[str], socs_by_group: dict, links: pd.DataFrame) -> float:
    """Share of tasks whose DWA links to an occupation in the role group's set (reported, not used to select)."""
    soc_of = links.groupby("dwa_id").soc.agg(set)
    ok = [bool(soc_of.get(d, set()) & set(socs_by_group.get(g, ()))) for d, g in zip(res.dwa_id, role_groups)]
    return round(float(np.mean(ok)), 4)


def select(table: pd.DataFrame) -> str:
    """table: variant, iwa_corrected. Highest among ELIGIBLE; tie = the simpler (ELIGIBLE order)."""
    t = table[table.variant.isin(ELIGIBLE)].copy()
    t["_c"], t["_s"] = t.iwa_corrected.round(4), t.variant.map({v: i for i, v in enumerate(ELIGIBLE)})
    return t.sort_values(["_c", "_s"], ascending=[False, True]).variant.iloc[0]


def frozen_values() -> dict:
    from task_taxonomy import occupation_sets as OS
    return {"mapping_version": "onet_mapping_v3", "bonus": BONUS, "iwa_top": IWA_TOP, "eligible": list(ELIGIBLE),
            "score_floor": None, "occupation_model": OS.MODEL, "min_share": OS.MIN_SHARE, "min_occ": OS.MIN_OCC,
            "max_occ": OS.MAX_OCC}
