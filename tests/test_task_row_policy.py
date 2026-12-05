"""Task row policy v1: categories, precedence, auto-fix, unknown flags, determinism."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
import task_row_policy as P  # noqa: E402

POL = P.load(P.POLICY_V1)
POL11 = P.load()


def rows():
    return pd.DataFrame([
        {"task_statement_id": "a", "status": "accepted", "flags": "", "responsibility": "perform", "r13_computed": "perform"},
        {"task_statement_id": "b", "status": "review", "flags": "coordinated_objects; long_task_text",
         "responsibility": "perform", "r13_computed": "perform"},
        {"task_statement_id": "c", "status": "review", "flags": "r13_responsibility_disagrees:lead; coordinated_objects",
         "responsibility": "perform", "r13_computed": "lead"},
        {"task_statement_id": "d", "status": "review", "flags": "verb_not_in_evidence; responsibility_mismatch",
         "responsibility": "perform", "r13_computed": "assist"},
        {"task_statement_id": "e", "status": "rejected_duplicate", "flags": "", "responsibility": "perform",
         "r13_computed": "perform"},
        {"task_statement_id": "f", "status": "review", "flags": "responsibility_ambiguous",
         "responsibility": "assist", "r13_computed": "assist"},
    ])


def test_policy_lists_every_flag_once():
    groups = [POL["informational"], POL["auto_fix"], POL["blocking"]]
    assert sum(len(g) for g in groups) == len(set().union(*groups)) == 21
    assert POL["version"] == "task_row_policy_v1"


def test_categories_precedence_and_auto_fix():
    out = P.apply(rows(), POL).set_index("task_statement_id")
    assert out.policy_category.to_dict() == {"a": "accepted", "b": "informational", "c": "auto_fixed",
                                             "d": "blocked", "e": "blocked", "f": "auto_fixed"}
    assert out.usable.to_dict() == {"a": True, "b": True, "c": True, "d": False, "e": False, "f": True}
    assert out.responsibility["c"] == "lead" and out.responsibility_model["c"] == "perform"
    assert out.responsibility["d"] == "perform"                       # blocked rows are not auto-fixed
    assert out.responsibility_changed.to_dict() == {"a": False, "b": False, "c": True, "d": False, "e": False,
                                                    "f": False}
    assert out.blocking_flags["d"] == "verb_not_in_evidence" and out.auto_fix_flags["c"] == "r13_responsibility_disagrees"


def test_unknown_flag_stops():
    r = rows()
    r.loc[0, "flags"] = "brand_new_flag"
    assert P.unknown_flags(r, POL) == {"brand_new_flag": 1}
    with pytest.raises(P.UnknownFlag):
        P.apply(r, POL)


def test_deterministic_and_order_independent():
    a = P.apply(rows(), POL)
    b = P.apply(rows(), POL)
    pd.testing.assert_frame_equal(a, b)
    c = P.apply(rows().iloc[::-1].reset_index(drop=True), POL).set_index("task_statement_id").sort_index()
    pd.testing.assert_frame_equal(a.set_index("task_statement_id").sort_index(), c)


def test_v1_1_keeps_model_label_and_moves_r13_flags_to_informational():
    assert POL11["version"] == "task_row_policy_v1_1" and POL11["auto_fix"] == set()
    assert POL["auto_fix"] <= POL11["informational"] and POL11["blocking"] == POL["blocking"]
    out = P.apply(rows(), POL11).set_index("task_statement_id")
    assert out.policy_category.to_dict() == {"a": "accepted", "b": "informational", "c": "informational",
                                             "d": "blocked", "e": "blocked", "f": "informational"}
    assert out.responsibility["c"] == "perform" and out.responsibility_rule_v1["c"] == "lead"
    assert not out.responsibility_changed.any()
    pd.testing.assert_frame_equal(P.apply(rows(), POL11), P.apply(rows(), POL11))
