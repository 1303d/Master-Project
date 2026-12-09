"""scripts/extract_tasks.py live path end to end with a fake client and a REAL spend ledger in tmp_path: projection,
run cap, budget, durable reservations, submit, resume, retries, collect, assemble, ledger migration and locking.
Paths and the client are patched; nothing outside tmp_path is written (the real ledger is never touched)."""
import io
import json
import multiprocessing as mp
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import batch_runner as BR  # noqa: E402
import extract_tasks as ET  # noqa: E402
import spend_tracker as S  # noqa: E402
import _spend_workers as W  # noqa: E402
from test_batch_runner import FakeBatches, FakeClient  # noqa: E402

POSTS = pd.DataFrame({"posting_id": ["li_1", "li_2"], "n": [1, 2], "sector": ["Legal", "IT"],
                      "role_group": ["contracts", "security"], "title": ["t1", "t2"], "company_name": ["", ""],
                      "description": ["You will draft memos and review contracts.", "Requirements: Python."]})
T = lambda task, ev: {"task": task, "evidence": ev, "section": "duties", "responsibility": "perform"}
ANS = {"li_1": json.dumps({"tasks": [T("Draft memos", "draft memos"), T("Review contracts", "review contracts")]}),
       "li_2": json.dumps({"tasks": []})}
RUN = "tasks_v2_claude-sonnet-5-5_pilot30"
LEGACY = ("recorded_at,run_id,model,posting_id,batch,input_tokens,cache_write_5m,cache_write_1h,cache_read,"
          "output_tokens,usd\n2026-11-16T01:16:54+00:00,api_check,claude-haiku-5-5,-,False,18,0,0,0,4,0.000004\n")
ONE = (1000 * 2.50 + ET.MAX_TOKENS * 10.0) / 1e6 * 0.5       # worst case of one request (count_tokens = 1000)
ACTUAL = (100 * 2.0 + 50 * 10.0) / 1e6 * 0.5                  # what a fake response actually costs


