"""Write-side endpoints (docs/write_side_plan.md, demo MUST items): sessions, drafts, transitions, recognition,
candidates, intro requests, consent, engagement, privacy, seeder, rebuild isolation, latency. Free, local, sample data.
Needs the read-side DB (python scripts/build_serving_db.py); skipped without it.
"""
import hashlib
import json
import os
import sqlite3
import statistics
from contextlib import contextmanager
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import state  # noqa: E402

SERVING_DB = ROOT / "data/serving/serving_v1.sqlite"
pytestmark = pytest.mark.skipif(not SERVING_DB.exists(), reason="serving DB not built")
STATUSES = ("Draft", "With HR", "Changes requested", "Approved", "Sent to TA", "Posted internally", "Posted",
            "Filled internally")
# (from, to) -> {persona: note required}. API 1.2.0 moves, plus the 1.3.0 UI v2 moves (marked).
ALLOWED = {("Draft", "With HR"): {"hm": False},
           ("With HR", "Draft"): {"hr": True, "hm": False},            # 1.3.0: the HM may recall (no note)
           ("With HR", "Changes requested"): {"hr": True},              # 1.3.0
           ("Changes requested", "With HR"): {"hm": False},             # 1.3.0
           ("With HR", "Approved"): {"hr": False}, ("Approved", "Sent to TA"): {"hr": False},
           ("Sent to TA", "Posted"): {"ta": False},
           ("Approved", "Posted internally"): {"hr": False},            # 1.3.0
           ("Approved", "Posted"): {"hr": False},                       # 1.3.0
           ("Posted internally", "Posted"): {"hr": False},              # 1.3.0
           ("Posted internally", "Filled internally"): {"hr": False},   # 1.3.0
           ("Draft", "Filled internally"): {"hr": True}, ("With HR", "Filled internally"): {"hr": True},
           ("Approved", "Filled internally"): {"hr": True}}
PATH_TO = {"Draft": [], "With HR": [("With HR", "hm")], "Approved": [("With HR", "hm"), ("Approved", "hr")],
           "Changes requested": [("With HR", "hm"), ("Changes requested", "hr")],
           "Sent to TA": [("With HR", "hm"), ("Approved", "hr"), ("Sent to TA", "hr")],
           "Posted internally": [("With HR", "hm"), ("Approved", "hr"), ("Posted internally", "hr")],
           "Posted": [("With HR", "hm"), ("Approved", "hr"), ("Sent to TA", "hr"), ("Posted", "ta")],
           "Filled internally": [("Filled internally", "hr")]}
# person / recognition fields TA must never get ("name" is not here: items carry skill and task names)
RECOGNITION_KEYS = {"person_ref", "candidates", "candidate_label", "reasons", "recognitions", "people", "intro_id",
                    "consent", "metrics", "note", "by"}


# ---------------------------------------------------------------- fixtures
@pytest.fixture(scope="module")
def store(tmp_path_factory):
    import seed_sample_app
    p = tmp_path_factory.mktemp("app") / "app_state.sqlite"
    old = os.environ.get("APP_STATE_DB")
    os.environ["APP_STATE_DB"] = str(p)
    assert seed_sample_app.seed(p)["seeded"]
    yield p
    if old is None:
        os.environ.pop("APP_STATE_DB", None)
    else:
        os.environ["APP_STATE_DB"] = old


def login(user_id):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    assert c.post("/session", json={"user_id": user_id}).status_code == 200
    return c


@pytest.fixture(scope="module")
def who(store):
    return {"hm": login("u-hm"), "hr": login("u-hr"), "ta": login("u-ta"), "admin": login("u-admin")}


@pytest.fixture(scope="module")
def r():
    from app.main import repo
    return repo()


@contextmanager
def db(store):
    """Direct store access for test setup, on the backend under test (DB_BACKEND); commits on success."""
    c = state.connect(store)
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def db_errors():
    if state.backend() == "sqlite":
        return sqlite3.Error
    import psycopg
    return psycopg.Error


def dump(store) -> list:
    """Every row of every app table except schema_migrations, sorted (backend-neutral)."""
    with db(store) as c:
        if state.backend() == "sqlite":
            tabs = [r[0] for r in c.execute("select name from sqlite_master where type = 'table'")]
        else:
            tabs = [r[0] for r in c.execute("select tablename from pg_tables where schemaname = ?",
                                            (state.pg_schema(store),))]
        return [(t, sorted(repr(tuple(r)) for r in c.execute(f"select * from {t}")))
                for t in sorted(tabs) if t != "schema_migrations"]


def new_req(who, title="Data Engineer test", role="data-engineer", seniority="all"):
    res = who["hm"].post("/requisitions", json={"title": title, "role_id": role, "seniority": seniority})
    assert res.status_code == 201, res.text
    return res.json()["data"]


