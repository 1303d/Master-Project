"""Role-specific IWA group x skill links (2026-12-05). Pure helpers; rules fixed before the run.

Within one set of postings (a role group, or a role x seniority cell with >= 30 postings): the cross-role statistics
of full_v1.pair_stats_fast, computed on that set only. Support = postings of the set where a task of the IWA group has
an EXPLICIT link to the skill (the same link basis as the cross-role group x skill stats); lift = P(skill | group) /
P(skill) inside the set (postings with >= 1 usable task); stable = lift > 1 in >= 90% of 200 bootstrap resamples of
the set's postings. Display rule unchanged: support >= 5, lift > 1, stable. A group with < 5 postings in the set shows
nothing (no guessing).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from task_taxonomy import full_v1 as FV, task_skill as TS

MIN_GROUP_POSTINGS = 5


def stats_for(posting_ids, links: pd.DataFrame, tasks: pd.DataFrame, ments: pd.DataFrame) -> pd.DataFrame:
    """links: posting_id, task_id, skill_id, link_type; tasks: task_id, posting_id, group_id (= IWA group);
    ments: posting_id, skill_id. -> group_id, skill_id, support, lift, stable, group_postings, shown."""
    ps = set(posting_ids)
    t = tasks[tasks.posting_id.isin(ps)]
    if t.empty:
        return pd.DataFrame(columns=["group_id", "skill_id", "support", "lift", "stable", "group_postings", "shown"])
    st = FV.pair_stats_fast(links[links.posting_id.isin(ps)], t, ments[ments.posting_id.isin(ps)], TS.MIN_SUPPORT,
                            TS.STABLE_RESAMPLES, TS.STABLE_SEED, TS.STABLE_SHARE)
    gp = t.groupby("group_id").posting_id.nunique()
    st["group_postings"] = st.group_id.map(gp).astype(int)
    num = st.lift != FV.PENDING
    lift = pd.to_numeric(st.lift.where(num), errors="coerce")
    st["shown"] = (num & (st.support >= TS.MIN_SUPPORT) & (lift > 1) & (st.stable == True)  # noqa: E712
                   & (st.group_postings >= MIN_GROUP_POSTINGS))
    return st


def coverage(top_groups: dict, shown: pd.DataFrame) -> pd.Series:
    """top_groups: role -> list of group IDs; shown: role_group, group_id (shown pairs). -> role -> share of the role's
    top groups with >= 1 shown skill."""
    has = shown.groupby("role_group").group_id.agg(set)
    return pd.Series({r: float(np.mean([g in has.get(r, set()) for g in gs])) if gs else np.nan
                      for r, gs in top_groups.items()})
