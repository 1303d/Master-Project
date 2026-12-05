"""Full task taxonomy v1 helpers: fast pair stats = slice pair stats; role stats + flip test; representative text."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
from task_taxonomy import full_v1 as FV, task_skill as TS  # noqa: E402


def toy(seed=0):
    rng = np.random.default_rng(seed)
    posts = [f"p{i:02d}" for i in range(40)]
    tasks, ments, links = [], [], []
    for p in posts:
        for k in range(3):
            g = f"g{rng.integers(0, 4)}"
            tid = f"{p}_t{k}"
            tasks.append({"task_id": tid, "group_id": g, "posting_id": p})
            for s in rng.choice(["s1", "s2", "s3"], 2, replace=False):
                if (g == "g0" and s == "s1") or rng.random() < 0.3:
                    links.append({"posting_id": p, "task_id": tid, "skill_id": s, "link_type": "explicit"})
        for s in ("s1", "s2", "s3"):
            if rng.random() < 0.6:
                ments.append({"posting_id": p, "skill_id": s})
    return pd.DataFrame(links).drop_duplicates(["task_id", "skill_id"]), pd.DataFrame(tasks), pd.DataFrame(ments)


def test_fast_pair_stats_equals_slice_pair_stats():
    links, tasks, ments = toy()
    slow = TS.pair_stats(links, tasks, ments).sort_values(["group_id", "skill_id"]).reset_index(drop=True)
    fast = FV.pair_stats_fast(links, tasks, ments, TS.MIN_SUPPORT, TS.STABLE_RESAMPLES, TS.STABLE_SEED,
                              TS.STABLE_SHARE)
    assert (slow.support == fast.support).all() and (slow.lift != TS.PENDING).sum() >= 3
    for a, b in zip(slow.lift, fast.lift):
        assert a == b or abs(float(a) - float(b)) < 1e-9
    assert list(slow.stable) == list(fast.stable)


def cells(n, rg="r", sen="s"):
    return pd.DataFrame({"posting_id": [f"{rg}{sen}{i}" for i in range(n)], "role_group": rg, "seniority": sen})


def test_role_stats_shares_min_group_and_determinism():
    c = pd.concat([cells(40), cells(10, sen="small")])
    found = pd.DataFrame({"posting_id": [f"rs{i}" for i in range(20)] + ["rsmall0"], "item": ["a"] * 20 + ["a"]})
    r = FV.role_stats(found, c, "item")
    big = r[r.seniority == "s"].iloc[0]
    assert big.n_postings == 40 and big.n_found == 20 and big.share == 0.5 and big.also_common
    assert big.flip_rate < 0.01 and big.line_stable
    small = r[r.seniority == "small"].iloc[0]
    assert small.group_size == "too_small" and pd.isna(small.also_common)
    pd.testing.assert_frame_equal(r, FV.role_stats(found, c, "item"))


def test_item_exactly_at_the_line_flips_often():
    found = pd.DataFrame({"posting_id": [f"rs{i}" for i in range(25)], "item": "edge"})
    r = FV.role_stats(found, cells(100), "item").iloc[0]
    assert r.share == 0.25 and r.also_common and 0.3 < r.flip_rate < 0.7 and not r.line_stable


def test_representative_most_frequent_then_smallest_id():
    rows = pd.DataFrame({"group_id": ["g", "g", "g", "h", "h"], "task_statement_id": ["3", "1", "2", "9", "8"],
                         "task": ["Review contracts", "Review  CONTRACTS", "Draft notes", "B", "A"]})
    rep = FV.representative(rows)
    assert rep["g"] == "Review  CONTRACTS" and rep["h"] == "A"


def test_bottom_share_includes_ties():
    s = pd.Series([0.1, 0.2, 0.2, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1])
    assert FV.bottom_share(s).sum() == 1
