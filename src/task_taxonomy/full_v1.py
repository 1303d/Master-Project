"""Full task taxonomy v1 helpers (2026-12-05). Pure functions; rules fixed before the run.

representative   one task text per unique task (group): the most frequent text (case and spaces ignored); tie = the
                 row with the smallest task_statement_id.
pair_stats_fast  the same numbers as task_skill.pair_stats (same draws, same lift formula), vectorised for the full set.
role_stats       per cell (role_group x seniority) and item (task group or skill): n_postings, n_found, share, and the
                 FLIP TEST for the LINE (0.25): FLIP_RESAMPLES bootstrap resamples of the cell's postings; flip_rate =
                 share of resamples on the other side of the line than the full data. also_common = share >= LINE, only
                 when n_postings >= MIN_POSTINGS (else "too_small"). borderline = flip_rate >= BORDERLINE_FLIP and
                 line_stable = not borderline. Integration 2026-12-05: the flip constants (resamples, seed, borderline
                 rate) come from src/requirements_tags.py, the CANONICAL skill flip test (feature/skill-stability);
                 skill tags themselves are computed there. This function serves other items (IWA groups).
emerging         UMAP + HDBSCAN with the skill pipeline's chosen settings (UMAP 10D cosine, 15 neighbours, min_dist 0,
                 seed 42; HDBSCAN min_cluster_size 10, min_samples 1).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse

import requirements_tags as RT

LINE, MIN_POSTINGS = 0.25, 30
FLIP_RESAMPLES, FLIP_SEED, BORDERLINE_FLIP = RT.FLIP_RESAMPLES, RT.FLIP_SEED, RT.BORDERLINE_FLIP
STABLE_SHARE = 0.90
UMAP_DIM, UMAP_NEIGHBOURS, CLUSTER_SEED, MIN_CLUSTER, MIN_SAMPLES = 10, 15, 42, 10, 1
EMERGING_SHARE = 0.10
PENDING = "Pending"


def representative(rows: pd.DataFrame) -> pd.Series:
    """rows: group_id, task_statement_id, task -> Series group_id -> task text."""
    r = rows.assign(_k=rows.task.str.lower().str.split().str.join(" "))
    n = r.groupby(["group_id", "_k"]).task_statement_id.transform("size")
    r = r.assign(_n=n).sort_values(["group_id", "_n", "task_statement_id"], ascending=[True, False, True])
    return r.drop_duplicates("group_id").set_index("group_id").task


def _indicator(post_index: dict, pairs: pd.DataFrame, item_col: str, items: list) -> sparse.csr_matrix:
    """(n_posts x n_items) 0/1 matrix from rows (posting_id, item)."""
    ipos = {k: i for i, k in enumerate(items)}
    p = pairs[["posting_id", item_col]].drop_duplicates()
    p = p[p.posting_id.isin(post_index) & p[item_col].isin(ipos)]
    return sparse.csr_matrix((np.ones(len(p)), (p.posting_id.map(post_index), p[item_col].map(ipos))),
                             shape=(len(post_index), len(items)))


def pair_stats_fast(links: pd.DataFrame, tasks: pd.DataFrame, mentions: pd.DataFrame, min_support: int, resamples: int,
                    seed: int, stable_share: float) -> pd.DataFrame:
    """Same output as task_skill.pair_stats: group_id, skill_id, support, lift, stable (explicit links only)."""
    ex = links[links.link_type == "explicit"].merge(tasks[["task_id", "group_id"]], on="task_id")
    posts = sorted(set(tasks.posting_id))
    n = len(posts)
    pidx = {p: i for i, p in enumerate(posts)}
    pp = ex[["group_id", "skill_id", "posting_id"]].drop_duplicates()
    sup = pp.groupby(["group_id", "skill_id"]).size().rename("support").reset_index()
    sup = sup.sort_values(["group_id", "skill_id"]).reset_index(drop=True)
    rng = np.random.default_rng(seed)
    draws = [rng.choice(posts, n, replace=True) for _ in range(resamples)] if n else []
    big = sup[sup.support >= min_support].reset_index(drop=True)
    sup["lift"], sup["stable"] = PENDING, PENDING
    if len(big):
        W = np.stack([np.bincount([pidx[p] for p in d], minlength=n) for d in draws] + [np.ones(n)])  # last row = full
        groups, skills = sorted(set(big.group_id)), sorted(set(big.skill_id))
        G = _indicator(pidx, tasks, "group_id", groups)
        S = _indicator(pidx, mentions, "skill_id", skills)
        key = big.group_id + "\x00" + big.skill_id.astype(str)
        P = _indicator(pidx, pp.assign(_key=pp.group_id + "\x00" + pp.skill_id.astype(str)), "_key", list(key))
        gp = (G.T @ W.T).T[:, big.group_id.map({g: i for i, g in enumerate(groups)})]
        sp = (S.T @ W.T).T[:, big.skill_id.map({s: i for i, s in enumerate(skills)})]
        both = (P.T @ W.T).T
        with np.errstate(divide="ignore", invalid="ignore"):
            lift = np.where((gp > 0) & (sp > 0), (both / gp) / (sp / n), 0.0)
        full = np.round(lift[-1], 4)
        stable = (lift[:-1] > 1).mean(axis=0) >= stable_share
        m = sup.support >= min_support
        sup.loc[m, "lift"] = list(full)
        sup.loc[m, "stable"] = list(stable)
    return sup[["group_id", "skill_id", "support", "lift", "stable"]]


def role_stats(found: pd.DataFrame, cells: pd.DataFrame, item_col: str, line: float = LINE,
               min_postings: int = MIN_POSTINGS, resamples: int = FLIP_RESAMPLES, seed: int = FLIP_SEED) -> pd.DataFrame:
    """found: posting_id, <item_col> (an item seen in the posting). cells: posting_id, role_group, seniority (one row per
    posting; the denominator). One output row per (cell, item) with n_found >= 1."""
    out = []
    keys = sorted(cells.groupby(["role_group", "seniority"]).groups)
    for ci, (rg, sen) in enumerate(keys):
        posts = sorted(cells.posting_id[(cells.role_group == rg) & (cells.seniority == sen)])
        n = len(posts)
        f = found[found.posting_id.isin(posts)][["posting_id", item_col]].drop_duplicates()
        if f.empty:
            continue
        items = sorted(set(f[item_col]))
        X = _indicator({p: i for i, p in enumerate(posts)}, f, item_col, items)
        nf = np.asarray(X.sum(axis=0)).ravel()
        share = nf / n
        row = pd.DataFrame({"role_group": rg, "seniority": sen, item_col: items, "n_postings": n,
                            "n_found": nf.astype(int), "share": np.round(share, 4)})
        if n >= min_postings:
            rng = np.random.default_rng([seed, ci])
            W = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(resamples)])
            sb = (X.T @ W.T).T / n                                      # (resamples x items)
            flip = ((sb >= line) != (share >= line)).mean(axis=0)
            row["also_common"] = share >= line
            row["flip_rate"] = np.round(flip, 4)
            row["borderline"] = flip >= BORDERLINE_FLIP - 1e-12
            row["line_stable"] = ~row["borderline"]
            row["group_size"] = "ok"
        else:
            row["also_common"], row["flip_rate"], row["borderline"], row["line_stable"] = pd.NA, pd.NA, pd.NA, pd.NA
            row["group_size"] = "too_small"
        out.append(row)
    cols = ["role_group", "seniority", item_col, "n_postings", "n_found", "share", "also_common", "flip_rate",
            "borderline", "line_stable", "group_size"]
    return pd.concat(out, ignore_index=True)[cols] if out else pd.DataFrame(columns=cols)


def bottom_share(scores: pd.Series, share: float = EMERGING_SHARE) -> pd.Series:
    """True for the rows in the bottom `share` of scores (ties at the cut-off included)."""
    return scores <= scores.quantile(share)


def cluster(vectors: np.ndarray, seed: int = CLUSTER_SEED) -> tuple[np.ndarray, np.ndarray]:
    import umap
    from sklearn.cluster import HDBSCAN
    red = umap.UMAP(n_components=UMAP_DIM, n_neighbors=UMAP_NEIGHBOURS, min_dist=0.0, metric="cosine",
                    random_state=seed).fit_transform(vectors)
    m = HDBSCAN(min_cluster_size=MIN_CLUSTER, min_samples=MIN_SAMPLES, copy=True).fit(red)
    return m.labels_, m.probabilities_


def pair_ami(a: np.ndarray, b: np.ndarray) -> float:
    """AMI on the points clustered (not noise) in both runs, as in src/cluster_stability.py."""
    from sklearn.metrics import adjusted_mutual_info_score
    keep = (a >= 0) & (b >= 0)
    return float(adjusted_mutual_info_score(a[keep], b[keep])) if keep.sum() > 1 else float("nan")
