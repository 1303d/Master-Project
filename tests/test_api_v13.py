"""API 1.3.0 (docs/ui_v2_plan.md part B): the UI v2 statuses (Changes requested, Posted internally, HM recall, HR
posts), requisition details (experience, education, route, offer) and the Core / Optional tag on items.
Runs on both backends (DB_BACKEND). Free, local, sample data."""
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import state  # noqa: E402

SERVING_DB = ROOT / "data/serving/serving_v1.sqlite"
pytestmark = pytest.mark.skipif(not SERVING_DB.exists(), reason="serving DB not built")
ROLE = "data-engineer"


@pytest.fixture(scope="module")
def who(tmp_path_factory):
    import seed_sample_app
    from fastapi.testclient import TestClient
    from app.main import app
    p = tmp_path_factory.mktemp("v13") / "app_state.sqlite"
    old = os.environ.get("APP_STATE_DB")
    os.environ["APP_STATE_DB"] = str(p)
    assert seed_sample_app.seed(p)["seeded"]
    out = {}
    for k, uid in (("hm", "u-hm"), ("hr", "u-hr"), ("ta", "u-ta"), ("admin", "u-admin")):
        out[k] = TestClient(app)
        assert out[k].post("/session", json={"user_id": uid}).status_code == 200
    yield out
    if old is None:
        os.environ.pop("APP_STATE_DB", None)
    else:
        os.environ["APP_STATE_DB"] = old


def new_req(who):
    res = who["hm"].post("/requisitions", json={"title": "Data Engineer v13", "role_id": ROLE})
    assert res.status_code == 201, res.text
    return res.json()["data"]


def cur(who, q):
    return who["hr"].get(f"/requisitions/{q['req_id']}").json()["data"]


def move(who, role, q, to, note=None):
    return who[role].post(f"/requisitions/{q['req_id']}/transitions",
                          json={"to": to, "row_version": cur(who, q)["row_version"], "note": note})


def details(who, role, q, **body):
    return who[role].patch(f"/requisitions/{q['req_id']}/details",
                           json={"row_version": cur(who, q)["row_version"], **body})


def items_for(who, n_tasks=2):
    d = who["hm"].get(f"/roles/{ROLE}/tasks", params={"seniority": "all"}).json()["data"]
    tasks = [g["iwa_id"] for g in d["groups"][:n_tasks]]
    sec = who["hm"].post("/requirements/suggest", json={"role_id": ROLE, "iwa_ids": tasks}).json()["data"]
    return tasks, sec


OFFER = {"loc": "Boston, MA", "type": "Hybrid", "min": 120000, "max": 150000}


# ---------------------------------------------------------------- statuses (her flow)
def test_internal_flow_changes_requested_recall_post_internally_then_filled(who):
    q = new_req(who)
    assert q["details"] == {}
    assert move(who, "hm", q, "With HR").status_code == 200
    assert move(who, "hm", q, "Draft").status_code == 200                       # recall, no note
    assert move(who, "hm", q, "With HR").status_code == 200
    assert move(who, "hr", q, "Changes requested").status_code == 422           # note required
    assert move(who, "hr", q, "Changes requested", note="Add the cloud tasks").status_code == 200
    tasks, sec = items_for(who)                                                 # the HM edits while changes are asked
    body = {"row_version": cur(who, q)["row_version"],
            "items": [{"kind": "task", "ref_id": t, "source": "posting_data"} for t in tasks]}
    assert who["hm"].put(f"/requisitions/{q['req_id']}/items", json=body).status_code == 200
    assert details(who, "hm", q, route="Internal", experience="3-5 years").status_code == 200
    assert move(who, "hm", q, "With HR").status_code == 200
    assert move(who, "hr", q, "Approved").status_code == 200
    assert move(who, "hr", q, "Posted internally").status_code == 200
    assert move(who, "hr", q, "Filled internally").status_code == 200           # no note needed from here
    h = who["hr"].get(f"/requisitions/{q['req_id']}/history").json()["data"]
    assert [x["to"] for x in h] == ["With HR", "Draft", "With HR", "Changes requested", "With HR", "Approved",
                                    "Posted internally", "Filled internally"]
    assert h[3]["note"] == "Add the cloud tasks"


