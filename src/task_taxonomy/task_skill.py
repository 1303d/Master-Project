"""Stage g: task -> skill links, WITHIN the posting only (2026-12-03). No LLM matcher.

explicit link = a skill mention from the same posting whose evidence overlaps the sentence holding the task's evidence,
                or whose skill name appears in the task's evidence (case-insensitive, whole words).
posting link  = the skill is in the same posting, but not in that sentence (weak).
A mention from another posting can never link: candidates are taken per posting_id.

Cross-posting statistics per (task group, skill) over explicit links: support = postings with the pair;
lift = P(skill | task group) / P(skill); stable = lift > 1 in >= STABLE_SHARE of bootstrap resamples of the postings.
Values are "Pending" when support < MIN_SUPPORT.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

import task_extraction as TE
import task_scoring_v3 as SV

MIN_SUPPORT, STABLE_SHARE, STABLE_RESAMPLES, STABLE_SEED = 5, 0.90, 200, 20261203
PENDING = "Pending"
EXPLICIT, POSTING = "explicit", "posting"


def _name_in(name: str, evidence: str) -> bool:
    name = (name or "").strip()
    return bool(name) and re.search(r"(?<![\w])" + re.escape(name.lower()) + r"(?![\w])", evidence.lower()) is not None


def link_posting(text: str, tasks: pd.DataFrame, mentions: pd.DataFrame) -> pd.DataFrame:
    """tasks: task_id, evidence, spans (list of (s, e)) of ONE posting; mentions: skill_id, skill, skill_name, evidence
    of the SAME posting. One row per (task_id, skill_id), the strongest link type kept."""
    m_spans = [SV.pred_spans(text, ev)[0] for ev in mentions.evidence]
    rows = []
    for t in tasks.itertuples():
        sents = [TE.sentence_span(text, s, e) for s, e in t.spans]
        for (m, spans) in zip(mentions.itertuples(), m_spans):
            in_sent = any(ms < se and me > ss for ms, me in spans for ss, se in sents)
            named = _name_in(m.skill, t.evidence) or _name_in(m.skill_name, t.evidence)
            rows.append({"task_id": t.task_id, "skill_id": m.skill_id, "statement_id": m.statement_id,
                         "link_type": EXPLICIT if (in_sent or named) else POSTING,
                         "why": "+".join(w for w, ok in (("sentence", in_sent), ("name", named)) if ok) or "same_posting"})
    if not rows:
        return pd.DataFrame(columns=["task_id", "skill_id", "statement_id", "link_type", "why"])
    r = pd.DataFrame(rows)
    r["_rank"] = (r.link_type == EXPLICIT).astype(int)
    return (r.sort_values(["task_id", "skill_id", "_rank", "statement_id"], ascending=[True, True, False, True])
             .drop_duplicates(["task_id", "skill_id"]).drop(columns="_rank").reset_index(drop=True))


def link_all(texts: dict, tasks: pd.DataFrame, mentions: pd.DataFrame) -> pd.DataFrame:
    """Per posting: tasks of that posting x mentions of that posting only."""
    out = []
    for pid, t in tasks.groupby("posting_id"):
        lk = link_posting(texts[pid], t, mentions[mentions.posting_id == pid])
        lk.insert(0, "posting_id", pid)
        out.append(lk)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def pair_stats(links: pd.DataFrame, tasks: pd.DataFrame, mentions: pd.DataFrame) -> pd.DataFrame:
    """Support / lift / stable per (group_id, skill_id) of explicit links; 'Pending' when support < MIN_SUPPORT."""
    ex = links[links.link_type == EXPLICIT].merge(tasks[["task_id", "group_id"]], on="task_id")
    posts = sorted(set(tasks.posting_id))
    n = len(posts)
    pair_posts = ex.groupby(["group_id", "skill_id"]).posting_id.agg(lambda s: set(s))
    group_posts = tasks.groupby("group_id").posting_id.agg(set)
    skill_posts = mentions[mentions.posting_id.isin(posts)].groupby("skill_id").posting_id.agg(set)
    rng = np.random.default_rng(STABLE_SEED)
    draws = [list(rng.choice(posts, n, replace=True)) for _ in range(STABLE_RESAMPLES)] if n else []
    rows = []
    for (g, s), pp in pair_posts.items():
        sup = len(pp)
        row = {"group_id": g, "skill_id": s, "support": sup, "lift": PENDING, "stable": PENDING}
        if sup >= MIN_SUPPORT:
            def lift(sample):
                c = pd.Series(sample).value_counts()
                cnt = lambda ps: int(sum(c.get(p, 0) for p in ps))
                gp, sp, both = cnt(group_posts[g]), cnt(skill_posts.get(s, set())), cnt(pp)
                return (both / gp) / (sp / len(sample)) if gp and sp else 0.0
            row["lift"] = round(lift(posts), 4)
            row["stable"] = bool(np.mean([lift(d) > 1 for d in draws]) >= STABLE_SHARE)
        rows.append(row)
    return pd.DataFrame(rows, columns=["group_id", "skill_id", "support", "lift", "stable"])
