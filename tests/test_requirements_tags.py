"""Core/Optional tags and the flip test (synthetic data only)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import requirements_tags as RT  # noqa: E402


def matrix(n, counts):
    """n postings x len(counts) skills; skill j is present in the first counts[j] postings."""
    x = np.zeros((n, len(counts)), dtype=np.int32)
    for j, c in enumerate(counts):
        x[:c, j] = 1
    return x


def test_tags_definition():
    t = RT.tags(np.array([10, 9, 3, 2, 1]), 40, 0.25)       # shares 0.25, 0.225, 0.075, 0.05, 0.025
    assert list(t) == [RT.CORE, RT.OPTIONAL, RT.OPTIONAL, RT.NOT_LISTED, RT.NOT_LISTED]   # 2 postings < 3


def test_fixed_seed_gives_identical_output():
    x = matrix(60, [60, 30, 15, 5, 2])
    a, b = RT.resample_counts(x, 200, seed=[RT.FLIP_SEED, 0]), RT.resample_counts(x, 200, seed=[RT.FLIP_SEED, 0])
    assert np.array_equal(a, b)
    for k, v in zip(RT.flip_rates(x, 0.25, a), RT.flip_rates(x, 0.25, b)):
        assert np.array_equal(k, v)


def test_skill_exactly_at_cutoff_flips_often():
    x = matrix(40, [10])                                     # share exactly 0.25 -> Core
    full, share, flip = RT.flip_rates(x, 0.25, RT.resample_counts(x))
    assert full[0] == RT.CORE and share[0] == 0.25
    assert flip[0] >= 0.4 and flip[0] >= RT.BORDERLINE_FLIP


def test_skill_in_every_posting_never_flips():
    x = matrix(30, [30, 12])
    full, _, flip = RT.flip_rates(x, 0.50, RT.resample_counts(x))
    assert full[0] == RT.CORE and flip[0] == 0.0


def _table(rows):
    return pd.DataFrame(rows, columns=["cutoff", "role_group", "core", "borderline_core_share"])


def test_selection_rule_on_synthetic_case():
    t = _table([(0.25, "a", 9, 0.30), (0.25, "b", 7, 0.20), (0.25, "c", 6, 0.40),     # median core 7, bl 0.30
                (0.33, "a", 6, 0.10), (0.33, "b", 5, 0.20), (0.33, "c", 5, 0.10),     # median core 5, bl 0.10
                (0.50, "a", 2, 0.00), (0.50, "b", 1, 0.00), (0.50, "c", 0, None)])   # median core 1: not eligible
    chosen, med = RT.select_cutoff(t)
    assert chosen == 0.33
    assert list(med.qualifies) == [True, True, False]


def test_selection_tie_takes_higher_and_none_qualifies_returns_none():
    tie = _table([(0.25, "a", 8, 0.2), (0.25, "b", 8, 0.2), (0.33, "a", 6, 0.2), (0.33, "b", 6, 0.2)])
    assert RT.select_cutoff(tie)[0] == 0.33
    none = _table([(0.25, "a", 4, 0.1), (0.25, "b", 3, 0.1), (0.5, "a", 1, 0.0), (0.5, "b", 0, None)])
    assert RT.select_cutoff(none)[0] is None


def test_presence_counts_skill_once_per_posting():
    m = pd.DataFrame({"posting_id": ["p1", "p1", "p2"], "skill_id": ["S1", "S1", "S1"]})
    x, skills = RT.presence(m, ["p1", "p2", "p3"])
    assert skills == ["S1"] and x[:, 0].tolist() == [1, 1, 0]