def valid_items(who, role="data-engineer", n_tasks=3):
    from app.main import repo
    rg = dict(zip(repo().roles().role_id, repo().roles().role_group))[role]
    st = repo().role_group_stats(rg, "all").sort_values(["share", "iwa_id"], ascending=[False, True])
    tasks = list(st.iwa_id.head(n_tasks))
    sec = who["hm"].post("/requirements/suggest", json={"role_id": role, "iwa_ids": tasks}).json()["data"]
    items = [{"kind": "task", "ref_id": t, "source": "posting_data"} for t in tasks]
    items += [{"kind": "skill", "ref_id": s["skill_id"], "source": "posting_data"} for s in sec["needed_for_tasks"][:4]]
    items += [{"kind": "skill", "ref_id": s["skill_id"], "source": "posting_data"} for s in sec["common_for_role"][:2]]
    return items, sec


def req_with_items(who):
    q = new_req(who)
    items, _ = valid_items(who)
    res = who["hm"].put(f"/requisitions/{q['req_id']}/items", json={"row_version": q["row_version"], "items": items})
    assert res.status_code == 200, res.text
    return res.json()["data"]


def move(who, role, q, to, note=None):
    cur = who["hr"].get(f"/requisitions/{q['req_id']}").json()["data"]
    return who[role].post(f"/requisitions/{q['req_id']}/transitions",
                          json={"to": to, "row_version": cur["row_version"], "note": note})


def walk(who, q, target):
    for to, role in PATH_TO[target]:
        res = move(who, role, q, to, note="sample note" if role == "hr" and to in ("Filled internally",
                                                                                     "Changes requested") else None)
        assert res.status_code == 200, res.text


def keys(x):
    if isinstance(x, dict):
        return set(x) | {k for v in x.values() for k in keys(v)}
    if isinstance(x, list):
        return {k for v in x for k in keys(v)}
    return set()


def people_names(store):
    with db(store) as c:
        return [x[0] for x in c.execute("select display_name from people")]


# ---------------------------------------------------------------- seeder
def test_seeder_is_deterministic_and_all_sample(tmp_path, r):
    import seed_sample_app
    a, b = tmp_path / "a.sqlite", tmp_path / "b.sqlite"
    seed_sample_app.seed(a, r), seed_sample_app.seed(b, r)
    assert seed_sample_app.seed(a, r)["seeded"] is False            # refuses a second seed
    assert dump(a) == dump(b)
    c = state.connect(a)
    for t in ("orgs", "users", "people", "recognition_events", "engagement_metrics"):
        assert {x[0] for x in c.execute(f"select distinct provenance from {t}")} == {"sample"}, t
    assert {x[0] for x in c.execute("select distinct provenance from requisitions")} == {"sample"}
    assert all(n.endswith("(sample)") for (n,) in c.execute("select display_name from people"))
    assert c.execute("select count(*) from recognition_events").fetchone()[0] == 300
    with pytest.raises(db_errors()):                                  # TODO(privacy-Q1): only sample people
        c.execute("insert into people values ('X', 'org-sample', 'Real Person', null, 'real')")
    c.rollback()
    c.close()


# ---------------------------------------------------------------- session
def test_session_required_and_forged_cookie_rejected(store):
    from fastapi.testclient import TestClient
    from app.main import app
    anon = TestClient(app)
    assert anon.get("/users/me").status_code == 401
    assert anon.get("/requisitions").status_code == 401
    anon.cookies.set("session", "u-hr.deadbeef")
    assert anon.get("/users/me").status_code == 401
    assert anon.post("/session", json={"user_id": "nobody"}).status_code == 422
    assert anon.get("/roles").status_code == 200                       # read side needs no session


def test_users_me_and_personas(who):
    me = who["hr"].get("/users/me").json()
    assert me["data"]["roles"] == ["hr"] and me["provenance"] == "sample"
    p = who["hm"].get("/personas").json()["data"]
    assert {x["role"] for x in p} == {"hiring_manager", "hr", "ta", "admin", "employee"}   # 1.3.0: + employee


# ---------------------------------------------------------------- drafts
def test_create_requisition_valid_and_pinned(who, r):
    q = new_req(who)
    assert q["status"] == "Draft" and q["row_version"] == 1
    assert q["items"] and {i["section"] for i in q["items"]} == {"company_standard"}     # v1.1.0: auto-added
    assert q["taxonomy_version"] == r.settings()["taxonomy_version"] and q["provenance"] == "user"


