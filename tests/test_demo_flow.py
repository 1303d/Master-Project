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
                                                                     "company_standard", "added_by_user"}
    # v1.1.0: reasons in every section, company standard items auto-added and kept
    std = s["1d company standard list (any persona reads it; only admin changes it)"]["data"]["skills"]
    std = [x["skill_id"] for x in std]
    assert len(std) == 5
    assert all(g["reason"] for g in s["2b role page: task groups"]["data"]["groups"])
    for k in ("needed_for_tasks", "common_for_role", "company_standard"):
        assert sec[k] and all(x["reason"] for x in sec[k]), k
    assert [x["skill_id"] for x in sec["company_standard"]] == std
    assert not set(std) & {x["skill_id"] for x in sec["needed_for_tasks"] + sec["common_for_role"]}   # precedence
    assert sec["needed_for_tasks"][0]["reason"].startswith("Linked to your task group")
    # v1.1.2 click path: every ticked task group has linked skills; one empty group is previewed, never ticked
    from app import reasons
    body = {x["step"]: x["body"] for x in runs[0]}
    for k in ("2c skills in sections for the chosen task groups", "2d skills in sections: paralegal-legal-assistant",
              "2e skills in sections: data-scientist"):
        d = s[k]["data"]
        assert d["needed_for_tasks_empty"] == [], k
        assert {x["iwa_id"] for x in d["needed_for_tasks"]} == set(body[k]["iwa_ids"]), k
    empty = s["2c-empty preview an unticked task group with no linked skill (empty-state sentence)"]["data"]
    assert empty["needed_for_tasks"] == [] and [e["reason"] for e in empty["needed_for_tasks_empty"]] ==         [reasons.needed_empty()]
    created = s["3a create draft"]["data"]["items"]
    assert [(i["ref_id"], i["section"]) for i in created] == [(x, "company_standard") for x in std]
    assert [i["ref_id"] for i in items if i["section"] == "company_standard"] == std              # not removed
    assert all(i["reason"] for i in items) and {i["reason"] for i in items if i["section"] == "added_by_user"} ==         {"Added by you."}
    assert {i["user_note"] for i in items if i["section"] == "added_by_user"} == {"team uses it"}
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
