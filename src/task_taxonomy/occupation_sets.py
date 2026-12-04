"""Data-driven O*NET occupation sets per role group (O*NET mapping v3, 2026-12-04). Rules fixed before the run.

Candidates = O*NET 31.0 occupation titles ('Occupation Data.txt') plus job titles ('Job Titles.txt'; 31.0 renamed
'Alternate Titles.txt'), only for occupations with >= 1 DWA link (the set is only used through the DWA bonus).
Each posting title (batch3s_2000.csv) is embedded (bge-small) and goes to the occupation of its most similar candidate
title (top-1; tie = the lower SOC code). Per role group, occupations are ranked by top-1 count, then by the mean (over
the group's postings) of the best title cosine, then SOC code. Selected = those with top-1 share >= MIN_SHARE, but at
least MIN_OCC and at most MAX_OCC (taken in rank order). The final set = selected UNION config/role_onet_map.csv.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MODEL = "bge"
MIN_SHARE, MIN_OCC, MAX_OCC = 0.05, 3, 12


def candidate_titles(occupations: pd.DataFrame, job_titles: pd.DataFrame, socs_with_dwas: set) -> pd.DataFrame:
    """occupations: soc, title; job_titles: soc, title. -> soc, title (deduplicated, case ignored), sorted by soc."""
    t = pd.concat([occupations[["soc", "title"]], job_titles[["soc", "title"]]], ignore_index=True)
    t = t[t.soc.isin(socs_with_dwas) & (t.title.str.strip() != "")]
    t = t.assign(_k=t.title.str.lower().str.strip()).drop_duplicates(["soc", "_k"])
    return t.drop(columns="_k").sort_values(["soc", "title"], kind="stable").reset_index(drop=True)


def soc_similarity(post_vecs: np.ndarray, title_vecs: np.ndarray, title_soc: list[str]) -> tuple[np.ndarray, list]:
    """(n_postings x n_socs) best cosine to any title of each occupation; title_soc must be sorted."""
    socs, starts = np.unique(np.asarray(title_soc), return_index=True)
    return np.maximum.reduceat(post_vecs @ title_vecs.T, starts, axis=1), list(socs)


def choose(sim: np.ndarray, socs: list[str], min_share=MIN_SHARE, min_occ=MIN_OCC, max_occ=MAX_OCC) -> pd.DataFrame:
    """Ranking of all occupations for one role group; column selected marks the data-driven set."""
    n = len(sim)
    top1 = np.bincount(sim.argmax(axis=1), minlength=len(socs))   # argmax: first = lower SOC on ties
    r = pd.DataFrame({"soc": socs, "top1_count": top1, "top1_share": top1 / n, "mean_best_cosine": sim.mean(axis=0)})
    r = r.sort_values(["top1_count", "mean_best_cosine", "soc"], ascending=[False, False, True]).reset_index(drop=True)
    k = int(np.clip((r.top1_share >= min_share - 1e-12).sum(), min_occ, max_occ))
    r["rank"], r["selected"] = np.arange(1, len(r) + 1), np.arange(len(r)) < k
    return r