@pytest.mark.parametrize("body,code", [
    ({"title": "x", "role_id": "no-such-role"}, 422),
    ({"title": "x", "role_id": "data-engineer", "seniority": "Galactic"}, 422),
    ({"title": "", "role_id": "data-engineer"}, 422),
    ({"title": "   ", "role_id": "data-engineer"}, 422),
    ({"title": "a" * 201, "role_id": "data-engineer"}, 422),
    ({"title": "bad\x07title", "role_id": "data-engineer"}, 422),
    ({"role_id": "data-engineer"}, 422),
])
def test_create_requisition_validation(who, body, code):
    assert who["hm"].post("/requisitions", json=body).status_code == code


@pytest.mark.parametrize("role", ["hr", "ta", "admin"])
def test_only_hm_creates(who, role):
    assert who[role].post("/requisitions", json={"title": "x", "role_id": "data-engineer"}).status_code == 403


def test_items_valid_sections_and_row_version(who):
    q = req_with_items(who)
    assert q["row_version"] == 2
    secs = {i["section"] for i in q["items"] if i["kind"] == "skill"}
    assert secs <= {"needed_for_tasks", "common_for_role", "company_standard"} and "needed_for_tasks" in secs
    assert [i["position"] for i in q["items"]] == list(range(len(q["items"])))


def test_items_validation_errors(who, r):
    q = new_req(who)
    items, sec = valid_items(who)
    url, rv = f"/requisitions/{q['req_id']}/items", q["row_version"]
    put = lambda its, v=rv: who["hm"].put(url, json={"row_version": v, "items": its})  # noqa: E731
    shown = {s["skill_id"] for s in sec["needed_for_tasks"]} | {s["skill_id"] for s in sec["common_for_role"]}
    other = next(s for s in r.skills().index if s not in shown)
    assert put(items + [{"kind": "skill", "ref_id": other, "source": "posting_data"}]).status_code == 422
    assert put([{"kind": "skill", "ref_id": "SK_nope", "source": "added_by_user"}]).status_code == 422
    assert put([{"kind": "task", "ref_id": "9.Z.9", "source": "added_by_user"}]).status_code == 422
    assert put([{"kind": "skill", "ref_id": other, "source": "company_standard"}]).status_code == 422
    assert put([items[0], items[0]]).status_code == 422
    assert put([{"kind": "widget", "ref_id": other, "source": "added_by_user"}]).status_code == 422
    assert put([{"kind": "skill", "ref_id": other, "source": "added_by_user", "reason": "r" * 301}]).status_code == 422
    many = [{"kind": "skill", "ref_id": s, "source": "added_by_user"} for s in list(r.skills().index)[:51]]
    assert put(many).status_code == 422
    assert put(items, v=rv + 7).status_code == 409                    # stale row_version
    ok = put([{"kind": "skill", "ref_id": other, "source": "added_by_user"}])
    assert ok.status_code == 200 and ok.json()["data"]["items"][0]["section"] == "added_by_user"
    assert put(items).status_code == 409                              # rv is stale now


def test_patch_title_seniority_and_locks(who):
    q = new_req(who)
    url = f"/requisitions/{q['req_id']}"
    res = who["hm"].patch(url, json={"row_version": 1, "title": "Renamed", "seniority": "Entry level"})
    assert res.status_code == 200 and res.json()["data"]["title"] == "Renamed"
    assert who["hm"].patch(url, json={"row_version": 1, "title": "Again"}).status_code == 409
    assert who["hm"].patch(url, json={"row_version": 2, "seniority": "Galactic"}).status_code == 422
    assert who["hr"].patch(url, json={"row_version": 2, "title": "HR edit"}).status_code == 403
    q2 = req_with_items(who)
    assert who["hm"].patch(f"/requisitions/{q2['req_id']}",
                           json={"row_version": q2["row_version"], "seniority": "Entry level"}).status_code == 422


def test_items_locked_outside_draft(who):
    q = req_with_items(who)
    walk(who, q, "With HR")
    cur = who["hm"].get(f"/requisitions/{q['req_id']}").json()["data"]
    res = who["hm"].put(f"/requisitions/{q['req_id']}/items", json={"row_version": cur["row_version"], "items": []})
    assert res.status_code == 409
    assert who["hm"].patch(f"/requisitions/{q['req_id']}",
                           json={"row_version": cur["row_version"], "title": "x"}).status_code == 409


def test_pinned_version_not_loaded_is_refused(who, store):
    q = new_req(who)
    with db(store) as c:
        c.execute("update requisitions set taxonomy_version = 'v0' where req_id = ?", (q["req_id"],))
    res = who["hm"].put(f"/requisitions/{q['req_id']}/items", json={"row_version": 1, "items": []})
    assert res.status_code == 409 and "pinned" in res.text