@pytest.fixture
def env(tmp_path, monkeypatch):
    fb = FakeBatches({c: ("succeeded", ("end_turn", t)) for c, t in ANS.items()})
    client = FakeClient(fb, count_tokens=lambda **kw: NS(input_tokens=1000))
    led = tmp_path / "eval" / "spend_ledger.csv"
    led.parent.mkdir()
    led.write_text(LEGACY)
    monkeypatch.setattr(S, "LEDGER", led)
    S.migrate_add_event_column(led)                               # tmp copy only
    monkeypatch.setattr(S, "write_md", lambda: None)
    monkeypatch.setattr(ET, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(ET, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(ET, "batch_files", lambda: list((tmp_path / "runs").glob("*/batches.json")))
    monkeypatch.setattr(ET, "pilot_postings", lambda: POSTS.copy())
    monkeypatch.setattr(ET, "live_client", lambda: client)
    monkeypatch.setattr(ET, "PILOT_MANIFEST", tmp_path / "manifest.json")
    (tmp_path / "manifest.json").write_text("{}")
    return NS(fb=fb, run=tmp_path / "runs" / RUN, client=client, tmp=tmp_path, ledger=led)


def args(**kw):
    d = dict(model="claude-sonnet-5-5", live=True, limit=None, max_usd=0.5, retry_invalid=False,
             abandon_intent=False, force_unlock=False)
    return NS(**{**d, **kw})


def task_rows():
    return [r for r in S.rows() if r["run_id"].startswith("task_extraction")]


def state(env):
    return json.loads((env.run / "batches.json").read_text())


def run_status(env):
    return ET.spend_status(ET.runner("claude-sonnet-5-5"))


# ---------------------------------------------------------------- basic flow
def test_cap_stops_before_any_submission(env):
    with pytest.raises(SystemExit):
        ET.run(args(max_usd=0.000001))
    assert env.fb.created == [] and not (env.run / "batches.json").exists()


def test_live_submit_resume_collect_assemble(env):
    ET.run(args())                                     # submit
    assert len(env.fb.created) == 1
    ET.run(args())                                     # rerun while in flight: no second batch
    assert len(env.fb.created) == 1
    env.fb.end()
    ET.collect(args())
    assert sorted(r["posting_id"] for r in task_rows()) == ["li_1", "li_2"]           # real ledger rows
    assert {r["event_id"] for r in task_rows()} == {"msgbatch_1/li_1", "msgbatch_1/li_2"}
    st = pd.read_csv(env.run / "posting_status.csv").set_index("posting_id").status.to_dict()
    assert st == {"li_1": "done", "li_2": "no_tasks"}
    rows = pd.read_csv(env.run / "task_statements.csv")
    assert list(rows.task_statement_id) == ["li_1:task:1", "li_1:task:2"] and set(rows.status) == {"accepted"}
    assert json.loads((env.run / "run.json").read_text())["prompt_version"] == "task_extraction_v2"
    assert set(rows.responsibility) == {"perform"} and set(rows.prompt_version) == {"task_extraction_v2"}
    ET.run(args())                                     # everything cached: nothing submitted
    ET.collect(args())                                 # re-collect: no new ledger rows
    assert len(env.fb.created) == 1 and len(task_rows()) == 2


def test_projection_is_worst_case_and_reserved_per_request(env):
    assert ET.worst_case_usd("claude-sonnet-5-5", 1000) == pytest.approx(ONE)
    with pytest.raises(SystemExit):
        ET.run(args(max_usd=2 * ONE - 1e-6))
    assert env.fb.created == []
    ET.run(args(max_usd=2 * ONE + 1e-6))
    b = state(env)[0]
    assert env.fb.created == [["li_1", "li_2"]] and b["status"] == "submitted"
    assert b["reserved_usd"] == {"li_1": pytest.approx(ONE), "li_2": pytest.approx(ONE)}
    assert env.client.options == [{"max_retries": 0}]                     # SDK retries off for create
    assert ET.pending_usd_all_runs() == pytest.approx(2 * ONE)


def test_identical_text_sent_once_and_fanned_out_with_own_ids(env, monkeypatch):
    posts = pd.concat([POSTS, POSTS.iloc[[0]].assign(posting_id="li_3", n=3)], ignore_index=True)
    monkeypatch.setattr(ET, "pilot_postings", lambda: posts.copy())
    ET.run(args())
    assert env.fb.created == [["li_1", "li_2"]]                          # li_3 = same request as li_1
    assert state(env)[0]["projected_usd"] == pytest.approx(2 * ONE)     # reserved once, not three times
    st = pd.read_csv(env.run / "posting_status.csv").set_index("posting_id").status.to_dict()
    assert st["li_3"] == "in_flight"
    env.fb.end()
    ET.collect(args())
    rows = pd.read_csv(env.run / "task_statements.csv")
    r3 = rows[rows.posting_id == "li_3"]
    assert list(r3.task_statement_id) == ["li_3:task:1", "li_3:task:2"]
    assert set(r3.request_custom_id) == {"li_1"} and set(r3.status) == {"accepted"}
    txt = posts.set_index("posting_id").description["li_3"]
    assert all(txt[int(a):int(b)] == e for a, b, e in zip(r3.evidence_start, r3.evidence_end, r3.evidence_text))
    assert sorted(r["posting_id"] for r in task_rows()) == ["li_1", "li_2"]   # billed once


def test_smoke_limit_covers_all_three_sectors():
    rows = [{"posting_id": f"{s}{k}", "sector": s} for s in ("AI/Data", "IT", "Legal") for k in range(10)]
    p = pd.DataFrame(rows)
    got = ET.select_limit(p, 5)
    assert got.sector.value_counts().to_dict() == {"AI/Data": 2, "IT": 2, "Legal": 1}
    assert list(got.posting_id) == ["AI/Data0", "IT0", "Legal0", "AI/Data1", "IT1"]   # frozen order kept
    assert ET.select_limit(p, None) is p and len(ET.select_limit(p, 30)) == 30


def test_frozen_pilot_smoke_selection():
    f = pd.read_csv(ET.PILOT, dtype=str)
    assert ET.select_limit(f, 5).sector.value_counts().to_dict() == {"AI/Data": 2, "IT": 2, "Legal": 1}


# ---------------------------------------------------------------- run-wide cap, retries, transitions
def test_repeated_submissions_cannot_pass_the_run_cap(env):
    cap = 1.5 * ONE
    ET.run(args(limit=1, max_usd=cap))                                    # li_2 (IT sorts first): 1 x ONE
    assert env.fb.created == [["li_2"]]
    with pytest.raises(SystemExit):
        ET.run(args(limit=2, max_usd=cap))                                # pending ONE + new ONE > cap
    assert len(env.fb.created) == 1 and len(state(env)) == 1
    env.fb.end()
    ET.collect(args(max_usd=cap))                                         # reservation -> small actual cost
    st = run_status(env)
    assert st["run_pending"] == 0 and st["run_spent"] == pytest.approx(ACTUAL)
    ET.run(args(limit=2, max_usd=cap))                                    # ACTUAL + ONE <= cap: allowed
    assert env.fb.created == [["li_2"], ["li_1"]]


def test_retry_after_errored_result_is_capped_and_not_double_counted(env):
    env.fb.script["li_2"] = ("errored", None)
    cap = 2 * ONE + 1e-6
    ET.run(args(max_usd=cap))
    env.fb.end()
    ET.collect(args(max_usd=cap))
    st = run_status(env)
    assert st["run_pending"] == 0 and st["run_spent"] == pytest.approx(ACTUAL)   # errored is not billed
    env.fb.script["li_2"] = ("succeeded", ("end_turn", ANS["li_2"]))
    ET.run(args(max_usd=cap))                                             # retry li_2 only
    assert env.fb.created[-1] == ["li_2"]
    st = run_status(env)
    assert st["run_pending"] == pytest.approx(ONE) and st["run_spent"] == pytest.approx(ACTUAL)
    env.fb.end()
    ET.collect(args(max_usd=cap))
    st = run_status(env)
    assert st["run_pending"] == 0 and st["run_spent"] == pytest.approx(2 * ACTUAL)


def test_retry_invalid_answer_counts_previous_spend(env):
    env.fb.script["li_2"] = ("succeeded", ("max_tokens", ANS["li_2"]))    # paid, unusable
    ET.run(args())
    env.fb.end()
    ET.collect(args())
    assert len(task_rows()) == 2                                          # both billed
    ET.run(args())                                                        # held: not resubmitted by default
    assert len(env.fb.created) == 1
    with pytest.raises(SystemExit):
        ET.run(args(retry_invalid=True, max_usd=2 * ACTUAL + ONE - 1e-6))  # previous spend counts
    ET.run(args(retry_invalid=True, max_usd=2 * ACTUAL + ONE + 1e-6))
    assert env.fb.created[-1] == ["li_2"]


def test_partial_collection_never_double_counts(env, monkeypatch):
    ET.run(args())
    env.fb.end()
    R = ET.runner("claude-sonnet-5-5")
    real = ET.recorder("claude-sonnet-5-5")
    calls = []

    def crash_after_first(c, u, eid):
        real(c, u, eid)
        calls.append(c)
        if len(calls) == 1:
            raise KeyboardInterrupt("crash after the first usage row")
    with pytest.raises(KeyboardInterrupt):
        R.collect(env.client, dict(zip(POSTS.posting_id, POSTS.description)), crash_after_first)
    st = ET.spend_status(R)
    assert state(env)[0]["status"] == "submitted"                         # batch not marked collected
    assert st["run_spent"] == pytest.approx(ACTUAL) and st["run_pending"] == pytest.approx(ONE)  # released per request
    assert st["run_spent"] + st["run_pending"] <= 2 * ONE
    ET.collect(args())
    st = ET.spend_status(R)
    assert st["run_pending"] == 0 and st["run_spent"] == pytest.approx(2 * ACTUAL) and len(task_rows()) == 2


def test_uncertain_create_keeps_reservation_until_a_person_decides(env):
    def boom(requests):
        env.fb.created.append([r["custom_id"] for r in requests])
        raise TimeoutError("read timed out")                              # did the API accept it? unknown
    env.fb.create = boom
    with pytest.raises(TimeoutError):
        ET.run(args())
    b = state(env)[0]
    assert b["status"] == "intent" and "TimeoutError" in b["create_error"]
    assert ET.pending_usd_all_runs() == pytest.approx(2 * ONE)          # still reserved
    with pytest.raises(BR.OpenIntent):
        ET.run(args())                                                    # blocked, nothing released
    assert ET.pending_usd_all_runs() == pytest.approx(2 * ONE)
    R = ET.runner("claude-sonnet-5-5")
    R.resolve_intents("abandon")                                          # explicit human decision
    assert ET.pending_usd_all_runs() == 0 and state(env)[0]["status"] == "abandoned"


def test_reservation_of_one_run_blocks_another_runs_budget(env, monkeypatch):
    ET.run(args())                                                        # run A reserves 2 x ONE
    spent = S.cumulative()
    monkeypatch.setattr(S, "BUDGET", spent + 2 * ONE + ONE / 2)           # room for half a request more
    monkeypatch.setattr(ET, "RUN_TAG", "other")                           # run B: another folder
    with pytest.raises(SystemExit):
        ET.run(args(max_usd=10))
    assert len(env.fb.created) == 1


def test_adopt_batch_cli_after_crash(env):
    env.fb.crash = True
    with pytest.raises(KeyboardInterrupt):
        ET.run(args())
    with pytest.raises(BR.OpenIntent):
        ET.run(args())                                                    # refuses to resubmit
    assert ET.pending_usd_all_runs() == pytest.approx(2 * ONE)           # reservation kept meanwhile
    intent = state(env)[0]["intent_id"]
    ET.adopt(NS(model="claude-sonnet-5-5", intent_id=intent, batch_id="msgbatch_1", force_unlock=False))
    env.fb.crash = False
    env.fb.end()
    ET.collect(args())
    assert len(env.fb.created) == 1 and ET.pending_usd_all_runs() == 0
    st = pd.read_csv(env.run / "posting_status.csv").set_index("posting_id").status.to_dict()
    assert st == {"li_1": "done", "li_2": "no_tasks"}


def test_live_paths_refuse_an_unmigrated_ledger(env):
    env.ledger.write_text(LEGACY)
    with pytest.raises(S.LedgerNeedsMigration):
        ET.run(args())
    with pytest.raises(S.LedgerNeedsMigration):
        ET.collect(args())
    assert env.fb.created == [] and env.ledger.read_text() == LEGACY        # not rewritten implicitly


# ---------------------------------------------------------------- spend ledger (real spend_tracker, tmp file)
@pytest.fixture
def ledger(tmp_path, monkeypatch):
    f = tmp_path / "spend_ledger.csv"
    f.write_text(LEGACY)
    monkeypatch.setattr(S, "LEDGER", f)
    return f


def test_event_recording_needs_explicit_migration_then_is_idempotent(ledger):
    u = {"input_tokens": 100, "output_tokens": 50}
    with pytest.raises(S.LedgerNeedsMigration):
        S.record("r", "claude-sonnet-5-5", "li_1", u, event_id="msgbatch_1/li_1")
    assert ledger.read_text() == LEGACY
    assert S.migrate_add_event_column(ledger)["status"] == "migrated"
    assert S.migrate_add_event_column(ledger)["status"] == "already_migrated"
    assert S.record("r", "claude-sonnet-5-5", "li_1", u, event_id="msgbatch_1/li_1") > 0
    assert S.record("r", "claude-sonnet-5-5", "li_1", u, event_id="msgbatch_1/li_1") is None   # re-collection
    S.record("r", "claude-sonnet-5-5", "li_1", u, event_id="msgbatch_2/li_1")                  # a real retry
    S.record("old_script", "claude-sonnet-5-5", "x", u)                                       # legacy caller
    df = pd.read_csv(ledger)                                              # pandas readers keep working
    assert list(df.columns) == S.COLS + ["event_id"] and len(df) == 4
    assert df.iloc[0].tolist()[:11] == pd.read_csv(io.StringIO(LEGACY)).iloc[0].tolist()   # old row unchanged
    assert S.cumulative() == pytest.approx(df.usd.sum())
    assert ledger.read_bytes().count(b"\r") == 0


def test_appended_row_ends_with_lf_only(ledger):
    """O_BINARY fix (2026-12-02): on Windows a row written by spend_tracker ends with LF, never CRLF."""
    before = ledger.read_bytes()
    S.record("r", "claude-sonnet-5-5", "li_1", {"input_tokens": 100, "output_tokens": 50})
    row = ledger.read_bytes()[len(before):]
    assert row.endswith(b"\n") and not row.endswith(b"\r\n") and row.count(b"\n") == 1


def test_legacy_record_without_event_id_leaves_header_alone(ledger):
    S.record("old_script", "claude-sonnet-5-5", "x", {"input_tokens": 1, "output_tokens": 1})
    assert list(pd.read_csv(ledger).columns) == S.COLS


def test_truncated_ledger_tail_stops_event_recording_and_migration(ledger):
    S.migrate_add_event_column(ledger)
    ledger.write_text(ledger.read_text() + "2026-11-29T00:00:00+00:00,r,claude-sonnet-5-5,li_1,True,10")
    before = ledger.read_bytes()
    with pytest.raises(S.LedgerTailError):
        S.record("r", "claude-sonnet-5-5", "li_1", {"input_tokens": 1}, event_id="msgbatch_1/li_1")
    assert ledger.read_bytes() == before


def test_migration_cli_requires_explicit_ledger_path(ledger):
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "scripts/spend_tracker.py"), "--add-event-column"],
                       capture_output=True, text=True, env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": ""})
    assert r.returncode != 0 and "explicit --ledger" in (r.stderr + r.stdout)


