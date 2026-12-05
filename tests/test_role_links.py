"""Role-specific group x skill links: only the role's postings count; small groups show nothing; coverage."""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
from task_taxonomy import full_v1 as FV, role_links as RL, task_skill as TS  # noqa: E402


def data():
    tasks, links, ments = [], [], []
    for i in range(40):
        p = f"p{i:02d}"
        g = "G1" if i < 20 else "G2"
        tasks.append({"task_id": f"{p}t", "posting_id": p, "group_id": g})
        if i < 12:                                   # G1 explicitly linked to s1 in 12 postings
            links.append({"posting_id": p, "task_id": f"{p}t", "skill_id": "s1", "link_type": "explicit"})
            ments.append({"posting_id": p, "skill_id": "s1"})
        ments.append({"posting_id": p, "skill_id": "s2"})
    return pd.DataFrame(links), pd.DataFrame(tasks), pd.DataFrame(ments)


def test_stats_only_use_the_sets_postings():
    lk, t, m = data()
    a = RL.stats_for([f"p{i:02d}" for i in range(20)], lk, t, m)          # G1 postings only: lift = 1, not shown
    assert a.set_index("group_id").lift["G1"] == 1.0 and not a.shown.any()
    b = RL.stats_for([f"p{i:02d}" for i in range(40)], lk, t, m)
    r = b.set_index("group_id").loc["G1"]
    assert r.support == 12 and r.lift == 2.0 and r.stable and r.shown
    full = FV.pair_stats_fast(lk, t, m, TS.MIN_SUPPORT, TS.STABLE_RESAMPLES, TS.STABLE_SEED, TS.STABLE_SHARE)
    assert full.lift.tolist() == b.lift.tolist()


def test_small_group_shows_nothing():
    lk, t, m = data()
    b = RL.stats_for([f"p{i:02d}" for i in range(3)] + [f"p{i:02d}" for i in range(20, 40)], lk, t, m)
    assert not b.shown.any() and (b.group_postings[b.group_id == "G1"] == 3).all()


def test_coverage():
    shown = pd.DataFrame({"role_group": ["r", "r"], "group_id": ["a", "b"]})
    c = RL.coverage({"r": ["a", "b", "c", "d"], "q": ["a"]}, shown)
    assert c["r"] == 0.5 and c["q"] == 0.0