def test_other_hm_and_other_org_cannot_see(who, store):
    q = new_req(who)
    with db(store) as c:
        c.execute("insert into orgs values ('org-2', 'Other (sample)', 'sample', '2026-12-05T00:00:00Z')")
        c.execute("insert into users values ('u-hm2', 'org-sample', 'HM Two (sample)', null, 'sample', '2026-12-05T00:00:00Z')")
        c.execute("insert into user_roles values ('u-hm2', 'hiring_manager')")
        c.execute("insert into users values ('u-hr2', 'org-2', 'HR Other Org (sample)', null, 'sample', '2026-12-05T00:00:00Z')")
        c.execute("insert into user_roles values ('u-hr2', 'hr')")
    hm2, hr2 = login("u-hm2"), login("u-hr2")
    assert hm2.get(f"/requisitions/{q['req_id']}").status_code == 404
    assert hr2.get(f"/requisitions/{q['req_id']}").status_code == 404     # P9 org isolation
    assert hr2.get("/requisitions").json()["data"] == []
    assert q["req_id"] not in {x["req_id"] for x in hm2.get("/requisitions").json()["data"]}


# ---------------------------------------------------------------- status transitions
@pytest.mark.parametrize("frm", STATUSES)
@pytest.mark.parametrize("to", STATUSES)
def test_transition_matrix(who, frm, to):
    q = new_req(who)
    walk(who, q, frm)
    rule = ALLOWED.get((frm, to))
    if rule is None:
        for role in ("hm", "hr", "ta"):
            res = move(who, role, q, to, note="n")
            assert res.status_code in (404, 409), (frm, to, role, res.status_code)   # 404: TA cannot see a Draft
        return
    for role in {"hm", "hr", "ta"} - set(rule):
        res = move(who, role, q, to, note="reason given")
        assert res.status_code in (403, 404), (frm, to, role, res.status_code)
    for i, (role, note_needed) in enumerate(sorted(rule.items())):    # every allowed persona, each on a fresh draft
        if i:
            q = new_req(who)
            walk(who, q, frm)
        if note_needed:
            assert move(who, role, q, to).status_code == 422             # note required
        res = move(who, role, q, to, note="reason given" if note_needed else None)
        assert res.status_code == 200 and res.json()["data"]["status"] == to, (frm, to, role, res.text)


def test_transition_stale_version_and_bad_status(who):
    q = new_req(who)
    url = f"/requisitions/{q['req_id']}/transitions"
    assert who["hm"].post(url, json={"to": "With HR", "row_version": 99}).status_code == 409
    assert who["hm"].post(url, json={"to": "Archived", "row_version": 1}).status_code == 422
    assert who["hm"].post(url, json={"to": "With HR", "row_version": 1, "note": "x" * 501}).status_code == 422


def test_history_append_only_and_ta_view(who):
    q = new_req(who)
    walk(who, q, "With HR")
    assert move(who, "hr", q, "Draft", note="please add the cloud tasks").status_code == 200
    walk(who, q, "Posted")
    h_hr = who["hr"].get(f"/requisitions/{q['req_id']}/history").json()["data"]
    assert [x["to"] for x in h_hr] == ["With HR", "Draft", "With HR", "Approved", "Sent to TA", "Posted"]
    assert h_hr[1]["note"] == "please add the cloud tasks" and h_hr[1]["by"] == "HR Partner (sample)"
    h_ta = who["ta"].get(f"/requisitions/{q['req_id']}/history").json()["data"]
    assert [x["to"] for x in h_ta] == ["Sent to TA", "Posted"]
    assert keys(h_ta) == {"from", "to", "at"}                           # TODO(privacy-Q9/Q10): no names, no notes
    for m in ("put", "patch", "delete"):
        assert getattr(who["hr"], m)(f"/requisitions/{q['req_id']}/history").status_code == 405


def test_ta_sees_only_sent_and_posted(who):
    q = new_req(who)
    assert who["ta"].get(f"/requisitions/{q['req_id']}").status_code == 404
    walk(who, q, "Approved")
    assert who["ta"].get(f"/requisitions/{q['req_id']}").status_code == 404
    assert move(who, "hr", q, "Sent to TA").status_code == 200
    assert who["ta"].get(f"/requisitions/{q['req_id']}").status_code == 200
    assert all(x["status"] in ("Sent to TA", "Posted") for x in who["ta"].get("/requisitions").json()["data"])


# ---------------------------------------------------------------- recognition, candidates (sample)
def test_recognition_summary_counts_only(who):
    q = req_with_items(who)
    j = who["hm"].get("/recognition/summary", params={"req": q["req_id"]}).json()
    assert j["provenance"] == "sample" and "sample" in j["data"]["label"]
    assert keys(j["data"]["items"]) == {"kind", "ref_id", "name", "recognitions", "people"}
    assert len(j["data"]["items"]) == len(q["items"])
    assert who["hr"].get("/recognition/summary", params={"req": q["req_id"]}).status_code == 200


