"""scripts/extract_tasks.py live path end to end with a fake client: projection, cap, submit, resume, collect,
assemble. Paths, the client and the spend ledger are all patched; nothing outside tmp_path is written."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import extract_tasks as ET  # noqa: E402
import spend_tracker as S  # noqa: E402
from test_batch_runner import FakeBatches  # noqa: E402

POSTS = pd.DataFrame({"posting_id": ["li_1", "li_2"], "n": [1, 2], "sector": ["Legal", "IT"],
                      "role_group": ["contracts", "security"], "title": ["t1", "t2"], "company_name": ["", ""],
                      "description": ["You will draft memos and review contracts.", "Requirements: Python."]})
ANS = {"li_1": json.dumps({"tasks": [{"task": "Draft memos", "evidence": "draft memos", "section": "duties"},
                                     {"task": "Review contracts", "evidence": "review contracts", "section": "duties"}]}),
       "li_2": json.dumps({"tasks": []})}


@pytest.fixture
def env(tmp_path, monkeypatch):
    fb = FakeBatches({c: ("succeeded", ("end_turn", t)) for c, t in ANS.items()})
    client = NS(messages=NS(batches=fb, count_tokens=lambda **kw: NS(input_tokens=1000)))
    ledger = []
    monkeypatch.setattr(ET, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(ET, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(ET, "pilot_postings", lambda: POSTS.copy())
    monkeypatch.setattr(ET, "live_client", lambda: client)
    monkeypatch.setattr(ET, "PILOT_MANIFEST", tmp_path / "manifest.json")
    (tmp_path / "manifest.json").write_text("{}")
    monkeypatch.setattr(S, "record", lambda *a, **k: ledger.append(a[2]))
    monkeypatch.setattr(S, "check_budget", lambda proj, *a: ledger.append(("budget", round(proj, 6))))
    monkeypatch.setattr(S, "write_md", lambda: None)
    monkeypatch.setattr(S, "cumulative", lambda: 0.0)
    return NS(fb=fb, ledger=ledger, run=tmp_path / "runs" / "tasks_v1_claude-sonnet-5-5_pilot30")


def args(**kw):
    d = dict(model="claude-sonnet-5-5", live=True, limit=None, max_usd=0.5, retry_invalid=False,
             abandon_intent=False, force_unlock=False)
    return NS(**{**d, **kw})


def test_cap_stops_before_any_submission(env):
    with pytest.raises(SystemExit):
        ET.run(args(max_usd=0.000001))
    assert env.fb.created == [] and not (env.run / "batches.json").exists()


def test_live_submit_resume_collect_assemble(env):
    ET.run(args())                                     # submit
    assert len(env.fb.created) == 1 and env.ledger[0][0] == "budget"
    ET.run(args())                                     # rerun while in flight: no second batch
    assert len(env.fb.created) == 1
    env.fb.end()
    ET.collect(args())
    assert sorted(x for x in env.ledger if isinstance(x, str)) == ["li_1", "li_2"]   # usage recorded per response
    st = pd.read_csv(env.run / "posting_status.csv").set_index("posting_id").status.to_dict()
    assert st == {"li_1": "done", "li_2": "no_tasks"}
    rows = pd.read_csv(env.run / "task_statements.csv")
    assert list(rows.task_statement_id) == ["li_1:task:1", "li_1:task:2"] and set(rows.status) == {"accepted"}
    assert json.loads((env.run / "run.json").read_text())["prompt_version"] == "task_extraction_v1"
    ET.run(args())                                     # everything cached: nothing submitted
    assert len(env.fb.created) == 1