def test_both_internal_then_public_and_external_direct(who):
    q = new_req(who)
    for role, to in (("hm", "With HR"), ("hr", "Approved"), ("hr", "Posted internally"), ("hr", "Posted")):
        assert move(who, role, q, to).status_code == 200, to
    q2 = new_req(who)
    for role, to in (("hm", "With HR"), ("hr", "Approved"), ("hr", "Posted")):
        assert move(who, role, q2, to).status_code == 200, to
    assert move(who, "hr", q2, "Draft", note="x").status_code == 409            # Posted is final


def test_only_the_right_persona_moves(who):
    q = new_req(who)
    assert move(who, "hm", q, "With HR").status_code == 200
    assert move(who, "hm", q, "Changes requested", note="n").status_code == 403  # only HR asks for changes
    assert move(who, "hm", q, "Approved").status_code == 403
    assert move(who, "hr", q, "Approved").status_code == 200
    assert move(who, "hm", q, "Posted internally").status_code == 403
    assert move(who, "ta", q, "Posted internally").status_code == 404           # TA cannot see Approved
    assert move(who, "hm", q, "Draft").status_code == 409                       # recall only from With HR


def test_items_locked_outside_draft_and_changes_requested(who):
    q = new_req(who)
    assert move(who, "hm", q, "With HR").status_code == 200
    body = {"row_version": cur(who, q)["row_version"], "items": []}
    assert who["hm"].put(f"/requisitions/{q['req_id']}/items", json=body).status_code == 409


# ---------------------------------------------------------------- details
def test_details_owner_fields_and_hr_offer(who):
    q = new_req(who)
    r = details(who, "hm", q, experience="3-5 years", education="Bachelor's or equivalent experience", route="Both")
    assert r.status_code == 200, r.text
    assert r.json()["data"]["details"] == {"experience": "3-5 years", "route": "Both",
                                           "education": "Bachelor's or equivalent experience"}
    assert details(who, "hr", q, offer=OFFER).status_code == 409                # HR sets the offer once it is sent
    assert details(who, "hr", q, route="Internal").status_code == 403           # route is the HM's
    assert move(who, "hm", q, "With HR").status_code == 200
    assert details(who, "hm", q, route="Internal").status_code == 409           # HM fields lock when sent
    assert details(who, "hm", q, offer=OFFER).status_code == 403                # offer is HR's
    r = details(who, "hr", q, offer=OFFER)
    assert r.status_code == 200 and r.json()["data"]["details"]["offer"] == OFFER
    assert details(who, "hr", q, offer=None).json()["data"]["details"].get("offer") is None   # null clears it
    no_pay = {"loc": "Boston, MA", "type": "Remote"}                            # salary is optional (both or neither)
    assert details(who, "hr", q, offer=no_pay).json()["data"]["details"]["offer"] == {**no_pay, "min": None, "max": None}
    lst = who["hr"].get("/requisitions").json()["data"]
    assert next(x for x in lst if x["req_id"] == q["req_id"])["details"]["route"] == "Both"


@pytest.mark.parametrize("body", [
    {"route": "Sideways"}, {"experience": "x" * 101}, {"education": "y" * 201}, {"colour": "red"},
    {"offer": {"loc": "Boston", "type": "Hybrid", "min": 10, "max": 5}},
    {"offer": {"loc": "Boston", "type": "Office", "min": 1, "max": 2}},
    {"offer": {"loc": "", "type": "Remote", "min": 1, "max": 2}},
    {"offer": {"loc": "Boston", "type": "Remote", "min": -1, "max": 2}},
    {"offer": {"loc": "Boston", "type": "Remote", "min": 1, "max": 2, "bonus": 3}},
    {"offer": {"loc": "Boston", "type": "Remote", "min": 100}},
    {"experience": "bad\x07text"}, {}])
def test_details_validation(who, body):
    q = new_req(who)
    if "offer" in body:
        assert move(who, "hm", q, "With HR").status_code == 200
    role = "hr" if "offer" in body else "hm"
    assert details(who, role, q, **body).status_code == 422, body


def test_details_stale_version(who):
    q = new_req(who)
    res = who["hm"].patch(f"/requisitions/{q['req_id']}/details", json={"row_version": 99, "route": "Internal"})
    assert res.status_code == 409


