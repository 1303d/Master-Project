"""Task groups v1 (2026-12-05): Option A (IWA groups) vs Option B (consensus families). Pure helpers; rules fixed
before the run (brief "OPTION A / OPTION B / FAIR COMPARISON").

coassoc_groups  co-association over subset runs: for two tasks, (runs with both in the same cluster) / (runs with
                both present). Groups = connected components of the graph with co-association >= COASSOC, kept when
                >= MIN_MEMBERS tasks; all other tasks are singletons (label -1).
keep_share      embedding swap for a partition: each group (singletons = one-task groups) is matched to the swap
                group with the highest Jaccard (tie = lower ID); an item keeps its group when its swap group is that
                match. Weighted by mentions.
top10_overlap   per role group: top-10 groups by share of postings (tie = group order); mean over BOOT resamples of
                postings of the Jaccard between the resample's top-10 and the full-data top-10.
representatives up to 3 most frequent unique tasks of a role inside a group (by mentions, then postings, then ID).
cutoff_table    the "also common" flip test at role-group level (role groups with >= 30 postings), as for families.
select          higher median top-10 overlap among options with usefulness >= MIN_USEFUL; tie within TIE -> "A".
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.csgraph import connected_components

from task_taxonomy import full_v1 as FV

COASSOC, MIN_MEMBERS = 0.7, 5
BOOT, BOOT_SEED, TOP = 200, 20261206, 10
MIN_GROUP_POSTINGS, MIN_USEFUL, TIE = 5, 10, 0.02
NEW_SUBSET_SEED = 20261206


def coassoc_groups(n: int, runs: list[tuple[np.ndarray, np.ndarray]], threshold: float = COASSOC,
                   min_members: int = MIN_MEMBERS) -> tuple[np.ndarray, dict]:
    present = np.zeros((n, len(runs)), dtype=bool)
    rows, cols = [], []
    for r, (idx, lab) in enumerate(runs):
        present[idx, r] = True
        for c in np.unique(lab[lab >= 0]):
            m = idx[lab == c]
            a, b = np.triu_indices(len(m), 1)
            rows.append(m[a])
            cols.append(m[b])
    if rows:
        rr, cc = np.concatenate(rows), np.concatenate(cols)
        co = sparse.coo_matrix((np.ones(len(rr), dtype=np.float32), (rr, cc)), shape=(n, n)).tocsr()
        co.sum_duplicates()
        i, j = co.nonzero()
        same = np.asarray(co[i, j]).ravel()
    else:
        i = j = np.array([], dtype=int)
        same = np.array([])
    both = np.concatenate([(present[i[k:k + 500000]] & present[j[k:k + 500000]]).sum(axis=1)
                           for k in range(0, len(i), 500000)]) if len(i) else np.array([])
    ratio = same / np.maximum(both, 1)
    keep = ratio >= threshold - 1e-12
    g = sparse.coo_matrix((np.ones(keep.sum()), (i[keep], j[keep])), shape=(n, n))
    _, comp = connected_components(g, directed=False)
    size = np.bincount(comp)
    big = np.flatnonzero(size >= min_members)
    order = sorted(big, key=lambda c: np.flatnonzero(comp == c)[0])          # group IDs by first member
    newid = {c: k for k, c in enumerate(order)}
    labels = np.array([newid.get(c, -1) for c in comp])
    return labels, {"pairs_co_clustered": int(len(i)), "edges_ge_threshold": int(keep.sum()), "groups": len(order),
                    "singletons": int((labels < 0).sum())}


def _with_singletons(lab: np.ndarray) -> np.ndarray:
    out = lab.copy()
    s = np.flatnonzero(lab < 0)
    out[s] = lab.max(initial=-1) + 1 + np.arange(len(s))
    return out


def keep_share(a: np.ndarray, b: np.ndarray, weight: np.ndarray | None = None) -> float:
    """a: labels under the main embedding, b: under the swap (-1 = singleton). Weighted share of items kept."""
    a2, b2 = _with_singletons(a), _with_singletons(b)
    w = np.ones(len(a)) if weight is None else np.asarray(weight, dtype=float)
    ua, ia = np.unique(a2, return_inverse=True)
    ub, ib = np.unique(b2, return_inverse=True)
    n = sparse.coo_matrix((np.ones(len(a)), (ia, ib)), shape=(len(ua), len(ub))).tocsr()
    n.sum_duplicates()
    sa, sb = np.bincount(ia), np.bincount(ib)
    r, c = n.nonzero()
    v = np.asarray(n[r, c]).ravel()
    j = v / (sa[r] + sb[c] - v)
    order = np.lexsort((c, -j, r))                     # per a-group: best Jaccard, tie = lower b-group
    best = np.full(len(ua), -1)
    first = np.unique(r[order], return_index=True)[1]
    best[r[order][first]] = c[order][first]
    return float((w * (best[ia] == ib)).sum() / w.sum())


def top10_overlap(found: pd.DataFrame, posts: pd.DataFrame, item_col: str, boot: int = BOOT, seed: int = BOOT_SEED,
                  top: int = TOP) -> pd.Series:
    """found: posting_id, item; posts: posting_id, role_group. -> role group -> mean bootstrap top-10 Jaccard."""
    out = {}
    for k, (rg, d) in enumerate(sorted(posts.groupby("role_group"), key=lambda x: x[0])):
        pid = sorted(d.posting_id)
        n = len(pid)
        f = found[found.posting_id.isin(pid)][["posting_id", item_col]].drop_duplicates()
        items = sorted(set(f[item_col]))
        if not items:
            continue
        pp, ip = {p: i for i, p in enumerate(pid)}, {x: i for i, x in enumerate(items)}
        X = sparse.csr_matrix((np.ones(len(f)), (f.posting_id.map(pp), f[item_col].map(ip))), shape=(n, len(items)))
        k_ = min(top, len(items))

        def topk(cnt):
            return set(np.lexsort((np.arange(len(items)), -cnt))[:k_])
        full = topk(np.asarray(X.sum(axis=0)).ravel())
        rng = np.random.default_rng([seed, k])
        js = []
        for _ in range(boot):
            w = np.bincount(rng.integers(0, n, n), minlength=n)
            t = topk(np.asarray(X.T @ w).ravel())
            js.append(len(t & full) / len(t | full))
        out[rg] = float(np.mean(js))
    return pd.Series(out)


def representatives(ment: pd.DataFrame, group_col: str, k: int = 3) -> pd.DataFrame:
    """ment: role_group, <group_col>, group_id (unique task), posting_id. Up to k unique tasks per (role, group)."""
    c = (ment.groupby(["role_group", group_col, "group_id"])
         .agg(mentions=("posting_id", "size"), postings=("posting_id", "nunique")).reset_index())
    c = c.sort_values(["role_group", group_col, "mentions", "postings", "group_id"],
                      ascending=[True, True, False, False, True])
    c["rank"] = c.groupby(["role_group", group_col]).cumcount() + 1
    return c[c["rank"] <= k].reset_index(drop=True)


def cutoff_table(found: pd.DataFrame, role_cells: pd.DataFrame, item_col: str, cutoffs) -> pd.DataFrame:
    """role_cells: posting_id, role_group, seniority='all'. Per cut-off: median families above the line per role group
    (>= 30 postings) and the median borderline share (unstable / above, groups with >= 1 above)."""
    sizes = role_cells.groupby("role_group").size()
    okg = sizes[sizes >= FV.MIN_POSTINGS].index
    out = []
    for cut in cutoffs:
        r = FV.role_stats(found, role_cells, item_col, line=cut)
        r = r[r.group_size == "ok"]
        ac = r.also_common == True  # noqa: E712
        above = r[ac].groupby("role_group").size().reindex(okg, fill_value=0)
        border = r[ac & (r.line_stable == False)].groupby("role_group").size().reindex(okg, fill_value=0)  # noqa: E712
        bs = border[above > 0] / above[above > 0]
        out.append({"cutoff": cut, "median_families": float(above.median()),
                    "median_borderline_share": round(float(bs.median()), 4) if len(bs) else np.nan,
                    "above_per_role": above.astype(int).to_dict(), "borderline_per_role": border.astype(int).to_dict()})
    return pd.DataFrame(out)


def select(table: pd.DataFrame) -> str | None:
    """table: option, top10_overlap_median, usefulness."""
    ok = table[table.usefulness >= MIN_USEFUL]
    if ok.empty:
        return None
    if len(ok) == 1:
        return ok.option.iloc[0]
    a = ok.set_index("option").top10_overlap_median
    if abs(a["A"] - a["B"]) <= TIE + 1e-12:
        return "A"
    return a.idxmax()
