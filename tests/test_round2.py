"""Round 2 (2026-12-03): completeness gate + single retry, verb_not_in_evidence (gate_v3.1), prompt v3.1, round-2
runners and model rule. No API calls (fakes only)."""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT / "tests")]
import extract_tasks_v3 as V  # noqa: E402
import spend_keys as K  # noqa: E402
import task_completeness as TC  # noqa: E402
import task_extraction_v3 as TE3  # noqa: E402
import task_quarantine as Q  # noqa: E402
from test_batch_runner import FakeBatches, FakeClient  # noqa: E402

DUTIES = ("SUMMARYThe analyst supports the finance team. KEY RESPONSIBILITIESPrepares monthly reports."
          "Reconciles bank accounts.Reviews invoices for accuracy.Maintains vendor records.Processes payments weekly."
          "QUALIFICATIONSBachelor degree in accounting required.Five years of experience.")


# ---------------------------------------------------------------- duty sentences
def test_duty_sentences_from_caps_headings_and_glued_text():
    d = TC.duty_sentences(DUTIES)
    assert d["by_section"] == {"summary": 1, "duties": 5} and d["n"] == 6       # qualifications not counted


def test_accountabilities_is_duties_not_requirements():
    assert TC._section_of("KEY ACCOUNTABILITIES") == "duties"
    assert TC._section_of("Skills and Abilities") == "requirements"
    assert TC._section_of("Abilities") == "requirements"            # word boundary, not a control character


def test_colon_heading_glued_to_previous_word():
    t = "You will:Build models for marketing teams.Deploy models to production.Engage with stakeholders daily" \
        "Essential Requirements:Python experience required.Strong statistics background.Degree in a field."
    assert TC.duty_sentences(t)["n"] == 3


def test_untagged_text_counts_only_verb_sentences_and_bullets():
    t = "We are a growing company in Ohio with many offices.\n- Prepare tax returns for clients\n" \
        "- Bachelor degree in accounting\nReview client files every week."
    assert TC.duty_sentences(t)["n"] == 2


# ---------------------------------------------------------------- incomplete rule and choice
def test_incomplete_thresholds_fixed():
    assert TC.RATIO == 0.5 and TC.MIN_DUTY == 4
    assert TC.incomplete_reasons(1, 13, "end_turn", True) == ["too_few_tasks"]
    assert TC.incomplete_reasons(7, 13, "end_turn", True) == []              # 7 >= 6.5
    assert TC.incomplete_reasons(6, 13, "end_turn", True) == ["too_few_tasks"]
    assert TC.incomplete_reasons(0, 3, "end_turn", True) == []               # fewer than 4 duty sentences
    assert TC.incomplete_reasons(9, 9, "max_tokens", False) == ["stop_reason:max_tokens", "json_cut_off"]
    assert TC.incomplete_reasons(None, 9, None, False) == ["no_answer"]


def _cached(n):
    return {"output": {"no_tasks": n == 0, "tasks": [{"task": f"t{i}"} for i in range(n)]}}


def test_attempt_state_from_cache_and_failures():
    assert TC.attempt_state(_cached(5), [], "p", 8)["reasons"] == []
    cut = {"custom_id": "p", "result_type": "succeeded", "stop_reason": "max_tokens", "raw": '{"no_tasks": false, "ta'}
    s = TC.attempt_state(None, [cut], "p", 8)
    assert s["reasons"] == ["stop_reason:max_tokens", "json_cut_off", "too_few_tasks"] and s["output"] is None
    err = {"custom_id": "p", "result_type": "errored", "stop_reason": None, "raw": "boom"}
    assert TC.attempt_state(None, [err], "p", 8)["reasons"] == ["no_answer"]
    assert TC.attempt_state(None, [err], "other", 8) is None


def test_choose_keeps_retry_only_if_it_passes():
    ok, few, more = (TC.attempt_state(_cached(n), [], "p", 10) for n in (6, 1, 3))
    assert TC.choose(ok, None) == ("first", "complete")
    assert TC.choose(few, None) == ("first", "retry_pending")
    assert TC.choose(few, ok) == ("retry", "retried_ok")
    assert TC.choose(few, more) == ("retry", "needs_review")        # both incomplete: more tasks
    assert TC.choose(more, few) == ("first", "needs_review")
    assert TC.choose(None, None) == (None, "not_collected")


# ---------------------------------------------------------------- verb_not_in_evidence (gate_v3.1)
def test_verb_not_in_evidence_rule():
    assert not TE3.verb_not_in_evidence("Prepare contracts", "preparing contracts")
    assert TE3.verb_not_in_evidence("Draft contracts", "preparing contracts")
    assert not TE3.verb_not_in_evidence("Query databases using SQL", "Use SQL to query databases")
    assert not TE3.verb_not_in_evidence("Define release criteria", "Collaborate with product managers on release")


