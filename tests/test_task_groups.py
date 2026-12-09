"""Task groups v1 helpers: co-association consensus, swap keep share, top-10 overlap, representatives, selection."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
from task_taxonomy import groups as GR  # noqa: E402


def test_coassoc_threshold_and_min_members():
    n = 12
    idx = np.arange(n)
    # tasks 0-5 always together; 6-9 together in 2 of 3 runs (0.67 < 0.7); 10, 11 noise
    a = np.array([0] * 6 + [1] * 4 + [-1, -1])
    b = np.array([0] * 6 + [1, 1, 2, 2] + [-1, -1])
    lab, info = GR.coassoc_groups(n, [(idx, a), (idx, a), (idx, b)])
    assert (lab[:6] == 0).all() and (lab[6:] == -1).all() and info["groups"] == 1
    lab2, _ = GR.coassoc_groups(n, [(idx, a), (idx, a), (idx, b)], min_members=7)
    assert (lab2 == -1).all()


def test_coassoc_uses_runs_where_both_present():
    idx_all, idx_part = np.arange(6), np.array([0, 1, 2, 3, 4])
    lab, _ = GR.coassoc_groups(6, [(idx_all, np.zeros(6, int)), (idx_part, np.array([0, 0, 0, 0, 0]))])
    assert (lab == 0).all()


def test_keep_share_matching_and_singletons():
    a = np.array([0, 0, 0, 1, 1, -1])
    b = np.array([5, 5, 7, 6, 6, -1])
    assert GR.keep_share(a, b) == 5 / 6
    assert GR.keep_share(a, b, weight=np.array([1, 1, 4, 1, 1, 1])) == 5 / 9


def test_top10_overlap_identical_when_one_dominant_set():
    posts = pd.DataFrame({"posting_id": [f"p{i}" for i in range(50)], "role_group": "r"})
    found = pd.DataFrame({"posting_id": [f"p{i}" for i in range(50) for _ in range(3)],
                          "g": [x for _ in range(50) for x in ("a", "b", "c")]})
    ov = GR.top10_overlap(found, posts, "g")
    assert ov["r"] == 1.0
    pd.testing.assert_series_equal(ov, GR.top10_overlap(found, posts, "g"))


def test_representatives_top3_by_mentions():
    m = pd.DataFrame({"role_group": "r", "grp": "G", "group_id": ["t1", "t2", "t2", "t3", "t3", "t3", "t4"],
                      "posting_id": ["p1", "p1", "p2", "p1", "p2", "p3", "p9"]})
    r = GR.representatives(m, "grp")
    assert list(r.group_id) == ["t3", "t2", "t1"] and list(r.mentions) == [3, 2, 1]


def test_select_rule():
    t = pd.DataFrame({"option": ["A", "B"], "top10_overlap_median": [0.60, 0.61], "usefulness": [12, 11]})
    assert GR.select(t) == "A"                                   # tie within 0.02 -> A
    t.top10_overlap_median = [0.5, 0.7]
    assert GR.select(t) == "B"
    t.usefulness = [12, 3]
    assert GR.select(t) == "A"
    t.usefulness = [1, 3]
    assert GR.select(t) is None