def test_candidates_labels_stable_and_no_names_before_consent(who, store):
    q = req_with_items(who)
    a = who["hm"].get("/candidates", params={"req": q["req_id"]}).json()["data"]["candidates"]
    b = who["hm"].get("/candidates", params={"req": q["req_id"]}).json()["data"]["candidates"]
    assert a == b and [x["candidate_label"] for x in a] == ["Candidate A", "Candidate B", "Candidate C"]
    assert all(keys(x) == {"candidate_label", "reasons"} for x in a)
    assert all("%" not in r_ for x in a for r_ in x["reasons"])          # reasons, never percentages


def test_hr_sees_names_only_with_opt_in(who, store):
    q = req_with_items(who)
    who["hm"].get("/candidates", params={"req": q["req_id"]})
    with db(store) as c:
        labs = dict(c.execute("select label, person_ref from candidate_labels where req_id = ?", (q["req_id"],)))
        c.execute("update consent set withdrawn_at = '2026-12-05T00:00:00Z' where scope = 'recognition_visible_to_hr' and person_ref in "
                  "(select person_ref from candidate_labels where req_id = ?)", (q["req_id"],))
        c.execute("insert into consent values ('C-test', ?, 'recognition_visible_to_hr', null, '2026-12-05T00:00:00Z', null, 'sample_seed')",
                  (labs["Candidate B"],))
        name_b = c.execute("select display_name from people where person_ref = ?", (labs["Candidate B"],)).fetchone()[0]
    hr = who["hr"].get("/candidates", params={"req": q["req_id"]}).json()["data"]["candidates"]
    assert {x["candidate_label"]: x.get("name") for x in hr} == {"Candidate A": None, "Candidate B": name_b,
                                                                  "Candidate C": None}
    hm = who["hm"].get("/candidates", params={"req": q["req_id"]}).json()["data"]["candidates"]
    assert all("name" not in x for x in hm)                             # HR opt-in does not reveal names to the HM


# ---------------------------------------------------------------- intro requests and consent
def test_intro_flow_consent_reveals_then_withdraw_hides(who, store):
    q = req_with_items(who)
    who["hm"].get("/candidates", params={"req": q["req_id"]})
    res = who["hm"].post("/intro-requests", json={"req_id": q["req_id"], "candidate_label": "Candidate A"})
    assert res.status_code == 201 and res.json()["data"]["status"] == "requested" and "name" not in res.json()["data"]
    iid = res.json()["data"]["intro_id"]
    pend = who["admin"].get("/intro-requests/pending").json()["data"]
    me_ = next(x for x in pend if x["intro_id"] == iid)
    assert me_["simulated"] is True and "name" not in me_
    assert who["hm"].post(f"/intro-requests/{iid}/respond", json={"decision": "consent"}).status_code == 403
    assert who["admin"].post(f"/intro-requests/{iid}/respond", json={"decision": "consent"}).status_code == 200
    assert who["admin"].post(f"/intro-requests/{iid}/respond", json={"decision": "decline"}).status_code == 409
    with db(store) as c:
        pref, name = c.execute("select p.person_ref, p.display_name from intro_requests i join people p using "
                               "(person_ref) where intro_id = ?", (iid,)).fetchone()
    cand = who["hm"].get("/candidates", params={"req": q["req_id"]}).json()["data"]["candidates"]
    assert next(x for x in cand if x["candidate_label"] == "Candidate A")["name"] == name
    assert who["hm"].get("/intro-requests", params={"req": q["req_id"]}).json()["data"][0]["name"] == name
    # TODO(privacy-Q3): consent covers this requisition only
    q2 = req_with_items(who)
    c2 = who["hm"].get("/candidates", params={"req": q2["req_id"]}).json()["data"]["candidates"]
    assert all(x.get("name") != name for x in c2)
    # P4: withdrawal hides the name at once
    w = who["admin"].post("/consent/withdraw", json={"person_ref": pref, "scope": "name_visible_to_hm",
                                                     "req_id": q["req_id"]})
    assert w.status_code == 200
    cand = who["hm"].get("/candidates", params={"req": q["req_id"]}).json()["data"]["candidates"]
    assert all("name" not in x for x in cand)
    assert "name" not in who["hm"].get("/intro-requests", params={"req": q["req_id"]}).json()["data"][0]
    assert who["admin"].post("/consent/withdraw", json={"person_ref": pref, "scope": "name_visible_to_hm",
                                                        "req_id": q["req_id"]}).status_code == 404