# ---------------------------------------------------------------- Core / Optional tag
def test_tags_default_by_section_and_stored_choice(who):
    q = new_req(who)
    tasks, sec = items_for(who)
    need = sec["needed_for_tasks"][0]["skill_id"]
    common = sec["common_for_role"][0]["skill_id"]
    items = [{"kind": "task", "ref_id": tasks[0], "source": "posting_data"},
             {"kind": "task", "ref_id": tasks[1], "source": "posting_data", "tag": "Optional"},
             {"kind": "skill", "ref_id": need, "source": "posting_data"},
             {"kind": "skill", "ref_id": common, "source": "posting_data"},
             {"kind": "skill", "ref_id": sec["common_for_role"][1]["skill_id"],
              "source": "posting_data", "tag": "Core"}]
    res = who["hm"].put(f"/requisitions/{q['req_id']}/items",
                        json={"row_version": cur(who, q)["row_version"], "items": items})
    assert res.status_code == 200, res.text
    got = {(i["kind"], i["ref_id"]): (i["section"], i["tag"]) for i in res.json()["data"]["items"]}
    assert got[("task", tasks[0])][1] == "Core" and got[("task", tasks[1])][1] == "Optional"
    assert got[("skill", need)] == ("needed_for_tasks", "Core")
    assert got[("skill", common)] == ("common_for_role", "Optional")
    assert got[("skill", sec["common_for_role"][1]["skill_id"])][1] == "Core"          # the HM's choice is kept
    assert all(t == "Optional" for s, t in got.values() if s == "company_standard")
    assert all(i["reason"] for i in res.json()["data"]["items"])                      # reasons stay with the tag
    bad = {"row_version": cur(who, q)["row_version"],
           "items": [{"kind": "task", "ref_id": tasks[0], "source": "posting_data", "tag": "Must"}]}
    assert who["hm"].put(f"/requisitions/{q['req_id']}/items", json=bad).status_code == 422


# ---------------------------------------------------------------- migration 0006 keeps existing data
def test_0006_0007_upgrade_keeps_requisitions_items_log_and_roles(tmp_path):
    old = tmp_path / "mig"
    old.mkdir()
    for f in state.MIGRATIONS.glob("000[1-5]_*.sql"):
        shutil.copy(f, old / f.name)
    p = tmp_path / "up.sqlite"
    state.migrate(p, old)
    t = state.now()
    c = state.connect(p)
    c.execute("insert into orgs values ('o', 'O', 'sample', ?)", (t,))
    c.execute("insert into users values ('u', 'o', 'U', null, 'sample', ?)", (t,))
    c.execute("insert into user_roles values ('u', 'hiring_manager')")
    c.execute("insert into requisitions values ('q', 'o', 'u', 'T', 'r', 'all', 'v1', 'With HR', 2, 'user', ?, ?)",
              (t, t))
    c.execute("insert into requisition_items (item_id, req_id, kind, ref_id, source, section, reason, position) "
              "values ('i', 'q', 'skill', 's', 'added_by_user', 'added_by_user', 'r', 0)")
    c.execute("insert into requisition_status_log values ('l', 'q', 1, 'Draft', 'With HR', 'u', null, ?)", (t,))
    c.commit()
    c.close()
    assert state.migrate(p) == ["0006_v13_statuses_details", "0007_employee_persona", "0008_user_access"]
    c = state.connect(p)
    try:
        assert tuple(c.execute("select status, row_version, details from requisitions").fetchone()) == \
            ("With HR", 2, None)
        assert c.execute("select count(*) from requisition_items").fetchone()[0] == 1      # not cascaded away
        assert c.execute("select count(*) from requisition_status_log").fetchone()[0] == 1
        assert c.execute("select tag from requisition_items").fetchone()[0] is None
        assert c.execute("select role from user_roles").fetchall()[0][0] == "hiring_manager"   # kept by 0007
        c.execute("insert into user_roles values ('u', 'employee')")                   # 0007: new role accepted
        c.execute("update requisitions set status = 'Posted internally'")                 # new status accepted
        c.commit()
        with pytest.raises(Exception):
            c.execute("update requisitions set status = 'Archived'")                      # check still enforced
        c.rollback()
        with pytest.raises(Exception):                                                    # foreign keys still on
            c.execute("insert into requisition_items (item_id, req_id, kind, ref_id, source, position) "
                      "values ('j', 'nope', 'skill', 's', 'added_by_user', 1)")
        c.rollback()
    finally:
        c.close()
