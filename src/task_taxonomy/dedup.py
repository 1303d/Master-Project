"""Stage d: merge the same task (2026-12-03). Thresholds fixed before the run.

1. exact: tasks with the same canonical_key share one group.
2. near: two groups with the SAME verb whose object embeddings have cosine >= OBJECT_COSINE merge (union-find, so
   merges are transitive). Groups with an empty object never merge by similarity.
group_id = the smallest canonical_key in the group (stable across runs).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

OBJECT_COSINE = 0.90


def dedup(df: pd.DataFrame, embed) -> tuple[pd.DataFrame, list[dict]]:
    """df: one row per task with verb, object, canonical_key. embed: texts -> normalised vectors.
    Returns (df + group_id + merge_step, near merges [{verb, a, b, cosine}])."""
    keys = sorted(df.canonical_key.unique())
    parent = {k: k for k in keys}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    first = df.drop_duplicates("canonical_key").set_index("canonical_key")
    merges = []
    for verb, ks in pd.Series(keys, index=[first.verb[k] for k in keys]).groupby(level=0):
        ks = [k for k in ks if first.object[k]]
        if len(ks) < 2:
            continue
        v = embed([first.object[k] for k in ks])
        sim = v @ v.T
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                if sim[i, j] >= OBJECT_COSINE:
                    merges.append({"verb": verb, "a": ks[i], "b": ks[j], "cosine": round(float(sim[i, j]), 4)})
                    ra, rb = find(ks[i]), find(ks[j])
                    if ra != rb:
                        parent[max(ra, rb)] = min(ra, rb)
    out = df.copy()
    out["group_id"] = out.canonical_key.map(find)
    n_key = out.groupby("canonical_key").size()
    keys_in_group = out.groupby("group_id").canonical_key.nunique()
    out["merge_step"] = np.where(out.group_id.map(keys_in_group) > 1, "near",
                                 np.where(out.canonical_key.map(n_key) > 1, "exact", "none"))
    return out, merges