def test_stale_lock_is_not_stolen(ledger, monkeypatch):
    monkeypatch.setattr(S, "LOCK_TIMEOUT", 0.2)
    S.lock_path().write_text("99999 2026-11-29T00:00:00+00:00")           # a crashed holder
    with pytest.raises(S.SpendLocked):
        S.record("old_script", "claude-sonnet-5-5", "x", {"input_tokens": 1})
    assert ledger.read_text() == LEGACY and S.lock_path().exists()
    S.lock_path().unlink()


def test_lock_is_reentrant_and_released(ledger):
    with S.spend_lock():
        with S.spend_lock():
            S.record("old_script", "claude-sonnet-5-5", "x", {"input_tokens": 1})
        assert S.lock_path().exists()
    assert not S.lock_path().exists()


# ---------------------------------------------------------------- concurrency (separate processes)
CTX = mp.get_context("spawn")


def _run_all(procs):
    for p in procs:
        p.start()
    for p in procs:
        p.join(60)
        assert p.exitcode == 0


def test_concurrent_recording_of_one_event_writes_one_row(ledger):
    S.migrate_add_event_column(ledger)
    start, q = CTX.Event(), CTX.Queue()
    procs = [CTX.Process(target=W.record_same_event, args=(str(ledger), start, q)) for _ in range(6)]
    for p in procs:
        p.start()
    start.set()
    for p in procs:
        p.join(60)
    wrote = [q.get(timeout=10) for _ in procs]
    assert sum(wrote) == 1
    assert [r["event_id"] for r in S.rows() if r["event_id"]] == ["msgbatch_1/li_1"]


