"""O*NET mapping v3: occupation sets, soft prior, mean-of-top-3 IWAs, chance-corrected stability, selection, freeze."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from task_taxonomy import occupation_sets as OS, onet_v3 as V3  # noqa: E402


def test_candidate_titles_keep_only_socs_with_dwas_and_dedup_case():
    occ = pd.DataFrame({"soc": ["A", "B"], "title": ["Lawyers", "Judges"]})
    jt = pd.DataFrame({"soc": ["A", "A", "B"], "title": ["lawyers", "Attorney", "Magistrate"]})
    t = OS.candidate_titles(occ, jt, {"A"})
    assert list(t.soc) == ["A", "A"] and sorted(t.title) == ["Attorney", "Lawyers"]


def test_soc_similarity_is_best_title_per_soc():
    post = np.array([[1.0, 0.0]])
    titles = np.array([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]])
    sim, socs = OS.soc_similarity(post, titles, ["A", "A", "B"])
    assert socs == ["A", "B"] and sim.tolist() == [[1.0, 0.6]]


def _sim(top1_socs, n_socs):
    s = np.zeros((len(top1_socs), n_socs))
    s[np.arange(len(top1_socs)), top1_socs] = 1
    return s


def test_choose_share_rule_min_and_max():
    socs = [f"S{i:02d}" for i in range(20)]
    # 2 occupations reach 5% -> filled up to the minimum of 3
    r = OS.choose(_sim([0] * 60 + [1] * 40, 20), socs)
    assert r.selected.sum() == 3 and list(r.soc[r.selected][:2]) == ["S00", "S01"]
    # 15 occupations reach 5% -> capped at 12
    r = OS.choose(_sim([i % 15 for i in range(150)], 20), socs)
    assert r.selected.sum() == 12
    # contracts-size group: 10 postings, every top-1 occupation has 10% >= 5%
    r = OS.choose(_sim([0, 0, 1, 2, 3, 4, 5, 5, 5, 6], 20), socs)
    assert r.selected.sum() == 7 and r.soc.iloc[0] == "S05"


def test_bonus_is_soft_all_dwas_stay_possible():
    links = pd.DataFrame({"soc": ["X", "Y"], "dwa_id": ["d1", "d2"]})
    b = V3.bonus_matrix(["g"], {"g": {"X"}}, links, ["d1", "d2", "d3"])
    assert b.tolist() == [[V3.BONUS, 0, 0]]
    dwas = pd.DataFrame({"dwa_id": ["d1", "d2", "d3"], "iwa_id": ["i1", "i2", "i3"]})
    r = V3.rank(np.array([[0.1, 0.9, 0.5]]) + b, dwas)
    assert r.n_dwa_possible[0] == 3 and r.n_iwa_possible[0] == 3 and r.dwa_id[0] == "d2"


def test_iwa_mean_of_top3_and_fewer():
    s = np.array([[0.9, 0.8, 0.7, 0.1, 0.5, -np.inf]])
    col = np.array([0, 0, 0, 0, 1, 1])
    m = V3.iwa_matrix(s, col, 2, "mean3")
    assert m[0, 0] == pytest.approx(0.8) and m[0, 1] == pytest.approx(0.5)   # IWA 1: only one possible DWA
    assert V3.iwa_matrix(s, col, 2, "max")[0].tolist() == [0.9, 0.5]


def test_mean3_can_differ_from_dwa_first():
    dwas = pd.DataFrame({"dwa_id": ["a1", "a2", "a3", "b1", "b2", "b3"], "iwa_id": ["A", "A", "A", "B", "B", "B"]})
    s = np.array([[0.90, 0.30, 0.30, 0.85, 0.84, 0.83]])
    assert V3.rank(s, dwas, "max").iwa_id[0] == "A"
    r = V3.rank(s, dwas, "mean3")
    assert r.iwa_id[0] == "B" and r.dwa_id[0] == "b1" and r.top3_dwa[0] == ["b1", "a1"]


def test_chance_corrected_stability():
    main = pd.DataFrame({"iwa_id": list("abcd"), "n_iwa_possible": [4, 4, 4, 4]})
    s1 = pd.DataFrame({"iwa_id": list("abxx")})
    s2 = pd.DataFrame({"iwa_id": list("abcx")})
    st = V3.stability(main, [s1, s2], "iwa")
    assert st["raw"] == 0.5 and st["expected"] == 0.25 and st["corrected"] == pytest.approx(1 / 3, abs=1e-4)


def test_select_only_eligible_and_tie_goes_to_simpler():
    t = pd.DataFrame({"variant": ["V1", "V5", "V4", "V7", "V8"], "iwa_corrected": [0.1, 0.9, 0.5, 0.6, 0.6]})
    assert V3.select(t) == "V7"
    t.loc[t.variant == "V8", "iwa_corrected"] = 0.61
    assert V3.select(t) == "V8"


def test_role_map_v2_is_union_with_manual_and_within_limits():
    v2 = pd.read_csv(ROOT / "config/role_onet_map_v2.csv", dtype=str)
    manual = pd.read_csv(ROOT / "config/role_onet_map.csv", dtype=str)
    pairs = set(zip(v2.role_group, v2.soc))
    assert set(zip(manual.role_group, manual.soc)) <= pairs
    data = v2[v2.source.isin(["data", "both"])].groupby("role_group").size()
    assert data.between(OS.MIN_OCC, OS.MAX_OCC).all()
    assert any(s.startswith("23-") for s in v2.soc[v2.role_group == "contracts"])   # legal occupations for contracts


def test_repo_manifest_matches():
    import task_taxonomy_onet_v3 as R
    assert R.verify() == []


def test_freeze_never_overwrites(tmp_path):
    import task_taxonomy_onet_v3 as R
    m = tmp_path / "m.json"
    m.write_text("{}")
    with pytest.raises(SystemExit):
        R.freeze(m)
