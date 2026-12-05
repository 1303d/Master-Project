"""eval25 gets its own run folder + ledger run id: eval commands never write the pilot / smoke outputs, collection reads
only the selected run's batches, and run cap / budget / reservations are counted per run (budget over all runs).
Everything runs in tmp_path with a fake client and a tmp ledger (fixtures from test_extract_tasks_cli)."""
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import extract_tasks as ET  # noqa: E402
import spend_tracker as S  # noqa: E402
from test_batch_runner import FakeBatches, FakeClient  # noqa: E402
from test_extract_tasks_cli import ONE, ACTUAL, P7, args, env, evalenv  # noqa: E402,F401

M = "claude-sonnet-5-5"
TASK = lambda i: {"task": f"Review item {i}", "evidence": f"review item {i}", "section": "duties",
                  "responsibility": "perform"}
SCRIPT = {f"li_{i}": ("succeeded", ("end_turn", json.dumps({"tasks": [TASK(i)]}))) for i in range(1, 8)}


class RecordingBatches(FakeBatches):
    def __init__(self, script):
        super().__init__(script)
        self.retrieved, self.read = [], []

    def retrieve(self, bid):
        self.retrieved.append(bid)
        return super().retrieve(bid)

    def results(self, bid):
        self.read.append(bid)
        return super().results(bid)


@pytest.fixture
def sep(evalenv, monkeypatch):
    fb = RecordingBatches(SCRIPT)
    client = FakeClient(fb, count_tokens=lambda **kw: NS(input_tokens=1000))
    monkeypatch.setattr(ET, "live_client", lambda: client)
    ET.freeze_eval()                                             # tmp eval set: P7 minus the 5 smoke postings
    eval_ids = list(pd.read_csv(ET.EVAL_SET).posting_id)
    smoke_ids = list(ET.select_limit(P7, ET.SMOKE_N).posting_id)
    return NS(fb=fb, eval_ids=eval_ids, smoke_ids=smoke_ids, pilot=ET.runner(M), ev=ET.runner(M, "eval25"))


def tree(d: Path) -> dict:
    return {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(d.rglob("*")) if p.is_file()} if d.exists() else {}


def smoke_done(sep):
    ET.run(args(limit=ET.SMOKE_N))                               # smoke: pilot folder, 5 postings
    sep.fb.end()
    ET.collect(args())
    ET.reassemble(NS(model=M))                                   # creates a snapshot in the pilot folder too
    return tree(sep.pilot.run_dir)


def ev(**kw):
    return args(set="eval25", **kw)


# ---------------------------------------------------------------- folders, ids, cache
def test_eval_has_its_own_folder_and_run_id_but_shares_the_cache(sep):
    assert sep.ev.run_dir != sep.pilot.run_dir
    assert sep.ev.run_dir.name == f"tasks_v2_{M}_eval25" and sep.pilot.run_dir.name == f"tasks_v2_{M}_pilot30"
    assert ET.run_id("eval25") == "task_extraction_v2_eval25" and ET.run_id() == "task_extraction_v2_pilot30"
    assert sep.ev.cache_dir == sep.pilot.cache_dir
    assert sep.ev.key("same text") == sep.pilot.key("same text")          # cache key does not depend on the run
    with pytest.raises(ValueError):
        ET.run_tag("eval")


def test_eval_commands_never_write_the_smoke_folder(sep):
    before = smoke_done(sep)
    assert before and "task_statements.csv" in before
    ET.run(ev(live=False))                                       # dry run (assembles)
    assert tree(sep.pilot.run_dir) == before
    ET.run(ev())                                                 # live submit
    ET.run(ev())                                                 # resume while in flight
    sep.fb.end()
    ET.collect(ev())
    ET.reassemble(NS(model=M, set="eval25"))
    assert tree(sep.pilot.run_dir) == before                     # byte-identical, no new files
    out = pd.read_csv(sep.ev.run_dir / "task_statements.csv")
    assert set(out.posting_id) == set(sep.eval_ids)              # only eval postings in the eval folder
    st = pd.read_csv(sep.ev.run_dir / "posting_status.csv")
    assert set(st.posting_id) == set(sep.eval_ids) and set(st.status) == {"done"}
    rj = json.loads((sep.ev.run_dir / "run.json").read_text())
    assert rj["set"] == "eval25" and rj["run_id"] == "task_extraction_v2_eval25" and "eval_manifest_sha256" in rj


def test_resume_after_crash_and_adopt_stay_in_the_eval_folder(sep):
    before = smoke_done(sep)
    sep.fb.crash = True
    with pytest.raises(KeyboardInterrupt):
        ET.run(ev())
    intent = json.loads((sep.ev.run_dir / "batches.json").read_text())[0]
    assert intent["status"] == "intent" and set(intent["posting_ids"]) == set(sep.eval_ids)
    assert tree(sep.pilot.run_dir) == before
    bid = sorted(sep.fb.status)[-1]
    ET.adopt(NS(model=M, intent_id=intent["intent_id"], batch_id=bid, force_unlock=False, set="eval25"))
    sep.fb.crash = False
    sep.fb.end()
    ET.collect(ev())
    assert tree(sep.pilot.run_dir) == before
    assert json.loads((sep.ev.run_dir / "batches.json").read_text())[0]["status"] == "collected"