def test_intro_validation_limits_and_roles(who, store):
    q = req_with_items(who)
    who["hm"].get("/candidates", params={"req": q["req_id"]})
    post = lambda c, lab: who[c].post("/intro-requests", json={"req_id": q["req_id"], "candidate_label": lab})  # noqa
    assert post("hm", "Candidate Z").status_code == 422                 # unknown label
    assert post("hm", "candidate a").status_code == 422                 # bad format
    assert post("hr", "Candidate A").status_code == 403
    assert post("ta", "Candidate A").status_code == 403
    assert post("hm", "Candidate A").status_code == 201
    assert post("hm", "Candidate A").status_code == 409                 # one open request per person
    assert post("hm", "Candidate B").status_code == 201
    assert post("hm", "Candidate C").status_code == 201
    with db(store) as c:                                                # a 4th person, to test the open limit
        p4 = c.execute("select person_ref from people where person_ref not in (select person_ref from candidate_labels "
                       "where req_id = ?) order by person_ref limit 1", (q["req_id"],)).fetchone()[0]
        c.execute("insert into candidate_labels values (?, 'Candidate D', ?, '2026-12-05T00:00:00Z')", (q["req_id"], p4))
    assert post("hm", "Candidate D").status_code == 409                 # TODO(privacy-Q7): max 3 open
    assert who["hr"].get("/intro-requests", params={"req": q["req_id"]}).status_code == 403   # Q7: HM only
    assert who["ta"].get("/intro-requests/pending").status_code == 403
    assert who["hm"].post("/consent/withdraw", json={"person_ref": "P-0001",
                                                     "scope": "recognition_visible_to_hr"}).status_code == 403


def test_intro_expiry_on_read_and_final_requisition(who, store):
    q = req_with_items(who)
    who["hm"].get("/candidates", params={"req": q["req_id"]})
    iid = who["hm"].post("/intro-requests", json={"req_id": q["req_id"], "candidate_label": "Candidate A"}
                         ).json()["data"]["intro_id"]
    with db(store) as c:
        c.execute("update intro_requests set expires_at = '2020-01-01T00:00:00Z' where intro_id = ?", (iid,))
    assert who["hm"].get("/intro-requests", params={"req": q["req_id"]}).json()["data"][0]["status"] == "expired"
    assert who["admin"].post(f"/intro-requests/{iid}/respond", json={"decision": "consent"}).status_code == 409
    assert who["hm"].post("/intro-requests", json={"req_id": q["req_id"], "candidate_label": "Candidate A"}
                          ).status_code == 201                          # a new request after expiry
    assert move(who, "hr", q, "Filled internally", note="internal move").status_code == 200
    assert who["hm"].post("/intro-requests", json={"req_id": q["req_id"], "candidate_label": "Candidate B"}
                          ).status_code == 409                          # final requisition


# ---------------------------------------------------------------- engagement (sample)
def test_engagement_sample_or_pending(who):
    j = who["hm"].get("/engagement", params={"req": "S-REQ-1"}).json()
    assert j["provenance"] == "sample" and "sample" in j["data"]["label"]
    assert set(j["data"]["metrics"]) == {"posting_views", "applications_started", "applications_submitted"}
    assert all(isinstance(v, list) and v for v in j["data"]["metrics"].values())
    q = new_req(who)
    p = who["hm"].get("/engagement", params={"req": q["req_id"]}).json()["data"]["metrics"]
    assert set(p.values()) == {"Pending"}


# ---------------------------------------------------------------- privacy
def test_ta_never_gets_recognition_candidate_intro_or_engagement(who, store):
    q = req_with_items(who)
    walk(who, q, "Posted")
    for url in ("/recognition/summary", "/candidates", "/intro-requests", "/engagement"):
        assert who["ta"].get(url, params={"req": q["req_id"]}).status_code == 403, url
        assert who["ta"].get(url, params={"req": "S-REQ-1"}).status_code == 403, url
    for url in ("/intro-requests/pending",):
        assert who["ta"].get(url).status_code == 403
    for url in (f"/requisitions/{q['req_id']}", "/requisitions", f"/requisitions/{q['req_id']}/history",
                "/requisitions/S-REQ-1"):
        j = who["ta"].get(url).json()
        assert not keys(j) & RECOGNITION_KEYS, (url, keys(j) & RECOGNITION_KEYS)
        text = json.dumps(j)
        assert "P-0" not in text and not [n for n in people_names(store) if n in text], url


def test_no_person_ref_or_unconsented_name_in_hm_hr_responses(who, store):
    q = req_with_items(who)
    rid = q["req_id"]
    names = people_names(store)
    with db(store) as c:
        hr_ok = {x[0] for x in c.execute("select p.display_name from consent k join people p using (person_ref) where "
                                         "k.scope = 'recognition_visible_to_hr' and k.withdrawn_at is null")}
    for role in ("hm", "hr"):
        for url, params in (("/candidates", {"req": rid}), ("/recognition/summary", {"req": rid}),
                            ("/engagement", {"req": rid}), (f"/requisitions/{rid}", None), ("/requisitions", None),
                            (f"/requisitions/{rid}/history", None)):
            text = json.dumps(who[role].get(url, params=params).json())
            assert "person_ref" not in text and "P-0" not in text, (role, url)
            leaked = [n for n in names if n in text and not (role == "hr" and n in hr_ok)]
            assert not leaked, (role, url, leaked)


