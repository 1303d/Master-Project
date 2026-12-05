"""task_scoring_v1 on synthetic fixtures only (no real labels, no model output): matching, unsure policy, no-task
table, views, diagnostics, bootstrap, and the score_tasks.py guards (frozen labels / code, eval folder, no partial)."""
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import task_scoring as SC  # noqa: E402
import score_tasks as ST  # noqa: E402

TEXT = ("You will draft memos for clients. You will review contracts weekly and maintain case files. "
        "Requirements: Python.")


def span(ev, text=TEXT):
    s = text.index(ev)
    return [(s, s + len(ev))]


def G(task, ev, unsure=False, resp="perform", i=None):
    return SC.Item(id=i or task, task=task, spans=span(ev), unsure=unsure, responsibility=resp, section="duties")


def P(task, ev, status="accepted", resp="perform", i=None):
    return SC.Item(id=i or task, task=task, spans=span(ev) if ev else [], status=status, responsibility=resp,
                   section="duties")


def one(golds, preds, mode="strict", policy="primary"):
    return SC.score_posting(TEXT, golds, preds, mode, policy)


# ---------------------------------------------------------------- compatibility + assignment
def test_exact_matches_fp_and_fn():
    r = one([G("Draft memos", "draft memos"), G("Review contracts", "review contracts")],
            [P("Draft memos", "draft memos"), P("Order lunch", "")])
    assert (r["tp"], r["fp"], r["fn"], r["neutral"]) == (1, 1, 1, 0)


def test_strict_needs_span_overlap_and_f1_05_lenient_same_sentence_and_f1_03():
    g = G("Maintain case files", "maintain case files")
    same_sentence_other_span = P("Maintain case files", "review contracts weekly")
    assert one([g], [same_sentence_other_span])["tp"] == 0                         # strict: no overlap
    assert one([g], [same_sentence_other_span], mode="lenient")["tp"] == 1         # lenient: same sentence
    weak = P("Maintain files and archive old client records", "maintain case files")  # stem F1 = 2*2/(3+6) = 0.44
    assert 0.3 <= SC.stem_f1(g.task, weak.task) < 0.5
    assert one([g], [weak])["tp"] == 0 and one([g], [weak], mode="lenient")["tp"] == 1
    other_sentence = P("Maintain case files", "draft memos for clients")
    assert one([g], [other_sentence], mode="lenient")["tp"] == 0


def test_assignment_is_global_maximum_and_order_independent():
    golds = [G("Review contracts", "review contracts"), G("Review contracts weekly", "review contracts weekly")]
    preds = [P("Review contracts weekly", "review contracts weekly"), P("Review contracts", "review contracts")]
    a, b = one(golds, preds), one(golds, preds[::-1])
    assert a["tp"] == b["tp"] == 2 and sorted(a["matches"]) == sorted(b["matches"])
    assert sorted(a["matches"]) == [("Review contracts", "Review contracts"),
                                    ("Review contracts weekly", "Review contracts weekly")]


# ---------------------------------------------------------------- unsure policy
def test_prediction_matching_an_unsure_row_is_neutral_not_fp():
    golds = [G("Draft memos", "draft memos"), G("Maintain case files", "maintain case files", unsure=True)]
    preds = [P("Draft memos", "draft memos"), P("Maintain case files", "maintain case files")]
    r = one(golds, preds)
    assert (r["tp"], r["fp"], r["fn"], r["neutral"], r["unsure_rows_matched"]) == (1, 0, 0, 1, 1)
    m = SC.prf(r["tp"], r["fp"], r["fn"])
    assert m["precision"] == 1.0 and m["recall"] == 1.0                            # neutral out of denominator
    s = one(golds, preds, policy="sensitivity")
    assert (s["tp"], s["fp"], s["fn"], s["neutral"]) == (2, 0, 0, 0)


def test_unsure_rows_are_never_false_negatives_in_primary():
    golds = [G("Draft memos", "draft memos"), G("Maintain case files", "maintain case files", unsure=True)]
    preds = [P("Draft memos", "draft memos")]
    assert one(golds, preds)["fn"] == 0 and one(golds, preds, policy="sensitivity")["fn"] == 1


