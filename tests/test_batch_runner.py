"""Offline tests for src/batch_runner.py with a fake Anthropic client (no network, no spend ledger)."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import batch_runner as BR  # noqa: E402
import task_extraction as TE  # noqa: E402


class FakeBatches:
    """Records create() calls; results are scripted per custom_id."""

    def __init__(self, script, crash_on_create=False):
        self.script, self.crash, self.created, self.status = script, crash_on_create, [], {}

    def create(self, requests):
        ids = [r["custom_id"] for r in requests]
        self.created.append(ids)
        bid = f"msgbatch_{len(self.created)}"
        self.status[bid] = ("in_progress", ids)
        if self.crash:
            raise KeyboardInterrupt("simulated crash after the API accepted the batch")
        return NS(id=bid)

    def retrieve(self, bid):
        return NS(processing_status=self.status[bid][0])

    def results(self, bid):
        for c in self.status[bid][1]:
            kind, payload = self.script[c]
            if kind != "succeeded":
                yield NS(custom_id=c, result=NS(type=kind, error="boom"))
                continue
            stop, text = payload
            msg = NS(stop_reason=stop, content=[NS(type="text", text=text)],
                     usage={"input_tokens": 100, "output_tokens": 50})
            yield NS(custom_id=c, result=NS(type="succeeded", message=msg))

    def end(self):
        for b, (_, ids) in self.status.items():
            self.status[b] = ("ended", ids)


def client(script, crash=False):
    return NS(messages=NS(batches=FakeBatches(script, crash)))


GOOD = json.dumps({"tasks": [{"task": "Draft memos", "evidence": "draft memos", "section": "duties"}]})
REQ = {"p1": "You will draft memos.", "p2": "Reset passwords for users.", "p3": "Review contracts.",
       "p4": "Maintain case files."}


@pytest.fixture
def R(tmp_path):
    return BR.BatchRunner(tmp_path / "run", tmp_path / "cache", "claude-sonnet-5-5", "SYSTEM", TE.SCHEMA,
                          {"effort": "medium"}, check=lambda a, c: TE.schema_problem(a))


def test_intent_written_before_create_and_id_after(R):
    c = client({})
    seen = {}
    orig = c.messages.batches.create

    def spy(requests):
        seen["state_at_create"] = R.state()           # what is on disk when the API is called
        return orig(requests)
    c.messages.batches.create = spy
    bid = R.submit(c, REQ, ["p1", "p2"], 0.01)
    assert seen["state_at_create"][0]["status"] == "intent" and seen["state_at_create"][0]["batch_id"] is None
    st = R.state()
    assert st[0]["batch_id"] == bid and st[0]["status"] == "submitted"
    assert {"batch_id", "posting_ids", "status", "projected_usd"} <= set(st[0])   # claude_batch_eval-compatible


def test_no_duplicate_submission_while_in_flight(R):
    c = client({})
    R.submit(c, REQ, R.plan(REQ)["todo"], 0.01)
    plan = R.plan(REQ)
    assert plan["todo"] == [] and sorted(plan["in_flight"]) == sorted(REQ)
    assert R.collect(c, REQ)["still_running"] == 1                  # not ended: stays in flight
    assert R.plan(REQ)["todo"] == []


def test_crash_between_create_and_id_blocks_resubmission(R):
    c = client({}, crash=True)
    with pytest.raises(KeyboardInterrupt):
        R.submit(c, REQ, ["p1"], 0.01)
    plan = R.plan(REQ)
    assert plan["blocked_intent"] == ["p1"] and "p1" not in plan["todo"]
    with pytest.raises(BR.OpenIntent):
        R.resolve_intents(None)
    R.resolve_intents("abandon")                                  # only after a human checked the Console
    assert "p1" in R.plan(REQ)["todo"]


def test_collect_caches_good_and_records_failures(R):
    script = {"p1": ("succeeded", ("end_turn", GOOD)), "p2": ("errored", None),
              "p3": ("succeeded", ("end_turn", "not json")), "p4": ("succeeded", ("max_tokens", GOOD))}
    c = client(script)
    R.submit(c, REQ, list(REQ), 0.02)
    c.messages.batches.end()
    usage = []
    counts = R.collect(c, REQ, lambda cid, u: usage.append(cid))
    assert counts == {"collected_batches": 1, "cached": 1, "failed": 1, "invalid": 2, "still_running": 0}
    assert sorted(usage) == ["p1", "p3", "p4"]                     # succeeded responses are billed, errored not
    assert R.cached(REQ["p1"])["output"]["tasks"][0]["task"] == "Draft memos"
    fails = {f["custom_id"]: f for f in R.failures()}
    assert fails["p2"]["kind"] == "not_succeeded" and fails["p3"]["kind"] == "invalid_answer"
    assert fails["p3"]["raw"] == "not json" and fails["p4"]["reason"] == "stop_reason=max_tokens"
    plan = R.plan(REQ)
    assert plan["cached"] == ["p1"] and plan["todo"] == ["p2"]       # errored may be retried
    assert sorted(plan["held_invalid"]) == ["p3", "p4"]            # paid-for invalid answers held by default
    assert sorted(R.plan(REQ, retry_invalid=True)["todo"]) == ["p2", "p3", "p4"]
    assert R.state()[0]["status"] == "collected" and sorted(R.state()[0]["failed"]) == ["p2", "p3", "p4"]


def test_schema_check_and_changed_input_are_not_cached(R):
    bad_schema = json.dumps({"items": []})
    c = client({"p1": ("succeeded", ("end_turn", bad_schema)), "p2": ("succeeded", ("end_turn", GOOD))})
    R.submit(c, REQ, ["p1", "p2"], 0.01)
    c.messages.batches.end()
    changed = {**REQ, "p2": "Different text now."}
    R.collect(c, changed)
    reasons = {f["custom_id"]: f["reason"] for f in R.failures()}
    assert "tasks" in reasons["p1"] and reasons["p2"] == "input text changed since submission"
    assert R.cached(REQ["p2"]) is None and R.cached(changed["p2"]) is None


def test_lock_blocks_second_process(R):
    R.lock()
    with pytest.raises(BR.RunLocked):
        R.lock()
    R.unlock()
    R.lock()
    R.unlock()


def test_cache_key_changes_with_model_prompt_settings_text():
    k = BR.cache_key("m", "p", {"a": 1}, "t")
    assert len({k, BR.cache_key("m2", "p", {"a": 1}, "t"), BR.cache_key("m", "p2", {"a": 1}, "t"),
                BR.cache_key("m", "p", {"a": 2}, "t"), BR.cache_key("m", "p", {"a": 1}, "t2")}) == 5


def test_resume_end_to_end_then_gate(R):
    """Interrupted run -> rerun collects instead of resubmitting -> cached answer passes the gate."""
    script = {c: ("succeeded", ("end_turn", GOOD)) for c in REQ}
    c = client(script)
    R.submit(c, REQ, list(REQ), 0.02)
    # "process restarts": a new runner object on the same folders
    R2 = BR.BatchRunner(R.run_dir, R.cache_dir, R.model, R.system, R.schema, R.settings, check=R.check)
    assert R2.plan(REQ)["todo"] == []
    c.messages.batches.end()
    R2.collect(c, REQ)
    assert len(c.messages.batches.created) == 1                    # submitted exactly once
    rows = TE.gate("p1", REQ["p1"], R2.cached(REQ["p1"])["output"])
    assert rows[0]["status"] == "accepted" and rows[0]["evidence_match_type"] == "exact"
