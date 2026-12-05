"""Section rules computed per request (pure; no I/O). Thresholds come from the settings table (config/serving_v1.yaml).

needed_for_tasks (final link rule, 2026-12-05):
  1. role-level displayable IWA group x skill pairs (role_group_skill_stats, shown) -> link_scope = "role";
  2. then cross-role displayable pairs (group_skill_stats, shown) for the same groups, only for skills found in
     >= cross_role_min_role_postings postings of that role group, and not already given by step 1
     -> link_scope = "all_roles".
common_for_role: skills with share >= common_share in a cell (or role after fallback) with >= min_postings_cell
  postings, minus needed_for_tasks.
"""
from __future__ import annotations

import pandas as pd


def needed_for_tasks(role_links: pd.DataFrame, cross_links: pd.DataFrame, role_counts: dict, iwa_ids: list[str],
                     min_role_postings: int) -> pd.DataFrame:
    """role_links / cross_links: iwa_id, skill_id, support, lift (shown rows only). role_counts: skill_id -> postings
    of the role group with the skill. -> iwa_id, skill_id, support, lift, link_scope (sorted, deterministic)."""
    cols = ["iwa_id", "skill_id", "support", "lift", "link_scope"]
    r = role_links[role_links.iwa_id.isin(iwa_ids)].assign(link_scope="role")
    c = cross_links[cross_links.iwa_id.isin(iwa_ids)].assign(link_scope="all_roles")
    c = c[pd.to_numeric(c.skill_id.map(role_counts), errors="coerce").fillna(0).to_numpy() >= min_role_postings]
    have = set(zip(r.iwa_id, r.skill_id))
    c = c[[(a, b) not in have for a, b in zip(c.iwa_id, c.skill_id)]] if len(c) else c
    out = pd.concat([r[cols], c[cols]], ignore_index=True) if len(r) or len(c) else pd.DataFrame(columns=cols)
    out["_s"] = (out.link_scope != "role").astype(int)
    return out.sort_values(["iwa_id", "_s", "support", "lift", "skill_id"], ascending=[True, True, False, False, True]) \
              .drop(columns="_s").reset_index(drop=True)


def common_for_role(role_skills: pd.DataFrame, common_share: float, min_postings: int, exclude: set) -> pd.DataFrame:
    """role_skills: rows of role_skill_stats for one (role, seniority) block."""
    x = role_skills[(role_skills.share >= common_share - 1e-9) & (role_skills.n_postings >= min_postings)]
    x = x[~x.skill_id.isin(exclude)]
    return x.sort_values(["share", "skill_id"], ascending=[False, True]).reset_index(drop=True)