def test_certain_rows_are_assigned_before_unsure_rows():
    certain = G("Review contracts weekly", "review contracts weekly")     # stem F1 with pred = 0.8
    unsure = G("Review contracts", "review contracts", unsure=True)        # stem F1 with pred = 1.0 (higher)
    pred = P("Review contracts", "review contracts")
    r = one([certain, unsure], [pred])
    assert r["matches"] == [("Review contracts weekly", "Review contracts")]   # certain wins despite lower weight
    assert (r["tp"], r["fn"], r["neutral"], r["unsure_rows_matched"]) == (1, 0, 0, 0)
    assert one([certain, unsure], [pred], policy="sensitivity")["matches"] == [("Review contracts", "Review contracts")]


def test_v2_only_the_one_to_one_unsure_match_is_neutral_leftovers_are_fp():
    golds = [G("Maintain case files", "maintain case files", unsure=True)]
    preds = [P("Maintain case files", "maintain case files", i="a"), P("Maintain the case files", "maintain case files", i="b")]
    r = one(golds, preds)
    assert (r["tp"], r["fp"], r["fn"], r["neutral"]) == (0, 1, 0, 1)      # v1 made both neutral (0 FP)
    assert r["neutral_ids"] == ["a"] or r["neutral_ids"] == ["b"]
    s = one(golds, preds, policy="sensitivity")
    assert (s["tp"], s["fp"], s["fn"]) == (1, 1, 0)


def test_v2_leftover_compatible_with_unsure_and_certain_rows_is_fp():
    golds = [G("Draft memos", "draft memos"), G("Maintain case files", "maintain case files", unsure=True)]
    preds = [P("Draft memos", "draft memos", i="d1"), P("Draft the memos", "draft memos", i="d2"),
             P("Maintain case files", "maintain case files", i="m1"), P("Maintain the case files", "maintain case files", i="m2")]
    r = one(golds, preds)
    assert (r["tp"], r["fp"], r["fn"], r["neutral"], r["unsure_rows_matched"]) == (1, 2, 0, 1, 1)
    assert SC.prf(r["tp"], r["fp"], r["fn"])["precision"] == pytest.approx(1 / 3)


def test_v2_zero_task_posting_predictions_are_fp_in_overall_precision():
    with_tasks = posting("p1", "IT", "complete_with_tasks", [G("Draft memos", "draft memos")],
                         [P("Draft memos", "draft memos")])
    zero_with_preds = posting("p2", "Legal", "complete_no_tasks", [],
                              [P("Draft memos", "draft memos", i="z1"), P("Review contracts", "review contracts", i="z2")])
    zero_empty = posting("p3", "Legal", "complete_no_tasks", [], [])
    for policy in SC.POLICIES:
        r = SC.score_set([with_tasks, zero_with_preds, zero_empty], "raw", "strict", policy, n_boot=50)
        assert (r["micro"]["tp"], r["micro"]["fp"], r["micro"]["fn"]) == (1, 2, 0)   # v1: fp 0 (posting skipped)
        assert r["micro"]["precision"] == pytest.approx(1 / 3) and r["micro"]["recall"] == 1.0
        assert r["fp_in_zero_task_postings"] == 2 and r["n_postings_scored"] == 3
        assert r["by_sector"]["Legal"] == {"tp": 0, "fp": 2, "fn": 0, "precision": 0.0, "recall": None, "f1": None}
        assert r["no_task_table"] == {"gold_no_task&model_no_task": 1, "gold_no_task&model_tasks": 1,
                                      "gold_tasks&model_no_task": 0, "gold_tasks&model_tasks": 1}
        assert r["macro"]["recall"] == 1.0                                           # undefined recall left out
    with pytest.raises(ValueError):
        SC.score_set([posting("p4", "IT", "complete_no_tasks", [G("Draft memos", "draft memos")], [])],
                     "raw", "strict", "primary", n_boot=10)


