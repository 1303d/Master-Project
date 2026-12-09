"""Offline tests for src/batch_runner.py with a fake Anthropic client (no network, no spend ledger)."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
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


class FakeClient:
    """messages.batches + with_options(); records the options so tests can check max_retries=0 on create."""

    def __init__(self, batches, count_tokens=None):
        self.options, self.messages = [], NS(batches=batches, count_tokens=count_tokens)

    def with_options(self, **kw):
        self.options.append(kw)
        return self


def client(script, crash=False):
    return FakeClient(FakeBatches(script, crash))


GOOD = json.dumps({"tasks": [{"task": "Draft memos", "evidence": "draft memos", "section": "duties",
                              "responsibility": "perform"}]})
REQ = {"p1": "You will draft memos.", "p2": "Reset passwords for users.", "p3": "Review contracts.",
       "p4": "Maintain case files."}


SETTINGS = {"effort": "medium", "max_tokens": 16000, "schema_sha256": BR.schema_sha256(TE.SCHEMA)}


@pytest.fixture
def R(tmp_path):
    return BR.BatchRunner(tmp_path / "run", tmp_path / "cache", "claude-sonnet-5-5", "SYSTEM", TE.SCHEMA,
                          SETTINGS, check=lambda a, c: TE.schema_problem(a))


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
    counts = R.collect(c, REQ, lambda cid, u, eid: usage.append(cid))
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


# ---------------------------------------------------------------- v2 fixes
def test_create_is_called_with_sdk_retries_off(R):
    c = client({})
    R.submit(c, REQ, ["p1"], 0.01)
    assert c.options == [{"max_retries": 0}]


def test_settings_must_cover_schema_max_tokens_effort(tmp_path):
    for bad in ({"effort": "medium"}, {**SETTINGS, "max_tokens": 8000}, {**SETTINGS, "schema_sha256": "x"}):
        with pytest.raises(ValueError):
            BR.BatchRunner(tmp_path, tmp_path, "m", "S", TE.SCHEMA, bad)


def test_identical_requests_sent_once_and_in_flight_together(R):
    req = {"a": "Same text.", "b": "Same text.", "c": "Other text."}
    plan = R.plan(req)
    assert plan["todo"] == ["a", "c"] and plan["same_request"] == ["b"]
    c = client({})
    R.submit(c, req, plan["todo"], 0.01)
    assert c.messages.batches.created == [["a", "c"]]
    assert sorted(R.plan(req)["in_flight"]) == ["a", "b", "c"]        # b rides on a's request


def test_different_settings_or_prompt_are_not_deduplicated(tmp_path):
    R1 = BR.BatchRunner(tmp_path / "r1", tmp_path / "c", "claude-sonnet-5-5", "SYSTEM", TE.SCHEMA, SETTINGS)
    R2 = BR.BatchRunner(tmp_path / "r2", tmp_path / "c", "claude-sonnet-5-5", "SYSTEM v2", TE.SCHEMA, SETTINGS)
    R3 = BR.BatchRunner(tmp_path / "r3", tmp_path / "c", "claude-sonnet-5-5", "SYSTEM", TE.SCHEMA_V1,
                        {**SETTINGS, "schema_sha256": BR.schema_sha256(TE.SCHEMA_V1)})
    assert len({R.key("t") for R in (R1, R2, R3)}) == 3
    assert len({R.request_sha("t") for R in (R1, R2, R3)}) == 3


def test_adopt_batch_after_crash_then_collect(R):
    c = client({"p1": ("succeeded", ("end_turn", GOOD))}, crash=True)
    with pytest.raises(KeyboardInterrupt):
        R.submit(c, REQ, ["p1"], 0.01)
    intent = R.state()[0]["intent_id"]
    with pytest.raises(ValueError):
        R.adopt_batch("nope", "msgbatch_1")
    with pytest.raises(ValueError):
        R.adopt_batch(intent, "not_a_batch_id")
    R.adopt_batch(intent, "msgbatch_1")                     # id read from the Console
    assert R.state()[0]["status"] == "submitted" and R.state()[0]["adopted"] is True
    with pytest.raises(ValueError):
        R.adopt_batch(intent, "msgbatch_1")                  # cannot adopt twice
    c.messages.batches.end()
    assert R.collect(c, REQ)["cached"] == 1
    assert len(c.messages.batches.created) == 1


def test_wrongly_adopted_batch_is_refused_before_any_write(R):
    c = client({"p1": ("succeeded", ("end_turn", GOOD)), "p2": ("succeeded", ("end_turn", GOOD))})
    R.submit(c, REQ, ["p2"], 0.01)                           # creates msgbatch_1 for p2
    c2 = client({}, crash=True)
    with pytest.raises(KeyboardInterrupt):
        R.submit(c2, REQ, ["p1"], 0.01)
    st = R.state()
    st[0].update(status="abandoned", batch_id=None)          # pretend msgbatch_1 is not recorded here
    R._save(st)
    R.adopt_batch(st[1]["intent_id"], "msgbatch_1")          # wrong id: that batch holds p2, intent holds p1
    c.messages.batches.end()
    usage = []
    with pytest.raises(BR.BatchMismatch):
        R.collect(c, REQ, lambda cid, u, eid: usage.append(eid))
    assert usage == [] and R.failures() == [] and R.cached(REQ["p2"]) is None


class Crash(Exception):
    pass


def test_recollect_after_crash_is_idempotent_with_real_ledger(R, tmp_path, monkeypatch):
    """Crash AFTER the usage row is written but BEFORE the failure / cache write; then crash again after the
    failure write. Re-collection must leave exactly one ledger row and one failure per billed response."""
    import spend_tracker as S
    monkeypatch.setattr(S, "LEDGER", tmp_path / "ledger.csv")
    script = {"p1": ("succeeded", ("end_turn", GOOD)), "p3": ("succeeded", ("end_turn", "not json")),
              "p2": ("errored", None)}
    c = client(script)
    R.submit(c, REQ, ["p1", "p3", "p2"], 0.01)
    c.messages.batches.end()
    rec = lambda cid, u, eid: S.record("t_run", "claude-sonnet-5-5", cid, u, event_id=eid)

    orig_write, orig_fail = BR._write_json, R._fail
    def crash_on_cache(path, obj):                           # 1st crash: usage of p1 recorded, cache not written
        if "output" in obj:
            raise Crash()
        return orig_write(path, obj)
    monkeypatch.setattr(BR, "_write_json", crash_on_cache)
    with pytest.raises(Crash):
        R.collect(c, REQ, rec)
    monkeypatch.setattr(BR, "_write_json", orig_write)
    calls = []
    def crash_after_first_fail(*a, **k):                     # 2nd crash: p3 failure written, then die
        orig_fail(*a, **k)
        calls.append(1)
        raise Crash()
    monkeypatch.setattr(R, "_fail", crash_after_first_fail)
    with pytest.raises(Crash):
        R.collect(c, REQ, rec)
    monkeypatch.setattr(R, "_fail", orig_fail)
    R.collect(c, REQ, rec)                                   # 3rd: completes
    R.collect(c, REQ, rec)                                   # 4th: nothing left to do
    ledger = S.rows()
    assert sorted(r["posting_id"] for r in ledger) == ["p1", "p3"]          # errored p2 is not billed
    assert len({r["event_id"] for r in ledger}) == 2
    fails = R.failures()
    assert sorted(f["custom_id"] for f in fails) == ["p2", "p3"] and len({f["event_id"] for f in fails}) == 2
    assert R.cached(REQ["p1"]) is not None and R.state()[0]["status"] == "collected"


def test_truncated_failures_file_stops(R):
    R.run_dir.mkdir(parents=True)
    R.fail_f.write_text('{"custom_id": "p1", "kind": "invalid_ans')
    with pytest.raises(RuntimeError):
        R.failures()


# ---------------------------------------------------------------- reservations
def test_pending_usd_transitions():
    st = [{"status": "intent", "batch_id": None, "reserved_usd": {"a": 0.1, "b": 0.2}, "projected_usd": 0.3},
          {"status": "submitted", "batch_id": "msgbatch_9", "reserved_usd": {"c": 0.4, "d": 0.5}},
          {"status": "collected", "batch_id": "msgbatch_8", "reserved_usd": {"e": 9.0}},
          {"status": "abandoned", "batch_id": None, "reserved_usd": {"f": 9.0}},
          {"status": "submitted", "batch_id": "msgbatch_7", "projected_usd": 0.7}]      # older entry: no per-request
    assert BR.pending_usd(st, set()) == pytest.approx(0.3 + 0.9 + 0.7)
    assert BR.pending_usd(st, {"msgbatch_9/c"}) == pytest.approx(0.3 + 0.5 + 0.7)     # c recorded: released
    assert BR.pending_usd(st, {"msgbatch_9/c", "msgbatch_9/d", "msgbatch_7/x"}) == pytest.approx(0.3 + 0.7)
    assert BR.batch_of_event("msgbatch_9/li_1") == "msgbatch_9"


def test_send_error_keeps_intent_and_reservation(R):
    c = client({})

    def boom(requests):
        raise ConnectionError("reset")
    c.messages.batches.create = boom
    intent = R.reserve(REQ, ["p1", "p2"], {"p1": 0.1, "p2": 0.2})
    with pytest.raises(ConnectionError):
        R.send(c, intent, REQ)
    b = R.state()[0]
    assert b["status"] == "intent" and b["batch_id"] is None and "ConnectionError" in b["create_error"]
    assert BR.pending_usd(R.state(), set()) == pytest.approx(0.3)
    assert R.plan(REQ)["blocked_intent"] == ["p1", "p2"]
