"""Task families v1 helpers: subset Jaccard = cluster_stability.topic_jaccard; selection; vote; cut-off; fallback."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
from task_taxonomy import families as FA  # noqa: E402
import cluster_stability as CS  # noqa: E402


def test_subset_jaccard_equals_cluster_stability():
    rng = np.random.default_rng(3)
    full = rng.integers(-1, 6, 200)
    subs = []
    for _ in range(5):
        idx = np.sort(rng.choice(200, 160, replace=False))
        lab = np.where(rng.random(160) < 0.8, full[idx], rng.integers(-1, 6, 160))
        subs.append((idx, lab))
    a, b = FA.subset_jaccard(full, subs), CS.topic_jaccard(full, subs).sort_index()
    assert list(a.index) == list(b.index) and np.allclose(a.to_numpy(), b.to_numpy())


def test_bands_and_selection():
    assert [FA.band(x) for x in (0.8, 0.75, 0.7, 0.55, 0.2)] == ["stable", "stable", "pattern", "weak", "dissolved"]
    t = pd.DataFrame({"variant": ["mcs5", "mcs10"], "median_role_families": [12, 9], "jaccard_median": [0.5, 0.9]})
    assert FA.select_variant(t) == "mcs5"
    t.median_role_families = [8, 9]
    assert FA.select_variant(t) is None


def test_families_per_role_counts_share_ge_10pct():
    posts = pd.DataFrame({"posting_id": [f"p{i}" for i in range(20)], "role_group": ["a"] * 10 + ["b"] * 10})
    found = pd.DataFrame({"posting_id": ["p0", "p1", "p0", "p11"], "family_id": [1, 1, 2, 1]})
    assert FA.families_per_role(found, posts).to_dict() == {"a": 2, "b": 1}


def test_vote_weighted_and_medoid():
    m = pd.DataFrame({"iwa_id": ["i1", "i2", "i2"], "iwa_score": [0.9, 0.5, 0.5], "dwa_id": ["d1", "d3", "d2"]})
    v = FA.vote(m)
    assert v["iwa_id"] == "i2" and v["vote_share"] == round(1.0 / 1.9, 4) and v["dwa_id"] == "d2"
    x = np.array([[1, 0], [0.9, 0.436], [0, 1.0]])
    assert FA.medoid(x) == 1


def test_cutoff_rule_lowest_borderline_tie_higher():
    t = pd.DataFrame({"cutoff": [0.10, 0.15, 0.25], "median_families": [20, 8, 2],
                      "median_borderline_share": [0.3, 0.3, 0.0]})
    assert FA.choose_cutoff(t) == 0.15


def test_fallback_uses_role_rows_for_small_cells():
    cells = pd.DataFrame({"posting_id": [f"p{i}" for i in range(35)], "role_group": "r",
                          "seniority": ["big"] * 31 + ["tiny"] * 4})
    cell_rows = pd.DataFrame({"role_group": "r", "seniority": ["big", "tiny"], "item": ["x", "x"], "share": [0.5, 1.0]})
    role_rows = pd.DataFrame({"role_group": ["r"], "seniority": ["all"], "item": ["x"], "share": [0.6]})
    out = FA.with_fallback(cell_rows, role_rows, cells, 30).set_index("seniority")
    assert out.level.to_dict() == {"big": "role_seniority", "tiny": "role"}
    assert out.share["tiny"] == 0.6 and out.cell_postings["tiny"] == 4