def test_extra_prediction_on_a_certain_row_is_fp_and_counted_as_over_split():
    golds = [G("Draft memos", "draft memos")]
    preds = [P("Draft memos", "draft memos", i="a"), P("Draft the memos", "draft memos", i="b")]
    r = one(golds, preds)
    assert (r["tp"], r["fp"], r["over_split"]) == (1, 1, 1)


def test_over_merge_diagnostic():
    golds = [G("Review contracts", "review contracts"), G("Review contracts weekly", "review contracts weekly")]
    preds = [P("Review contracts weekly", "review contracts weekly")]
    r = one(golds, preds)
    assert r["tp"] == 1 and r["fn"] == 1 and r["over_merge"] == 1


# ---------------------------------------------------------------- set level
def posting(pid, sector, status, golds, preds):
    return {"posting_id": pid, "sector": sector, "text": TEXT, "gold_status": status, "golds": golds, "preds": preds}


def test_views_no_task_table_sectors_and_responsibility():
    ps = [posting("p1", "IT", "complete_with_tasks", [G("Draft memos", "draft memos", resp="perform")],
                  [P("Draft memos", "draft memos", resp="assist"),
                   P("Review contracts", "review contracts", status="review"),
                   P("Bad", "", status="rejected_schema")]),
          posting("p2", "Legal", "complete_no_tasks", [], [P("Draft memos", "draft memos")])]
    raw = SC.score_set(ps, "raw", "strict", "primary", n_boot=50)
    kept = SC.score_set(ps, "kept", "strict", "primary", n_boot=50)
    acc = SC.score_set(ps, "accepted", "strict", "primary", n_boot=50)
    assert (raw["micro"]["tp"], raw["micro"]["fp"]) == (1, 2)                 # rejected_schema not counted; p2 pred = FP
    assert (kept["micro"]["fp"], acc["micro"]["fp"]) == (2, 1)
    assert raw["n_postings_scored"] == 2 and raw["fp_in_zero_task_postings"] == 1
    assert raw["no_task_table"]["gold_no_task&model_tasks"] == 1 and raw["no_task_table"]["gold_tasks&model_tasks"] == 1
    assert set(raw["by_sector"]) == {"IT", "Legal"}
    assert raw["responsibility"] == {"n": 1, "agreement": 0.0, "confusion": {"perform->assist": 1}}
    with pytest.raises(ValueError):
        SC.score_set([posting("p3", "IT", "in_progress", [], [])], "raw", "strict", "primary", n_boot=10)


def test_bootstrap_is_deterministic_and_contains_the_point_estimate():
    ps = [posting(f"p{i}", "IT", "complete_with_tasks", [G("Draft memos", "draft memos"),
                                                       G("Review contracts", "review contracts")],
                  [P("Draft memos", "draft memos")] + ([P("Order lunch", "")] if i % 2 else []))
          for i in range(6)]
    a = SC.score_set(ps, "raw", "strict", "primary", n_boot=500)
    b = SC.score_set(ps, "raw", "strict", "primary", n_boot=500)
    assert a["micro_ci95"] == b["micro_ci95"]
    lo, hi = a["micro_ci95"]["precision"]
    assert lo <= a["micro"]["precision"] <= hi
    assert len(SC.score_all(ps, n_boot=20)) == 2 * 3 * 2                       # policies x views x modes


# ---------------------------------------------------------------- score_tasks.py guards
def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_guard_labels_hash(tmp_path):
    lab = tmp_path / "labels.xlsx"
    lab.write_bytes(b"labels")
    man = tmp_path / "ref.json"
    man.write_text(json.dumps({"sha256": _sha(lab)}))
    assert ST.check_labels(lab, man)["sha256"] == _sha(lab)
    lab.write_bytes(b"changed")
    with pytest.raises(SystemExit):
        ST.check_labels(lab, man)