# ---------------------------------------------------------------- rebuild isolation and latency
@pytest.mark.skipif(os.getenv("DB_BACKEND") == "supabase", reason="SQLite-file check: on supabase the app "
                    "state is a Postgres schema, never a file next to the serving DB")
def test_rebuilding_the_serving_db_does_not_touch_app_state(tmp_path, monkeypatch, store, r):
    import build_serving_db as B
    import data_paths as DP
    import seed_sample_app
    import task_taxonomy_slice as S
    why = DP.missing_reason(B.BATCH, *S.SKILL_INPUTS.values())          # the rebuild reads local posting data
    if why:
        pytest.skip(why)
    if state.backend() != "sqlite":
        pytest.skip("file-level check (two SQLite files side by side); on Postgres the app state is its own schema")
    assert "app_state" not in Path(B.__file__).read_text(encoding="utf-8").lower()
    assert state.DEFAULT_DB.parent != B.OUT.parent
    out = tmp_path / "serving" / "serving_v1.sqlite"
    neighbour = out.parent / "app_state.sqlite"                         # worst case: same folder as the read side
    out.parent.mkdir()
    seed_sample_app.seed(neighbour, r)
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (neighbour, store)}
    monkeypatch.setattr(B, "OUT", out)
    B.main()
    assert out.exists()
    assert {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (neighbour, store)} == before
    with sqlite3.connect(neighbour) as c:
        assert c.execute("select count(*) from people").fetchone()[0] == 30


@pytest.mark.xfail(os.getenv("DB_BACKEND") in ("supabase", "postgres"), strict=False,
                   reason="bar 300 ms kept; from a laptop each query is a network round trip to the hosted database "
                          "(supabase: Boston -> us-west-2, docs/supabase_load.md; postgres: Azure Canada Central). "
                          "The hosted bar is the live load test inside Azure (docs/demo_runbook.md section 6)")
def test_write_side_latency(who):
    q = req_with_items(who)
    rid = q["req_id"]
    calls = {"GET /requisitions": lambda: who["hm"].get("/requisitions"),
             "GET /requisitions/{id}": lambda: who["hm"].get(f"/requisitions/{rid}"),
             "GET /candidates": lambda: who["hm"].get("/candidates", params={"req": rid}),
             "GET /recognition/summary": lambda: who["hm"].get("/recognition/summary", params={"req": rid}),
             "GET /engagement": lambda: who["hm"].get("/engagement", params={"req": "S-REQ-1"}),
             "GET /requisitions/{id}/history": lambda: who["hr"].get(f"/requisitions/{rid}/history"),
             "PUT /requisitions/{id}/items": None}
    items, _ = valid_items(who)
    out = {}
    for name, f in calls.items():
        ts = []
        for _ in range(11):
            if f is None:
                cur = who["hm"].get(f"/requisitions/{rid}").json()["data"]["row_version"]
                t0 = time.perf_counter()
                res = who["hm"].put(f"/requisitions/{rid}/items", json={"row_version": cur, "items": items})
            else:
                t0 = time.perf_counter()
                res = f()
            ts.append((time.perf_counter() - t0) * 1000)
            assert res.status_code == 200, (name, res.text)
        out[name] = round(statistics.median(ts[1:]), 1)
    assert all(v < 300 for v in out.values()), out
    print("write-side latency (median ms):", out)


# ---------------------------------------------------------------- consent withdrawal (every view) and re-consent (Q3)
def name_seen(who, role, rid, name):
    """Every endpoint of this persona that could show a person's name, for one requisition."""
    urls = [("/candidates", {"req": rid}), ("/recognition/summary", {"req": rid}), (f"/requisitions/{rid}", None),
            ("/requisitions", None), (f"/requisitions/{rid}/history", None)]
    if role == "hm":
        urls.append(("/intro-requests", {"req": rid}))
    return {u for u, p in urls if name in json.dumps(who[role].get(u, params=p).json())}