def test_migration_during_concurrent_appends_loses_no_row(ledger):
    start, q = CTX.Event(), CTX.Queue()
    procs = [CTX.Process(target=W.legacy_appends, args=(str(ledger), start, 40, t)) for t in "abc"]
    procs.append(CTX.Process(target=W.migrate, args=(str(ledger), start, q)))
    for p in procs:
        p.start()
    start.set()
    for p in procs:
        p.join(60)
        assert p.exitcode == 0
    assert q.get(timeout=10) == "migrated"
    df = pd.read_csv(ledger)
    assert len(df) == 1 + 120 and "event_id" in df.columns                # every append survived
    assert sorted(df.posting_id[1:]) == sorted(f"{t}{i}" for t in "abc" for i in range(40))
    assert ledger.read_text().count("\n") == 122                          # header + 121 whole lines


def test_two_runs_racing_for_the_last_budget_reserve_only_once(tmp_path):
    led = tmp_path / "ledger.csv"
    led.write_text(LEGACY)
    S.migrate_add_event_column(led)
    start, q = CTX.Event(), CTX.Queue()
    budget = 0.000004 + 0.15                                              # room for one 0.10 reservation
    procs = [CTX.Process(target=W.reserve_one, args=(str(tmp_path), tag, budget, start, q)) for tag in ("a", "b")]
    for p in procs:
        p.start()
    start.set()
    for p in procs:
        p.join(60)
        assert p.exitcode == 0
    assert sorted(q.get(timeout=10) for _ in procs) == ["reserved", "stopped"]
    intents = [b for f in (tmp_path / "runs").glob("*/batches.json") for b in json.loads(f.read_text())]
    assert len(intents) == 1 and intents[0]["status"] == "intent"


