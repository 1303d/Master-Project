"""Task families v1 (2026-12-05): clusters of unique tasks, like the skill topics. Pure helpers; rules fixed before
the run (brief "TASK FAMILIES").

subset_jaccard  Hennig (2007) 80% subset test: per full-run family, the mean over subsamples of the best Jaccard with
                a subsample cluster, on that subsample's items (same numbers as cluster_stability.topic_jaccard).
BANDS           Hennig bands: >= 0.75 stable, 0.60-0.75 pattern, 0.50-0.60 weak, < 0.50 dissolved.
select_variant  the higher median family Jaccard among variants whose median role group has >= MIN_FAMILIES families
                each found in >= MIN_SHARE of the group's postings; none -> None (STOP).
medoid          the member with the highest summed cosine to the family's members (tie = the first in order).
vote            score-weighted vote of the members' top-1 IWA -> family IWA, vote_share = winner weight / all weight;
                best DWA = the highest summed score among members whose top-1 IWA is the family IWA (tie = lower ID).
choose_cutoff   per cut-off: families per role group above it (median) and the borderline share per role group =
                unstable-line families / families above the cut-off (median over role groups with >= 1 above). Among
                cut-offs with median families >= MIN_ABOVE: the lowest median borderline share; tie = the higher cut-off.
with_fallback   role x seniority cells with < MIN_POSTINGS postings take their role group's rows (level = "role").
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse

VARIANTS = {"mcs5": 5, "mcs10": 10}
MIN_SAMPLES, SUBSETS, FRAC, SUBSET_SEED = 1, 20, 0.8, 0
MIN_FAMILIES, MIN_SHARE = 10, 0.10
CUTOFFS, MIN_ABOVE = (0.10, 0.15, 0.25), 5
BANDS = ((0.75, "stable"), (0.60, "pattern"), (0.50, "weak"), (-1.0, "dissolved"))


def band(j: float) -> str:
    return next(name for lo, name in BANDS if j >= lo)


def subset_jaccard(full: np.ndarray, subs: list[tuple[np.ndarray, np.ndarray]]) -> pd.Series:
    """full: labels of all items (-1 = noise). subs: (item index, labels) per subsample. Series family -> mean Jaccard."""
    fams = np.array(sorted(set(full.tolist()) - {-1}))
    if not len(fams):
        return pd.Series(dtype=float)
    fpos = {c: i for i, c in enumerate(fams)}
    tot, cnt = np.zeros(len(fams)), np.zeros(len(fams))
    for idx, lab in subs:
        fl = full[idx]
        inf = fl >= 0
        ref = np.bincount([fpos[c] for c in fl[inf]], minlength=len(fams))      # |family ∩ subsample|
        has = ref > 0
        ok = inf & (lab >= 0)
        best = np.zeros(len(fams))
        if ok.any():
            sl = np.unique(lab[lab >= 0])
            spos = {c: i for i, c in enumerate(sl)}
            gsize = np.bincount([spos[c] for c in lab[lab >= 0]], minlength=len(sl))
            n = sparse.coo_matrix((np.ones(ok.sum()), ([fpos[c] for c in fl[ok]], [spos[c] for c in lab[ok]])),
                                  shape=(len(fams), len(sl))).tocsr()
            n.sum_duplicates()
            r, c = n.nonzero()
            v = np.asarray(n[r, c]).ravel()
            j = v / (ref[r] + gsize[c] - v)
            np.maximum.at(best, r, j)
        tot[has] += best[has]
        cnt[has] += 1
    with np.errstate(invalid="ignore"):
        return pd.Series(np.where(cnt > 0, tot / np.maximum(cnt, 1), np.nan), index=fams)


def families_per_role(found: pd.DataFrame, posts: pd.DataFrame, min_share: float = MIN_SHARE) -> pd.Series:
    """found: posting_id, family_id; posts: posting_id, role_group. -> families with share >= min_share per role group."""
    n = posts.groupby("role_group").size()
    f = found[["posting_id", "family_id"]].drop_duplicates().merge(posts[["posting_id", "role_group"]], on="posting_id")
    c = f.groupby(["role_group", "family_id"]).size()
    share = c / c.index.get_level_values(0).map(n).to_numpy()
    return (share >= min_share - 1e-12).groupby(level=0).sum().reindex(n.index, fill_value=0)


def select_variant(table: pd.DataFrame) -> str | None:
    """table: variant, median_role_families, jaccard_median."""
    ok = table[table.median_role_families >= MIN_FAMILIES]
    if ok.empty:
        return None
    return ok.sort_values(["jaccard_median", "variant"], ascending=[False, True]).variant.iloc[0]


def medoid(vectors: np.ndarray) -> int:
    return int(np.argmax((vectors @ vectors.T).sum(axis=1)))


def vote(members: pd.DataFrame) -> dict:
    """members: iwa_id, iwa_score, dwa_id (one row per member task, its top-1)."""
    w = members.groupby("iwa_id").iwa_score.sum()
    w = w.sort_index().sort_values(ascending=False, kind="stable")
    iwa = w.index[0]
    d = members[members.iwa_id == iwa].groupby("dwa_id").iwa_score.sum().sort_index()
    return {"iwa_id": iwa, "vote_share": round(float(w.iloc[0] / w.sum()), 4),
            "dwa_id": d.sort_values(ascending=False, kind="stable").index[0], "n_iwas_voted": int(len(w))}


def choose_cutoff(per_cutoff: pd.DataFrame) -> float:
    """per_cutoff: cutoff, median_families, median_borderline_share."""
    ok = per_cutoff[per_cutoff.median_families >= MIN_ABOVE]
    if ok.empty:
        return float("nan")
    return float(ok.sort_values(["median_borderline_share", "cutoff"], ascending=[True, False]).cutoff.iloc[0])


def with_fallback(cell_rows: pd.DataFrame, role_rows: pd.DataFrame, cells: pd.DataFrame, min_postings: int) -> pd.DataFrame:
    """cell_rows: role_stats per role x seniority; role_rows: role_stats per role (seniority ignored); cells: posting_id,
    role_group, seniority. One block per cell: its own rows when >= min_postings, else its role group's rows."""
    out = []
    for (rg, sen), n in cells.groupby(["role_group", "seniority"]).size().items():
        if n >= min_postings:
            out.append(cell_rows[(cell_rows.role_group == rg) & (cell_rows.seniority == sen)].assign(
                level="role_seniority", cell_postings=n))
        else:
            out.append(role_rows[role_rows.role_group == rg].assign(seniority=sen, level="role", cell_postings=n))
    return pd.concat(out, ignore_index=True)
