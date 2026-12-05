"""Full run v3.1: freeze / verify, stability sample, job cap with chunking, credit-error stop, quarantine routing.
No API calls (fakes only)."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT / "tests")]
import extract_full_v3_1 as F  # noqa: E402
import spend_keys as K  # noqa: E402
import task_quarantine as Q  # noqa: E402
from test_batch_runner import FakeBatches, FakeClient  # noqa: E402


def test_freeze_once_and_verify_detects_changes(tmp_path):
    for f in F.FROZEN_FILES:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_bytes((ROOT / f).read_bytes())
    m = tmp_path / "manifest.json"
    out = F.freeze(m, tmp_path)
    assert out["note"] == F.FROZEN_NOTE and out["model"] == "claude-sonnet-5-5" and out["max_tokens"] == 8000
    assert out["completeness"]["ratio"] == 0.5 and out["completeness"]["min_duty_sentences"] == 4
    assert F.verify(m, tmp_path) == []
    with pytest.raises(SystemExit):
        F.freeze(m, tmp_path)
    (tmp_path / "src/task_completeness.py").write_text("changed", encoding="utf-8")
    assert F.verify(m, tmp_path) == ["src/task_completeness.py: sha256 differs from the manifest"]
    j = json.loads(m.read_text())
    j["max_tokens"] = 9000
    m.write_text(json.dumps(j))
    assert any("max_tokens" in b for b in F.verify(m, tmp_path))


def test_stability_ids_seeded_and_exclude_eval25():
    p = pd.DataFrame({"posting_id": [f"li_{i}" for i in range(500)] + F.eval_ids()})
    a, b = F.stability_ids(p), F.stability_ids(p)
    assert a == b and len(a) == 100 and not set(a) & set(F.eval_ids())


@pytest.fixture
def fr(tmp_path, monkeypatch):
    monkeypatch.setitem(K.KEYS["key2"], "ledger", tmp_path / "key2.csv")
    monkeypatch.setattr(Q, "QUARANTINE_ROOT", tmp_path / "q")
    orig = F.runner

    def mk(rep, attempt=1, quarantine=False):
        if quarantine:
            return orig(rep, attempt, True)
        return orig(rep, attempt, False, runs=tmp_path / "runs", cache=tmp_path / "cache")
    monkeypatch.setattr(F, "runner", mk)
    return mk


TEXT = "Prepare monthly reports. Reconcile bank accounts. " * 20


def test_submit_takes_only_what_fits_under_job_cap(fr, monkeypatch):
    R = fr(1)
    w = F.worst_usd(R, TEXT)
    monkeypatch.setattr(F, "JOB_CAP", 2.5 * w)
    req = {f"li_{i}": TEXT + str(i) for i in range(5)}
    cl = FakeClient(FakeBatches({}))
    assert F.submit(cl, R, req, list(req)) == "msgbatch_1"
    assert cl.messages.batches.created == [["li_0", "li_1"]]
    assert F.submit(cl, R, req, list(req)) is None                     # reservations still open: nothing fits


def test_chunk_limit(fr):
    R = fr(1)
    req = {f"li_{i}": TEXT + str(i) for i in range(5)}
    cl = FakeClient(FakeBatches({}))
    F.submit(cl, R, req, list(req), limit=3)
    assert cl.messages.batches.created == [["li_0", "li_1", "li_2"]]


class CreditError(Exception):
    status_code = 400


class NoCredit(FakeBatches):
    def create(self, requests):
        raise CreditError("Your credit balance is too low to access the Anthropic API.")


def test_credit_error_stops_cleanly_and_releases_reservation(fr, capsys):
    R = fr(1)
    cl = FakeClient(NoCredit({}))
    with pytest.raises(SystemExit) as e:
        F.submit(cl, R, {"li_1": TEXT}, ["li_1"])
    assert e.value.code == 3 and F.CREDIT_MSG in capsys.readouterr().out
    assert [b["status"] for b in R.state()] == ["abandoned"]
    assert not R.lock_f.exists()


def test_other_create_errors_keep_the_intent(fr):
    R = fr(1)

    class Boom(FakeBatches):
        def create(self, requests):
            raise RuntimeError("connection reset")
    with pytest.raises(RuntimeError):
        F.submit(FakeClient(Boom({})), R, {"li_1": TEXT}, ["li_1"])
    assert [b["status"] for b in R.state()] == ["intent"]


def test_errored_results_with_billing_error_stop(fr, capsys):
    R = fr(1)
    fb = FakeBatches({"li_1": ("errored", None)})
    cl = FakeClient(fb)
    F.submit(cl, R, {"li_1": TEXT}, ["li_1"])
    fb.end()
    fb.results_error = "billing_error: credit balance too low"
    orig = fb.results

    def res(bid):
        from types import SimpleNamespace as NS
        for r in orig(bid):
            yield NS(custom_id=r.custom_id, result=NS(type="errored", error=fb.results_error))
    fb.results = res
    with pytest.raises(SystemExit) as e:
        F.collect(cl, R, {"li_1": TEXT}, 1, 1)
    assert e.value.code == 3 and F.CREDIT_MSG in capsys.readouterr().out


def test_held_out_go_to_quarantine_runner_and_are_sealed(fr, monkeypatch, tmp_path):
    monkeypatch.setattr(F, "held_ids", lambda: {"li_held"})
    p = pd.DataFrame({"posting_id": ["li_open", "li_held"], "sector": ["IT", "Legal"],
                      "description": ["A " + TEXT, "B " + TEXT]})
    ans = json.dumps({"no_tasks": False, "tasks": [{"task": "Prepare monthly reports", "evidence":
                      "Prepare monthly reports", "section": "duties", "responsibility": "perform", "unsure": False,
                      "notes": "", "rules_applied": []}] * 30})
    fb = FakeBatches({"li_open": ("succeeded", ("end_turn", ans)), "li_held": ("succeeded", ("end_turn", ans))})
    cl = FakeClient(fb)
    F.step(cl, 1, list(p.posting_id), p, live=True)
    assert sorted(map(tuple, fb.created)) == [("li_held",), ("li_open",)]
    assert Q.is_quarantine_path(fr(1, 1, True).run_dir, tmp_path / "q")
    fb.end()
    F.step(cl, 1, list(p.posting_id), p, live=True)
    ts, sd = F.assemble(1, list(p.posting_id), p)
    assert set(ts.posting_id) == {"li_open"} and set(sd.posting_id) == {"li_open"}
    assert (tmp_path / "q" / fr(1).run_dir.name / Q.SEALED_NAME).exists()
    rows = K.rows("key2")
    assert {r["run_id"] for r in rows} == {F.run_id(1)} and len(rows) == 2


def test_key2_has_no_team_cap_job_cap_stands():
    assert K.KEYS["key2"]["budget_usd"] == float("inf") and not K.KEYS["key2"]["provisional"]
    assert F.JOB_CAP == 30.0


def test_v3_1_1_manifest_retry_off_and_v3_1_values_unchanged(tmp_path):
    for f in F.FROZEN_FILES:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_bytes((ROOT / f).read_bytes())
    m = F.freeze(tmp_path / "m311.json", tmp_path, "v3.1.1")
    assert m["config_version"] == "v3.1.1" and m["retry_enabled"] is False and F.verify(tmp_path / "m311.json",
                                                                                        tmp_path, "v3.1.1") == []
    assert "retry_enabled" not in F.frozen_values("v3.1") and F.ACTIVE == "v3.1.1"
    assert F.verify(F.MANIFEST, ROOT, "v3.1") == [] and F.verify(F.MANIFEST_3_1_1, ROOT, "v3.1.1") == []


def test_active_v3_1_1_sends_no_retry(fr, monkeypatch):
    monkeypatch.setattr(F, "held_ids", lambda: set())
    p = pd.DataFrame({"posting_id": ["li_few"], "sector": ["IT"], "description": [
        "KEY RESPONSIBILITIESPrepares monthly reports.Reconciles bank accounts.Reviews invoices for accuracy."
        "Maintains vendor records.Processes payments weekly."]})
    one = json.dumps({"no_tasks": False, "tasks": [{"task": "Prepare monthly reports", "evidence": "Prepares monthly "
                      "reports", "section": "duties", "responsibility": "perform", "unsure": False, "notes": "",
                      "rules_applied": []}]})
    fb = FakeBatches({"li_few": ("succeeded", ("end_turn", one))})
    cl = FakeClient(fb)
    F.step(cl, 1, ["li_few"], p, live=True)
    fb.end()
    F.step(cl, 1, ["li_few"], p, live=True)
    assert fb.created == [["li_few"]]                       # first answer only; the incomplete one is not re-sent
    _, sd = F.assemble(1, ["li_few"], p)
    assert sd.status.tolist() == ["retry_pending"] or sd.status.tolist() == ["needs_review"]
