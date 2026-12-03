"""Core / Optional requirement tags per role group, and the bootstrap flip test that chose the Core cut-off.

Definitions (fixed 2026-12-03, before the flip test was run):
- Unit: a skill counts once per posting (presence), by resolved skill ID (canonical_skill_id). Role group sizes come
  from data/batch/batch3s_2000.csv (postings with no extracted skill still count in the denominator).
- share = postings in the role group listing the skill / postings in the role group.
- Tag: Core if share >= CORE_CUTOFF; Optional if OPTIONAL_FLOOR <= share < CORE_CUTOFF and the skill is in
  >= OPTIONAL_MIN_POSTINGS postings of the group; otherwise not listed.
- Flip test: per role group, FLIP_RESAMPLES bootstrap resamples of its postings (seed FLIP_SEED; the same resamples for
  every candidate cut-off). flip rate = share of resamples where a skill's tag differs from its full-data tag.
  borderline = flip rate >= BORDERLINE_FLIP.
- Selection rule: among CANDIDATE_CUTOFFS with a median (over role groups) of >= MIN_MEDIAN_CORE Core skills, choose the
  one with the lowest median share of borderline Core skills (groups with no Core skill are left out of that median).
  Tie (4 decimals): the higher cut-off. No candidate qualifies: stop and report all of them.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

CORE_CUTOFF = 0.25            # PROVISIONAL: chosen by flip-test rule 2026-12-03, pending confirmation
OPTIONAL_FLOOR = 0.05         # provisional
OPTIONAL_MIN_POSTINGS = 3
CANDIDATE_CUTOFFS = (0.25, 0.33, 0.50)
FLIP_RESAMPLES = 1000
FLIP_SEED = 20261203
BORDERLINE_FLIP = 0.10
MIN_MEDIAN_CORE = 5
CORE, OPTIONAL, NOT_LISTED = "Core", "Optional", ""
_EPS = 1e-9                   # share == cut-off counts as reaching it despite float rounding


def tags(counts: np.ndarray, n: int, cutoff: float, floor: float = OPTIONAL_FLOOR,
         min_postings: int = OPTIONAL_MIN_POSTINGS) -> np.ndarray:
    """Tag per skill from its posting counts in a group of n postings (works on any array shape)."""
    share = counts / n
    core = share >= cutoff - _EPS
    opt = ~core & (share >= floor - _EPS) & (counts >= min_postings)
    return np.where(core, CORE, np.where(opt, OPTIONAL, NOT_LISTED))


def presence(mentions: pd.DataFrame, posting_ids: list[str]) -> tuple[np.ndarray, list[str]]:
    """0/1 matrix postings x skills (skill counted once per posting). mentions: posting_id, skill_id."""
    m = mentions[mentions.posting_id.isin(posting_ids)].drop_duplicates(["posting_id", "skill_id"])
    skills = sorted(m.skill_id.unique())
    row = {p: i for i, p in enumerate(posting_ids)}
    col = {s: j for j, s in enumerate(skills)}
    x = np.zeros((len(posting_ids), len(skills)), dtype=np.int32)
    x[m.posting_id.map(row).to_numpy(), m.skill_id.map(col).to_numpy()] = 1
    return x, skills


def resample_counts(x: np.ndarray, n_resamples: int = FLIP_RESAMPLES, seed=FLIP_SEED) -> np.ndarray:
    """Skill counts in each bootstrap resample of the postings (rows of x): shape (n_resamples, n_skills)."""
    rng = np.random.default_rng(seed)
    n = x.shape[0]
    w = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(n_resamples)])
    return w @ x


def flip_rates(x: np.ndarray, cutoff: float, boot: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(full-data tag, share, flip rate) per skill; boot = resample_counts(x)."""
    n = x.shape[0]
    full_counts = x.sum(axis=0)
    full = tags(full_counts, n, cutoff)
    return full, full_counts / n, (tags(boot, n, cutoff) != full).mean(axis=0)


def select_cutoff(table: pd.DataFrame) -> tuple[float | None, pd.DataFrame]:
    """table: cutoff, role_group, core, borderline_core_share -> (chosen cut-off or None, per-cut-off medians)."""
    med = table.groupby("cutoff").agg(median_core=("core", "median"),
                                      median_borderline_core_share=("borderline_core_share", "median")).reset_index()
    med["median_borderline_core_share"] = med.median_borderline_core_share.round(4)
    med["qualifies"] = med.median_core >= MIN_MEDIAN_CORE
    q = med[med.qualifies]
    if q.empty:
        return None, med
    best = q.sort_values(["median_borderline_core_share", "cutoff"], ascending=[True, False]).iloc[0]
    return float(best.cutoff), med