def test_withdrawal_hides_the_name_everywhere_at_once_and_reconsent_is_per_requisition(who, store):
    q1, q2 = req_with_items(who), req_with_items(who)                 # same items -> same people ranked
    r1, r2 = q1["req_id"], q2["req_id"]
    who["hm"].get("/candidates", params={"req": r1}), who["hm"].get("/candidates", params={"req": r2})
    with db(store) as c:
        pref = c.execute("select person_ref from candidate_labels where req_id = ? and label = 'Candidate A'",
                         (r1,)).fetchone()[0]
        name = c.execute("select display_name from people where person_ref = ?", (pref,)).fetchone()[0]
        lab2 = c.execute("select label from candidate_labels where req_id = ? and person_ref = ?", (r2, pref)).fetchone()
        c.execute("update consent set withdrawn_at = '2026-12-05T00:00:00Z' where person_ref = ? and withdrawn_at is null", (pref,))
        c.execute("insert into consent values ('C-hr-optin', ?, 'recognition_visible_to_hr', null, '2026-12-05T00:00:00Z', null, 'person')",
                  (pref,))
    assert lab2 is not None, "the same person is a candidate on both requisitions"
    hm_req1 = {"/candidates", "/intro-requests"}

    def consent_on(rid, label):
        iid = who["hm"].post("/intro-requests", json={"req_id": rid, "candidate_label": label}).json()["data"]["intro_id"]
        assert who["admin"].post(f"/intro-requests/{iid}/respond", json={"decision": "consent"}).status_code == 200

    assert name_seen(who, "hm", r1, name) == set()                     # nothing before consent
    consent_on(r1, "Candidate A")
    assert name_seen(who, "hm", r1, name) == hm_req1
    assert name_seen(who, "hm", r2, name) == set()                     # Q3: consent covers requisition 1 only
    assert name_seen(who, "hr", r1, name) == {"/candidates"}           # HR: own opt-in (Q8), not the HM consent
    # HR opt-in withdrawn -> gone from HR views at once; HM consent untouched
    assert who["admin"].post("/consent/withdraw", json={"person_ref": pref,
                                                        "scope": "recognition_visible_to_hr"}).status_code == 200
    assert name_seen(who, "hr", r1, name) == set() and name_seen(who, "hr", r2, name) == set()
    assert name_seen(who, "hm", r1, name) == hm_req1
    # HM consent withdrawn -> gone from candidates and intro requests at once
    assert who["admin"].post("/consent/withdraw", json={"person_ref": pref, "scope": "name_visible_to_hm",
                                                        "req_id": r1}).status_code == 200
    assert name_seen(who, "hm", r1, name) == set()
    # re-consent: a new intro request on requisition 1 is allowed; it shows the name on requisition 1 only
    consent_on(r1, "Candidate A")
    assert name_seen(who, "hm", r1, name) == hm_req1 and name_seen(who, "hm", r2, name) == set()
    assert who["hm"].post("/intro-requests", json={"req_id": r1, "candidate_label": "Candidate A"}).status_code == 409
    consent_on(r2, lab2[0])                                            # requisition 2 needs its own consent
    assert name_seen(who, "hm", r2, name) == hm_req1
    assert name_seen(who, "hr", r2, name) == set()                     # HR opt-in still withdrawn


def test_requisition_list_is_one_query_whatever_the_row_count(store, monkeypatch):
    """GET /requisitions: the number of SQL statements does not grow with the rows (it was one lookup per row), and
    every persona sees the same list as the per-row rule (load_req) gives."""
    from fastapi import HTTPException
    from app import write
    seen = []
    real = state.connect

    class Counting:                                   # counts statements on either backend
        def __init__(self, c):
            self._c = c

        def execute(self, sql, *a):
            seen.append(sql)
            return self._c.execute(sql, *a)

        def __getattr__(self, k):
            return getattr(self._c, k)
    monkeypatch.setattr(write.state, "connect", lambda *a, **k: Counting(real(*a, **k)))
    who = {k: login(u) for k, u in (("hm", "u-hm"), ("hr", "u-hr"), ("ta", "u-ta"))}

    def statements(k):
        seen.clear()
        r = who[k].get("/requisitions")
        assert r.status_code == 200
        return len([s for s in seen if s.lstrip().lower().startswith("select")]), r.json()["data"]

    def new_draft():
        assert who["hm"].post("/requisitions", json={"title": "Query Count Check", "role_id": "data-scientist",
                                                     "seniority": "all"}).status_code == 201
    before = {k: statements(k)[0] for k in who}
    for _ in range(15):
        new_draft()
    after = {k: statements(k) for k in who}
    assert {k: v[0] for k, v in after.items()} == before, (before, after)
    monkeypatch.setattr(write.state, "connect", real)
    with db(store) as c:                                              # the same rows as the per-row visibility rule
        for k in who:
            ids = [x["req_id"] for x in c.execute("select req_id from requisitions order by created_at, req_id")]
            uid = {"hm": "u-hm", "hr": "u-hr", "ta": "u-ta"}[k]
            row = c.execute("select org_id from users where user_id = ?", (uid,)).fetchone()
            roles = {x[0] for x in c.execute("select role from user_roles where user_id = ?", (uid,))}
            usr = {"user_id": uid, "org_id": row["org_id"], "roles": roles}
            want = []
            for i in ids:
                try:
                    want.append(write.load_req(c, usr, i)["req_id"])
                except HTTPException:
                    pass
            assert [x["req_id"] for x in after[k][1]] == want, k