# ---------------------------------------------------------------- skill-extraction estimate is not contaminated
def test_est_out_ignores_task_extraction_rows(monkeypatch):
    import claude_batch_eval as CBE
    rows = [{"model": "claude-sonnet-5-5", "batch": "True", "posting_id": "li_1", "run_id": "v9a_claude-sonnet-5-5",
             "output_tokens": "1000"},
            {"model": "claude-sonnet-5-5", "batch": "True", "posting_id": "li_2", "run_id": "task_extraction_v2_pilot30",
             "output_tokens": "16000"}]
    monkeypatch.setattr(CBE.S, "rows", lambda: rows)
    assert CBE.est_out("claude-sonnet-5-5") == 1000
    monkeypatch.setattr(CBE.S, "rows", lambda: rows[1:])
    assert CBE.est_out("claude-sonnet-5-5") == CBE.EST_OUT_FIRST                # task rows alone -> no measurement


# ---------------------------------------------------------------- offline reassembly
def test_reassemble_snapshots_then_rebuilds_with_same_ids(env):
    ET.run(args())
    env.fb.end()
    ET.collect(args())
    before = (env.run / "task_statements.csv").read_bytes()
    created = len(env.fb.created)
    ET.reassemble(NS(model="claude-sonnet-5-5"))
    snap = env.run / "snapshots" / ET.TE.GATE_VERSION
    assert (snap / "task_statements.csv").read_bytes() == before and (snap / "manifest.json").exists()
    new = pd.read_csv(env.run / "task_statements.csv", keep_default_na=False)
    assert list(new.task_statement_id) == ["li_1:task:1", "li_1:task:2"] and set(new.gate_version) == {ET.TE.GATE_VERSION}
    assert len(env.fb.created) == created and not (snap / "id_mapping.csv").exists()     # no API, ids unchanged
    ET.reassemble(NS(model="claude-sonnet-5-5"))                                         # same content: no error


