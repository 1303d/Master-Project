"""Map label sheet and scorer: blinded sheet, separate key, complete-sheet rule, bars. Uses copies with made-up labels
(the real sheet is never filled by a test)."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
SHEET, KEY = ROOT / "reports/integration/map_label_sheet.csv", ROOT / "reports/integration/map_label_key.csv"


def test_sheet_is_blinded_and_matches_the_key():
    s = pd.read_csv(SHEET, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    k = pd.read_csv(KEY, dtype=str, keep_default_na=False)
    assert list(s.columns) == ["row_id", "role", "task_group", "skill", "label"]
    assert set(s.row_id) == set(k.row_id) and len(s) == 135                     # 100 (v1) + 35 (2026-12-06)
    assert (k.kind == "decoy").sum() == 20 and set(k.link_scope[k.kind == "real"]) == {"role", "all_roles"}
    real = k[k.kind == "real"]
    assert real["rank"].isin(["3", "4", "5"]).sum() == 67 and set(k.batch) == {"v1", "ext_2026-12-06"}
    assert not s.duplicated(["role", "task_group", "skill"]).any()
    # decoys are mixed in, not grouped at one end
    pos = [i for i, r in enumerate(s.row_id) if k.set_index("row_id").kind[r] == "decoy"]
    assert min(pos) < 30 and max(pos) > 100
    ext = [i for i, r in enumerate(s.row_id) if k.set_index("row_id").batch[r] != "v1"]
    assert min(ext) < 30 and max(ext) > 100                                     # new rows mixed in too


def fill(tmp_path, rule):
    s = pd.read_csv(SHEET, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    k = pd.read_csv(KEY, dtype=str, keep_default_na=False).set_index("row_id")
    s["label"] = [rule(k.loc[r]) for r in s.row_id]
    p = tmp_path / "sheet.csv"
    s.to_csv(p, index=False, encoding="utf-8-sig")
    return p


def test_scorer_refuses_a_partial_sheet(tmp_path):
    import score_map_labels as SC
    p = fill(tmp_path, lambda r: "1")
    s = pd.read_csv(p, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    s.loc[3, "label"] = ""
    s.to_csv(p, index=False, encoding="utf-8-sig")
    with pytest.raises(SystemExit, match="without a 1/0 label"):
        SC.score(p, KEY)


def test_scorer_lenient_labels_void_the_verdict(tmp_path):
    import score_map_labels as SC
    m = SC.score(fill(tmp_path, lambda r: "1"), KEY)
    assert m["decoy_relevant_rate"] == 1.0 and m["labels_trusted"] is False and m["role_level_verdict"].startswith("void")


def test_scorer_pass_and_fail(tmp_path):
    import score_map_labels as SC
    good = SC.score(fill(tmp_path, lambda r: "1" if r.kind == "real" else "0"), KEY)
    assert good["precision_by_link_type"]["role_level"]["precision"] == 1.0 and good["role_level_verdict"] == "pass"
    assert good["decoy_relevant_rate"] == 0.0 and set(good["precision_by_rank"]) == {"1", "2", "3", "4", "5"}
    bad = SC.score(fill(tmp_path, lambda r: "0"), KEY)
    assert bad["role_level_verdict"] == "fail" and bad["cross_role"] == "reported only, no bar"
    assert good["top3_rule"] == "keep the top 5" and good["precision_ranks_4_5"]["n"] == 44
    assert bad["top3_rule"].startswith("next release shows only the top 3")


def test_top3_rule_uses_ranks_4_and_5_only(tmp_path):
    import score_map_labels as SC
    m = SC.score(fill(tmp_path, lambda r: "1" if r.kind == "real" and r["rank"] in ("1", "2", "3") else "0"), KEY)
    assert m["precision_ranks_4_5"]["precision"] == 0.0 and m["top3_rule"].startswith("next release")
    assert m["labels_trusted"] is True


def test_extend_refuses_a_labelled_or_extended_sheet():
    import make_map_label_sheet as MK
    import pytest as _p
    with _p.raises(SystemExit, match="already extended|already has labels"):
        MK.extend()