def test_guard_scoring_code_frozen(tmp_path):
    for f in ST.SCORING_FILES:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text(f"code {f}")
    man = tmp_path / "exec.json"
    man.write_text(json.dumps({"scoring": {"scoring_version": SC.SCORING_VERSION,
                                           "code_sha256": {f: _sha(tmp_path / f) for f in ST.SCORING_FILES}}}))
    ST.check_scoring_frozen(man, tmp_path)
    (tmp_path / ST.SCORING_FILES[0]).write_text("edited")
    with pytest.raises(SystemExit):
        ST.check_scoring_frozen(man, tmp_path)
    with pytest.raises(SystemExit):
        ST.check_scoring_frozen(tmp_path / "missing.json", tmp_path)


def _run(tmp_path, name, statuses, gate="gate_v2.2"):
    d = tmp_path / name
    d.mkdir()
    pd.DataFrame({"posting_id": list(statuses), "status": list(statuses.values())}).to_csv(d / "posting_status.csv", index=False)
    pd.DataFrame({"posting_id": ["a"], "gate_version": [gate]}).to_csv(d / "task_statements.csv", index=False)
    return d


def test_guard_run_folder_complete_and_eval_only(tmp_path):
    ok = _run(tmp_path, "tasks_v2_m_eval25", {"a": "done", "b": "no_tasks"})
    assert len(ST.check_run_complete(ok, ["a", "b"], "gate_v2.2")) == 1
    smoke = _run(tmp_path, "tasks_v2_m_pilot30", {"a": "done", "b": "done"})
    with pytest.raises(SystemExit):
        ST.check_run_complete(smoke, ["a", "b"], "gate_v2.2")                  # never the smoke folder
    partial = _run(tmp_path, "x_eval25", {"a": "done", "b": "in_flight"})
    with pytest.raises(SystemExit):
        ST.check_run_complete(partial, ["a", "b"], "gate_v2.2")                # no partial scoring
    missing = _run(tmp_path, "y_eval25", {"a": "done"})
    with pytest.raises(SystemExit):
        ST.check_run_complete(missing, ["a", "b"], "gate_v2.2")
    gate = _run(tmp_path, "z_eval25", {"a": "done", "b": "done"}, gate="gate_v9")
    with pytest.raises(SystemExit):
        ST.check_run_complete(gate, ["a", "b"], "gate_v2.2")


def test_gold_loader_reads_unsure_and_requires_exact_evidence(tmp_path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.create_sheet("E01")
    ws.append(["posting_id", "p1"]); ws.append(["title", "t"]); ws.append(["annotation_status", "complete_with_tasks"])
    ws.append(["text"]); ws.append([TEXT]); ws.append([]); ws.append(["task_index"])
    ws.append([1, "Draft memos", "draft memos", "duties", "perform", "n", ""])
    ws.append([2, "Maintain case files", "maintain case files", "duties", "perform", "y", ""])
    wb.save(tmp_path / "g.xlsx")
    g = ST.load_gold(tmp_path / "g.xlsx", {"p1": TEXT})["p1"]
    assert g["gold_status"] == "complete_with_tasks" and [x.unsure for x in g["golds"]] == [False, True]
    assert g["golds"][0].spans == span("draft memos")
    ws["C9"] = "maintain  case files"                                             # not exact
    wb.save(tmp_path / "g.xlsx")
    with pytest.raises(SystemExit):
        ST.load_gold(tmp_path / "g.xlsx", {"p1": TEXT})


def test_prediction_loader_uses_all_occurrences_and_drops_unlocated():
    ts = pd.DataFrame({"task_statement_id": ["p:1", "p:2"], "posting_id": ["p", "p"], "task": ["Draft memos", "X"],
                       "section": ["duties", "duties"], "responsibility": ["perform", "perform"],
                       "status": ["accepted", "rejected_evidence_not_found"], "evidence_start": ["9", "-1"],
                       "evidence_end": ["20", "-1"], "all_starts": ["9;40", ""]}, dtype=str)
    p = ST.load_preds(ts)["p"]
    assert p[0].spans == [(9, 20), (40, 51)] and p[1].spans == []