def test_snapshot_never_overwritten_with_different_content(env):
    ET.run(args())
    env.fb.end()
    ET.collect(args())
    ET.reassemble(NS(model="claude-sonnet-5-5"))
    snap = env.run / "snapshots" / ET.TE.GATE_VERSION / "task_statements.csv"
    snap.write_text(snap.read_text() + "tampered\n")
    with pytest.raises(SystemExit):
        ET.reassemble(NS(model="claude-sonnet-5-5"))


# ---------------------------------------------------------------- frozen evaluation set + blind workbook
P7 = pd.DataFrame({"posting_id": [f"li_{i}" for i in range(1, 8)], "n": range(1, 8),
                   "sector": ["AI/Data", "AI/Data", "AI/Data", "IT", "IT", "Legal", "Legal"],
                   "role_group": list("abcdefg"), "title": [f"t{i}" for i in range(1, 8)],
                   "company_name": [""] * 7,
                   "description": [f"You will review item {i} and draft memo {i}." for i in range(1, 8)]})


@pytest.fixture
def evalenv(env, monkeypatch):
    d = env.tmp / "task_extraction"
    d.mkdir()
    pilot, man = d / "pilot_30.csv", d / "pilot_30_manifest.json"
    P7.drop(columns=["title", "company_name", "description"]).to_csv(pilot, index=False)
    man.write_text('{"n": 7}')
    for k, v in {"PILOT": pilot, "PILOT_MANIFEST": man, "EVAL_SET": d / "eval_25.csv",
                 "EVAL_MANIFEST": d / "eval_25_manifest.json", "GOLD_DIR": env.tmp / "gold"}.items():
        monkeypatch.setattr(ET, k, v)
    monkeypatch.setattr(ET, "pilot_postings", lambda: P7.copy())
    monkeypatch.setattr(ET, "load_postings", lambda: P7.copy())
    return env