# ---------------------------------------------------------------- collection
def test_collect_reads_only_the_selected_runs_batches(sep):
    ET.run(args(limit=ET.SMOKE_N))                               # smoke batch submitted, not collected
    ET.run(ev())                                                 # eval batch submitted
    smoke_bid = json.loads((sep.pilot.run_dir / "batches.json").read_text())[0]["batch_id"]
    eval_bid = json.loads((sep.ev.run_dir / "batches.json").read_text())[0]["batch_id"]
    assert smoke_bid != eval_bid
    sep.fb.end()
    sep.fb.retrieved.clear(), sep.fb.read.clear()
    ET.collect(ev())
    assert sep.fb.retrieved == [eval_bid] and sep.fb.read == [eval_bid]
    assert json.loads((sep.pilot.run_dir / "batches.json").read_text())[0]["status"] == "submitted"   # untouched
    rows = [r for r in S.rows() if r["run_id"].startswith("task_extraction")]
    assert {r["run_id"] for r in rows} == {"task_extraction_v2_eval25"}
    assert {r["posting_id"] for r in rows} == set(sep.eval_ids)
    sep.fb.retrieved.clear(), sep.fb.read.clear()
    ET.collect(args())                                           # pilot collect reads only the smoke batch
    assert sep.fb.retrieved == [smoke_bid] and sep.fb.read == [smoke_bid]


def test_cache_is_reused_across_sets(sep):
    ET.run(args(max_usd=1.0))                                    # full pilot: all 7 postings, incl. the eval ones
    sep.fb.end()
    ET.collect(args())
    n = len(sep.fb.created)
    plan = sep.ev.plan({c: t for c, t in zip(P7.posting_id, P7.description) if c in sep.eval_ids})
    assert sorted(plan["cached"]) == sorted(sep.eval_ids) and plan["todo"] == []
    ET.run(ev())                                                 # nothing to submit, nothing paid twice
    assert len(sep.fb.created) == n
    assert set(pd.read_csv(sep.ev.run_dir / "task_statements.csv").posting_id) == set(sep.eval_ids)


# ---------------------------------------------------------------- costs and reservations
def test_costs_and_reservations_are_separated_and_counted_once(sep):
    smoke_done(sep)
    ET.run(ev())                                                 # eval reserved, not collected
    e, p = ET.spend_status(sep.ev), ET.spend_status(sep.pilot)
    assert e["run_spent"] == 0 and e["run_pending"] == pytest.approx(2 * ONE)
    assert p["run_spent"] == pytest.approx(ET.SMOKE_N * ACTUAL) and p["run_pending"] == 0
    assert e["all_pending"] == p["all_pending"] == pytest.approx(2 * ONE)            # counted once overall
    assert e["all_spent"] == pytest.approx(S.cumulative())
    assert ET.pending_usd_all_runs() == pytest.approx(2 * ONE)
    sep.fb.end()
    ET.collect(ev())
    e = ET.spend_status(sep.ev)
    assert e["run_spent"] == pytest.approx(2 * ACTUAL) and e["run_pending"] == 0 and e["all_pending"] == 0
    by_run = {}
    for r in S.rows():
        by_run[r["run_id"]] = by_run.get(r["run_id"], 0) + float(r["usd"])
    assert by_run["task_extraction_v2_eval25"] == pytest.approx(2 * ACTUAL)
    assert by_run["task_extraction_v2_pilot30"] == pytest.approx(ET.SMOKE_N * ACTUAL)


def test_eval_run_cap_excludes_smoke_spend_but_budget_includes_it(sep, monkeypatch):
    smoke_done(sep)                                              # smoke spend is in the ledger
    with pytest.raises(SystemExit):
        ET.run(ev(max_usd=2 * ONE - 1e-6))                       # cap is checked against the eval run only
    ET.run(ev(max_usd=2 * ONE + 1e-9))                           # passes although smoke spend > 0
    assert len(json.loads((sep.ev.run_dir / "batches.json").read_text())) == 1


def test_budget_counts_all_runs_for_an_eval_submission(sep, monkeypatch):
    smoke_done(sep)
    monkeypatch.setattr(S, "BUDGET", S.cumulative() + 2 * ONE - 1e-6)   # just short of the eval worst case
    with pytest.raises(SystemExit):
        ET.run(ev(max_usd=10))
    assert not (sep.ev.run_dir / "batches.json").exists() or \
        json.loads((sep.ev.run_dir / "batches.json").read_text()) == []


def test_eval_collect_refuses_a_changed_frozen_config(sep, monkeypatch):
    ET.run(ev())
    monkeypatch.setattr(ET.TE, "GATE_VERSION", "gate_v9")
    with pytest.raises(SystemExit):
        ET.collect(ev())