TEXT = "You will draft contracts for clients. You will collaborate with sales on pricing."


def item(task, ev, rules=()):
    return {"task": task, "evidence": ev, "section": "duties", "responsibility": "perform", "unsure": False,
            "notes": "", "rules_applied": list(rules)}


def test_gate_v31_flag_and_version_v30_unchanged():
    ans = {"no_tasks": False, "tasks": [item("Write contracts for clients", "draft contracts for clients"),
                                        item("Price deals with sales", "collaborate with sales on pricing")]}
    g31 = TE3.gate("li_1", TEXT, ans, prompt_version=TE3.PROMPT_VERSION_3_1)
    assert [("verb_not_in_evidence" in r["flags"]) for r in g31] == [True, False]
    assert {r["gate_version"] for r in g31} == {"gate_v3.1"} and g31[0]["status"] == "review"
    g30 = TE3.gate("li_1", TEXT, ans)
    assert {r["gate_version"] for r in g30} == {"gate_v3.0"}
    assert "r11_verb_not_in_evidence" in g30[0]["flags"] and "verb_not_in_evidence" not in g30[0]["flags"].replace(
        "r11_verb_not_in_evidence", "")


# ---------------------------------------------------------------- prompt v3.1
def test_prompt_v31_is_v3_plus_checklist_only():
    v3 = (ROOT / "prompts/task_extraction_v3.txt").read_text(encoding="utf-8")
    v31 = (ROOT / "prompts/task_extraction_v3_1.txt").read_text(encoding="utf-8")
    m = re.search(r"\n<output_checklist>\n.*?</output_checklist>\n", v31, re.S)
    assert m and v31.replace(m.group(0), "", 1) == v3
    assert v31.index("</codebook>") < m.start()
    assert "the task's first word is a verb from its evidence in base form; with a frame verb (R19), use the " \
           "concrete activity's verb" in m.group(0)
    rules = [l for l in (ROOT / "docs/task_codebook_R1_R20.md").read_text(encoding="utf-8").splitlines()
             if re.match(r"- R\d+ ", l)]
    assert len(rules) == 20 and all(r in v31 for r in rules)


# ---------------------------------------------------------------- round-2 runners
def r2(tmp_path, m="sonnet", rep=1, attempt=1):
    return V.runner2(m, rep, attempt, runs=tmp_path / "runs", cache=tmp_path / "cache")


def test_round2_retry_same_request_new_key_round1_keys_unchanged(tmp_path):
    a, b = r2(tmp_path), r2(tmp_path, attempt=2)
    assert a.params("x") == b.params("x") and a.key("x") != b.key("x")
    assert "attempt" not in V.settings(1) and "attempt" not in V.settings2(1) and V.settings2(1, 2)["attempt"] == 2
    assert a.run_dir.name.endswith("_rep1") and b.run_dir.name.endswith("_rep1_retry")
    h = r2(tmp_path, "haiku")
    assert h.params("x")["model"] == "claude-haiku-5-5" and "temperature" not in h.params("x")
    assert h.params("x")["system"][0]["text"].startswith(a.system[:50]) and "<output_checklist>" in h.system
    old = V.runner(1, runs=tmp_path / "runs", cache=tmp_path / "cache")
    assert "<output_checklist>" not in old.system and old.key("x") != a.key("x")
    assert V.run_id2("haiku", 2, 2) == "task_extraction_v3_1_haiku_tuning13_rep2_retry"
    assert len(set(V.ROUND2_RUN_IDS)) == 8 and not set(V.ROUND2_RUN_IDS) & set(V.RUN_IDS.values())


def _write_cache(R, text, n):
    R.cache_dir.mkdir(parents=True, exist_ok=True)
    tasks = [item(f"Prepare report {i}", "Prepares monthly reports") for i in range(n)]
    (R.cache_dir / f"{R.key(text)}.json").write_text(json.dumps(
        {"batch_id": "b", "custom_id": "c", "model": R.model, "output": {"no_tasks": False, "tasks": tasks}}))


