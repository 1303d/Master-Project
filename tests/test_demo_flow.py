"""The Workhuman demo story end to end through the API (scripts/demo_flow.py), on a fresh seed, run twice: the
normalised transcript must be the same both times and equal the committed docs/api/demo_transcript.json (the source of
the examples in docs/frontend_api_guide.md). Free, local, sample data only. Needs the read-side DB.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
pytestmark = pytest.mark.skipif(not (ROOT / "data/serving/serving_v1.sqlite").exists(), reason="serving DB not built")


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    import demo_flow
    return [demo_flow.fresh_run(tmp_path_factory.mktemp(f"run{i}")) for i in range(2)]


def test_demo_story_is_repeatable(runs):
    a, b = runs
    assert len(a) == len(b) and a == b


def test_demo_story_matches_the_committed_transcript(runs):
    saved = json.loads((ROOT / "docs/api/demo_transcript.json").read_text(encoding="utf-8"))
    assert runs[0] == saved, "API answers changed: python scripts/demo_flow.py, review the diff, update the guide"


def test_demo_story_outcomes(runs):
    s = {x["step"]: x["response"] for x in runs[0]}
    sec = s["2c skills in sections for the chosen task groups"]["data"]
    assert sec["needed_for_tasks"] and sec["common_for_role"]
    items = s["4b edit items"]["data"]["items"]
    assert {i["section"] for i in items if i["kind"] == "skill"} == {"needed_for_tasks", "common_for_role",
                                                                     "added_by_user"}
    hist = s["5g HR sees the full history"]["data"]
    assert [h["to"] for h in hist] == ["With HR", "Draft", "With HR", "Approved", "Sent to TA"]
    assert hist[1]["note"] == "Please confirm the network skills."
    assert s["6b TA status history"]["data"] == [{"from": "Approved", "to": "Sent to TA", "at": "<time>"}]
    before = s["7b internal candidates (sample)"]["data"]["candidates"]
    assert [c["candidate_label"] for c in before] == ["Candidate A", "Candidate B", "Candidate C"]
    assert all("name" not in c for c in before)
    assert s["8c simulated employee consents"]["data"]["simulated"] is True
    after = s["8d HM sees the name on the candidate"]["data"]["candidates"]
    assert after[0]["name"].endswith("(sample)") and all("name" not in c for c in after[1:])
    assert s["8e HM sees the intro request with the name"]["data"][0]["name"] == after[0]["name"]
    for k in ("7a recognition summary (sample)", "7b internal candidates (sample)"):
        assert s[k]["provenance"] == "sample" and "sample" in s[k]["data"]["label"]
