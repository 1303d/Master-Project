"""Task scorer v3 (synthetic text only; no real postings)."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import task_scoring_v3 as SV  # noqa: E402
import score_tasks_v3 as CLI  # noqa: E402

TEXT = ("About us: we build widgets. Responsibilities: Design, develop and test reports for the finance team. "
        "Monitor servers by interacting with the end-user. Requirements: 3 years of SQL.")
EV_REPORTS = "Design, develop and test reports for the finance team"
EV_MONITOR = "Monitor servers by interacting with the end-user"


def gold(i, task, ev, **k):
    return SV.Item(id=f"g{i}", task=task, spans=SV.gold_spans(TEXT, ev), index=i, evidence=ev, **k)


def pred(i, task, ev, **k):
    return SV.Item(id=f"p{i}", task=task, spans=SV.pred_spans(TEXT, ev)[0], index=i, evidence=ev, **k)


# ---------------------------------------------------------------- lemmatiser
@pytest.mark.parametrize("forms", [("manage", "manages", "managed", "managing"), ("run", "runs", "running", "ran"),
                                   ("plan", "planned", "planning"), ("apply", "applies", "applied", "applying"),
                                   ("process", "processes", "processed", "processing"), ("lead", "leads", "led"),
                                   ("embed", "embedded", "embeds"), ("use", "uses", "used", "using"),
                                   ("focus", "focuses", "focused"), ("create", "creates", "creating")])
def test_verb_lemma_same_for_every_form(forms):
    assert len({SV.verb_lemma(f) for f in forms}) == 1


def test_main_verb_skips_adverb_and_to_but_not_apply():
    assert SV.main_verb("Proactively monitor servers") == SV.verb_lemma("monitor")
    assert SV.main_verb("to design reports") == SV.verb_lemma("design")
    assert SV.main_verb("Apply patches") == SV.verb_lemma("apply")
    assert SV.main_verb("Design reports") != SV.main_verb("Develop reports")


# ---------------------------------------------------------------- matching
def test_gold_against_itself_is_one_strict():
    g = [gold(0, "Design reports for the finance team", EV_REPORTS),
         gold(1, "Develop reports for the finance team", EV_REPORTS),
         gold(2, "Monitor servers by interacting with the end-user", EV_MONITOR)]
    p = [pred(i, x.task, x.evidence) for i, x in enumerate(g)]
    m = SV.score([{"posting_id": "x", "gold_status": "complete_with_tasks", "golds": g, "preds": p}])["micro"]
    assert m["strict"] == {"precision": 1.0, "recall": 1.0, "f1": 1.0}


def test_extractor_quote_containing_shorter_gold_quote_matches():
    g = [gold(0, "Monitor servers", "Monitor servers")]
    p = [pred(0, "Monitor servers", EV_MONITOR)]           # longer quote; overlap coefficient = 1.0
    assert SV.overlap(g[0].spans, p[0].spans) == 1.0
    assert SV.score_posting(g, p)["tp_strict"] == 1


def test_same_evidence_three_gold_verbs_two_extractor_verbs_two_strict():
    g = [gold(0, "Design reports", EV_REPORTS), gold(1, "Develop reports", EV_REPORTS),
         gold(2, "Test reports", EV_REPORTS)]
    p = [pred(0, "Test reports for the finance team", EV_REPORTS),
         pred(1, "Design reports for the finance team", EV_REPORTS)]
    r = SV.score_posting(g, p)
    assert r["tp_strict"] == 2
    assert sorted(r["strict_pairs"]) == [("g0", "p1"), ("g2", "p0")]


def test_same_evidence_different_verb_is_lenient_not_strict():
    r = SV.score_posting([gold(0, "Design reports", EV_REPORTS)], [pred(0, "Write reports", EV_REPORTS)])
    assert (r["tp_lenient"], r["tp_strict"]) == (1, 0)


def test_assignment_is_one_to_one():
    g = [gold(0, "Monitor servers", EV_MONITOR)]
    p = [pred(0, "Monitor servers", EV_MONITOR), pred(1, "Monitor the servers", EV_MONITOR)]
    r = SV.score_posting(g, p)
    assert r["tp_strict"] == r["tp_lenient"] == 1
    r2 = SV.score_posting(p, g)                             # and the other way round
    assert r2["tp_strict"] == 1
    pairs = r["strict_pairs"] + r["lenient_pairs"]
    for side in (0, 1):
        for kind in ("strict_pairs", "lenient_pairs"):
            ids = [x[side] for x in r[kind]]
            assert len(ids) == len(set(ids))
    assert pairs


def test_none_posting_extractor_tasks_are_false_positives():
    p = [pred(0, "Monitor servers", EV_MONITOR), pred(1, "Design reports", EV_REPORTS)]
    res = SV.score([{"posting_id": "x", "sheet": "E09", "gold_status": "NONE", "golds": [], "preds": p}])
    assert res["none_postings"] == {"n": 1, "extractor_tasks_on_them": 2, "sheets": ["E09"]}
    assert res["micro"]["n_pred"] == 2 and res["micro"]["strict"]["precision"] == 0.0


def test_unlocatable_evidence_counted_and_never_matched():
    g = [gold(0, "Monitor servers", "Monitor all the servers nightly")]      # not in TEXT
    p = [pred(0, "Monitor servers", "Monitor all the servers nightly")]
    assert g[0].spans == [] and p[0].spans == []
    r = SV.score_posting(g, p)
    assert (r["gold_unlocatable"], r["pred_unlocatable"], r["tp_lenient"]) == (1, 1, 0)


def test_extractor_locate_ignores_fuzzy_but_keeps_case_and_normalised():
    assert SV.pred_spans(TEXT, "monitor servers")[1] == "case_insensitive"
    assert SV.pred_spans(TEXT, "Monitor   servers")[1] == "normalized"
    spans, mt = SV.pred_spans(TEXT, "Monitor servers by interacting with the end user")   # near miss
    assert spans == [] and mt in ("fuzzy", "none")


def test_bootstrap_ci_identical_on_two_runs():
    rows = [{"tp_strict": i % 3, "tp_lenient": i % 4, "n_pred": 4, "n_gold": 5} for i in range(10)]
    assert SV.bootstrap(rows) == SV.bootstrap(rows)
    assert len(SV.bootstrap(rows)) == 6


# ---------------------------------------------------------------- status rules and test-set guard
def _workbook(path, sheets):
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    for name, pid, status, rows in sheets:
        ws = wb.create_sheet(name)
        ws["A1"], ws["B1"], ws["A3"], ws["B3"] = "posting_id", pid, "annotation_status", status
        for c, h in enumerate(["task_index", "task", "evidence", "section", "responsibility", "unsure", "notes"], 1):
            ws.cell(7, c, h)
        for r, row in enumerate(rows, 8):
            for c, v in enumerate(row, 1):
                ws.cell(r, c, v)
    wb.save(path)
    return path


ROWS = [(1, "Monitor servers by interacting with the end-user", EV_MONITOR, "duties", "perform", "n", None),
        (2, "Design reports for the finance team", EV_REPORTS, "duties", "perform", "y", None)]


def test_test_set_sheet_refused_without_test_run(tmp_path):
    wb = _workbook(tmp_path / "g.xlsx", [("E01", "p1", "complete_with_tasks", ROWS),
                                         ("E14", "p2", "complete_with_tasks", ROWS)])
    texts = {"p1": TEXT, "p2": TEXT}
    with pytest.raises(SystemExit, match="test-set"):
        CLI.run(wb, texts, {}, self_check=True)
    log = tmp_path / "test_log.jsonl"
    res = CLI.run(wb, texts, {}, self_check=True, test_run=True, test_log=log)
    assert res["label"] == "TEST RUN" and len(log.read_text(encoding="utf-8").splitlines()) == 1


def test_status_rules_and_tuning_label(tmp_path):
    wb = _workbook(tmp_path / "g.xlsx", [("E01", "p1", "complete_with_tasks", ROWS),
                                         ("E02", "p2", "in_progress", ROWS[:1]),
                                         ("E03", "p3", "not_started", []),
                                         ("E04", "p4", "complete_no_tasks", [(None, "NONE")])])
    texts = {k: TEXT for k in ("p1", "p2", "p3", "p4")}
    res = CLI.run(wb, texts, {}, self_check=True)
    assert [r["sheet"] for r in res["per_posting"]] == ["E01", "E04"] and res["label"] == "scored"
    tun = CLI.run(wb, texts, {}, self_check=True, include_in_progress=True)
    assert [r["sheet"] for r in tun["per_posting"]] == ["E01", "E02", "E04"]
    assert tun["label"] == SV.TUNING_LABEL and tun["micro"]["strict"]["f1"] == 1.0
    assert tun["micro"]["recall_sure_strict"] == 1.0 and tun["micro"]["n_gold_sure"] == 2
    out = CLI.write(tun, tmp_path / "out")
    assert out.name.endswith("_TUNING")
    assert set(pd.read_csv(out / "per_posting.csv").label) == {SV.TUNING_LABEL}


def test_pred_loader_scores_kept_rows_only(tmp_path):
    wb = _workbook(tmp_path / "g.xlsx", [("E01", "p1", "complete_with_tasks", ROWS)])
    ts = pd.DataFrame([{"task_statement_id": "t1", "posting_id": "p1", "task": "Monitor servers", "section": "duties",
                        "responsibility": "perform", "status": "accepted", "evidence_model": EV_MONITOR,
                        "evidence_text": EV_MONITOR},
                       {"task_statement_id": "t2", "posting_id": "p1", "task": "Monitor servers", "section": "duties",
                        "responsibility": "perform", "status": "rejected_duplicate", "evidence_model": EV_MONITOR,
                        "evidence_text": EV_MONITOR}])
    res = CLI.run(wb, {"p1": TEXT}, {}, ts=ts)
    assert res["micro"]["n_pred"] == 1 and res["micro"]["tp_strict"] == 1
    assert res["pred_info"]["not_kept"] == {"rejected_duplicate": 1}


def test_verify_fails_when_a_hash_differs(tmp_path):
    for f in CLI.FROZEN_FILES:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_bytes((ROOT / f).read_bytes())
    m = tmp_path / "manifest.json"
    CLI.freeze(m, tmp_path)
    assert CLI.verify(m, tmp_path) == []
    (tmp_path / CLI.FROZEN_FILES[2]).write_bytes(b"changed")
    assert CLI.verify(m, tmp_path) == [f"{CLI.FROZEN_FILES[2]}: sha256 differs from the manifest"]


def test_repo_manifest_matches():
    assert CLI.verify() == []


# ---------------------------------------------------------------- template extras (2026-12-03)
@pytest.mark.parametrize("idx", [[1, 2], ["1", "2"]], ids=["number", "text"])
def test_task_index_number_or_text(tmp_path, idx):
    rows = [(i,) + r[1:] for i, r in zip(idx, ROWS)]
    wb = _workbook(tmp_path / "g.xlsx", [("E01", "p1", "complete_with_tasks", rows)])
    sheets, _ = CLI.load_gold(wb, {"p1": TEXT}, False)
    assert [g.index for g in sheets[0]["golds"]] == [1, 2]
    assert CLI.run(wb, {"p1": TEXT}, {}, self_check=True)["micro"]["strict"]["f1"] == 1.0


def test_task_index_empty_or_odd_falls_back_to_row():
    assert CLI.task_index(None, 9) == 9 and CLI.task_index("x", 9) == 9 and CLI.task_index(3.0, 9) == 3


def test_columns_h_and_i_are_ignored(tmp_path):
    plain = _workbook(tmp_path / "a.xlsx", [("E01", "p1", "complete_with_tasks", ROWS)])
    extra = [r + ("R3, R16", 99) for r in ROWS]                    # H = rules applied, I = gpt_index
    withhi = _workbook(tmp_path / "b.xlsx", [("E01", "p1", "complete_with_tasks", extra)])
    a, b = (CLI.load_gold(f, {"p1": TEXT}, False)[0][0]["golds"] for f in (plain, withhi))
    assert [vars(x) for x in a] == [vars(x) for x in b]