def test_freeze_eval_excludes_smoke_records_config_and_refuses_rebuild(evalenv):
    ET.freeze_eval()
    m = json.loads(ET.EVAL_MANIFEST.read_text())
    smoke = list(ET.select_limit(P7, ET.SMOKE_N).posting_id)
    e = list(pd.read_csv(ET.EVAL_SET).posting_id)
    assert m["excluded_smoke"]["posting_ids"] == smoke and not set(e) & set(smoke) and len(e) == 2
    fc = m["frozen_config"]
    assert fc["gate_version"] == ET.TE.GATE_VERSION and fc["prompt_version"] == "task_extraction_v2"
    assert fc["schema_sha256"] == BR.schema_sha256(ET.TE.SCHEMA) and fc["max_tokens"] == ET.MAX_TOKENS
    assert "description" not in pd.read_csv(ET.EVAL_SET).columns                      # ids + hashes, no text
    with pytest.raises(SystemExit):
        ET.freeze_eval()
    assert ET.verify_eval() == []


def test_eval_set_tampering_or_config_change_is_caught(evalenv, monkeypatch):
    ET.freeze_eval()
    monkeypatch.setattr(ET.TE, "GATE_VERSION", "gate_v9")
    assert any("gate_version" in x for x in ET.eval_config_problems(ET.runner("claude-sonnet-5-5")))
    with pytest.raises(SystemExit):
        ET.run(args(set="eval25"))                                                   # live run refuses
    assert evalenv.fb.created == []
    monkeypatch.setattr(ET.TE, "GATE_VERSION", json.loads(ET.EVAL_MANIFEST.read_text())["frozen_config"]["gate_version"])
    ET.EVAL_SET.write_text(ET.EVAL_SET.read_text() + "li_99,99,IT,x,1,abc\n")
    with pytest.raises(SystemExit):
        ET.eval_postings()


def test_blind_workbook_requires_explicit_completion(evalenv, capsys):
    from openpyxl import load_workbook
    ET.freeze_eval()
    out = ET.GOLD_DIR / "wb.xlsx"
    ET.label_sheets_eval(out)
    with pytest.raises(SystemExit):
        ET.label_sheets_eval(out)                                                    # never overwrites
    wb = load_workbook(out)
    sheets = [n for n in wb.sheetnames if n.startswith("E")]
    assert len(sheets) == 2 and all(wb[n]["B3"].value == "not_started" for n in sheets)
    assert any("BLIND" in str(r[0]) for r in wb["how_to"].iter_rows(values_only=True))
    text = " ".join(str(c.value) for n in sheets for row in wb[n].iter_rows() for c in row if c.value)
    assert "draft memo" in text and "Draft memo" not in text                          # posting text only, no outputs
    a, b = wb[sheets[0]], wb[sheets[1]]
    a["B3"] = "complete_no_tasks"
    a["B8"], a["C8"], a["D8"], a["E8"] = "Review item", "review item", "duties", "perform"   # contradiction
    b["B3"] = "complete_with_tasks"                                                  # but no rows
    wb.save(out)
    capsys.readouterr()
    ET.check_labels(out)
    rep = capsys.readouterr().out
    assert "tasks filled but status says no tasks" in rep and "status complete_with_tasks but no task rows" in rep