def test_retry_sent_once_logged_on_retry_run_id(tmp_path, monkeypatch):
    monkeypatch.setitem(K.KEYS["key2"], "ledger", tmp_path / "key2.csv")
    p = pd.DataFrame({"posting_id": ["li_few", "li_ok"], "description": [DUTIES, "Prepare tax returns. " + DUTIES]})
    R1, R2 = r2(tmp_path), r2(tmp_path, attempt=2)
    _write_cache(R1, p.description[0], 1)                     # 1 task vs 6 duty sentences -> incomplete
    _write_cache(R1, p.description[1], 6)
    req = dict(zip(p.posting_id, p.description))
    assert V.retry_ids(R2, V.attempts(R1, R2, p), req) == ["li_few"]
    good = json.dumps({"no_tasks": False, "tasks": [item("Prepare report", "Prepares monthly reports")] * 4})
    fb = FakeBatches({"li_few": ("succeeded", ("end_turn", good))})
    cl = FakeClient(fb, count_tokens=lambda **kw: NS(input_tokens=5000))
    monkeypatch.setattr(V, "round2_runners", lambda: [R1, R2])
    assert V.submit2(cl, R2, req, ["li_few"]) == "msgbatch_1"
    assert V.retry_ids(R2, V.attempts(R1, R2, p), req) == []          # in flight: not re-sent
    assert V.submit2(cl, R2, req, ["li_few"]) is None
    fb.end()
    R2.lock()
    R2.collect(cl, req, lambda c, u, eid: K.record("key2", V.run_id2("sonnet", 1, 2), R2.model, c, u, eid))
    R2.unlock()
    rows = K.rows("key2")
    assert [r["run_id"] for r in rows] == ["task_extraction_v3_1_sonnet_tuning13_rep1_retry"]
    assert V.retry_ids(R2, V.attempts(R1, R2, p), req) == []          # answered: never a second retry
    monkeypatch.setattr(V, "runner2", lambda m, rep, attempt=1: R1 if attempt == 1 else R2)
    monkeypatch.setattr(Q, "seal", lambda rows, name: None)
    ts = V.assemble2("sonnet", 1, p, held=set())
    st = pd.read_csv(R1.run_dir / "posting_status.csv").set_index("posting_id")
    assert st.status["li_few"] == "retried_ok" and st.used_attempt["li_few"] == "retry"
    assert st.status["li_ok"] == "complete"
    allr = pd.read_csv(R1.run_dir / "task_statements_all.csv")
    assert set(allr[allr.posting_id == "li_few"].attempt) == {"first", "retry"}      # both outputs kept
    assert len(ts[ts.posting_id == "li_few"]) == 4


def test_failed_first_attempt_is_not_resent_as_first(tmp_path, monkeypatch):
    monkeypatch.setitem(K.KEYS["key2"], "ledger", tmp_path / "key2.csv")
    R1 = r2(tmp_path)
    fb = FakeBatches({"li_a": ("succeeded", ("max_tokens", '{"no_tasks": false, "tas'))})
    cl = FakeClient(fb, count_tokens=lambda **kw: NS(input_tokens=5000))
    monkeypatch.setattr(V, "round2_runners", lambda: [R1])
    V.submit2(cl, R1, {"li_a": DUTIES}, ["li_a"])
    fb.end()
    R1.lock()
    R1.collect(cl, {"li_a": DUTIES})
    R1.unlock()
    assert V.submit2(cl, R1, {"li_a": DUTIES}, ["li_a"]) is None and len(fb.created) == 1
    s = TC.attempt_state(None, R1.failures(), "li_a", 6)
    assert "stop_reason:max_tokens" in s["reasons"] and "json_cut_off" in s["reasons"]


def test_round2_cap_counts_retries(tmp_path, monkeypatch):
    monkeypatch.setitem(K.KEYS["key2"], "ledger", tmp_path / "key2.csv")
    use = {"input_tokens": 1000, "output_tokens": 1000, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
    for i in range(150):                                             # 150 x $0.006 = $0.90 on retry run ids
        K.record("key2", V.run_id2("haiku", 1, 2), "claude-sonnet-5-5", f"li_{i}", use, f"b/{i}")
    with K.lock("key2"):
        with pytest.raises(SystemExit):
            V.caps(0.20, [], V.ROUND2_RUN_IDS, files=[])
        V.caps(0.05, [], V.ROUND2_RUN_IDS, files=[])


# ---------------------------------------------------------------- model rule
def test_model_rule_fixed_thresholds():
    s = {"f1": 0.85, "agree": 0.95}
    assert V.model_rule(s, {"f1": 0.82, "agree": 0.93})["choice"] == "claude-haiku-5-5"
    assert V.model_rule(s, {"f1": 0.8199, "agree": 0.99})["choice"] == "claude-sonnet-5-5"
    assert V.model_rule(s, {"f1": 0.90, "agree": 0.9299})["choice"] == "claude-sonnet-5-5"
