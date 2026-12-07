"""1.3.0 employee persona (u-emp, migration 0007): read-only, posted roles only. Leak tests on every write-side
endpoint: the employee may list and read requisitions with a posted status and read /users/me; every other
signed-in endpoint answers 403 (candidates, recognition, drafts, history, details, items, moves, intros, consent,
engagement, company standards). Runs on both backends (DB_BACKEND). Free, local, sample data."""
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]

SERVING_DB = ROOT / "data/serving/serving_v1.sqlite"
pytestmark = pytest.mark.skipif(not SERVING_DB.exists(), reason="serving DB not built")
POSTED = {"Posted internally", "Posted"}
PUBLIC = {("GET", "/personas"), ("POST", "/session"), ("DELETE", "/session")}          # no sign-in needed
EMP_OK = {("GET", "/requisitions"), ("GET", "/requisitions/{req_id}"), ("GET", "/users/me")}


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    import seed_sample_app
    from fastapi.testclient import TestClient
    from app.main import app
    p = tmp_path_factory.mktemp("emp") / "app_state.sqlite"
    old = os.environ.get("APP_STATE_DB")
    os.environ["APP_STATE_DB"] = str(p)
    assert seed_sample_app.seed(p)["seeded"]
    cl = {}
    for k, uid in (("hm", "u-hm"), ("hr", "u-hr"), ("emp", "u-emp")):
        cl[k] = TestClient(app)
        assert cl[k].post("/session", json={"user_id": uid}).status_code == 200
    # one requisition in each employee-relevant state: posted internally, posted, and a draft
    reqs = {}
    for name, path in (("internal", ["With HR", "Approved", "Posted internally"]),
                       ("public", ["With HR", "Approved", "Posted"]), ("draft", [])):
        q = cl["hm"].post("/requisitions", json={"title": f"Emp {name}", "role_id": "data-engineer"}).json()["data"]
        tasks = cl["hm"].get("/roles/data-engineer/tasks", params={"seniority": "all"}).json()["data"]["groups"][:1]
        body = {"row_version": q["row_version"], "items": [
            {"kind": "task", "ref_id": tasks[0]["iwa_id"], "source": "posting_data"},
            {"kind": "skill", "ref_id": "SK4235227b51", "source": "added_by_user", "user_note": "HM private note"}]}
        assert cl["hm"].put(f"/requisitions/{q['req_id']}/items", json=body).status_code == 200
        for to in path:
            who = "hm" if to == "With HR" else "hr"
            v = cl["hr"].get(f"/requisitions/{q['req_id']}").json()["data"]["row_version"]
            assert cl[who].post(f"/requisitions/{q['req_id']}/transitions",
                                json={"to": to, "row_version": v}).status_code == 200, to
        reqs[name] = q["req_id"]
    yield app, cl, reqs
    if old is None:
        os.environ.pop("APP_STATE_DB", None)
    else:
        os.environ["APP_STATE_DB"] = old


def write_routes(app):
    """(method, path) of every endpoint of the write-side router (app/write.py)."""
    from app.write import router                           # read from the router: the app holds it as one entry
    return sorted((m, r.path) for r in router.routes for m in getattr(r, "methods", ()) if m not in ("HEAD", "OPTIONS"))


def test_router_has_the_expected_endpoints(env):
    app, _, _ = env
    routes = write_routes(app)
    assert len(routes) >= 22 and PUBLIC | EMP_OK <= set(routes)      # a new endpoint is covered by the next test


def test_employee_gets_403_everywhere_else(env):
    app, cl, reqs = env
    checked = 0
    for m, path in write_routes(app):
        if (m, path) in PUBLIC or (m, path) in EMP_OK:
            continue
        for rid in reqs.values():                          # posted ones too: history, recognition stay closed
            url = path.replace("{req_id}", rid).replace("{intro_id}", "intro-x")
            res = cl["emp"].request(m, url, params={"req": rid},
                                    json={"row_version": 1} if m in ("POST", "PUT", "PATCH") else None)
            assert res.status_code == 403, (m, url, res.status_code, res.text[:200])
            assert "data" not in res.json()
            checked += 1
    assert checked == (len(write_routes(app)) - len(PUBLIC | EMP_OK)) * len(reqs) >= 16 * 3


def test_employee_lists_and_reads_only_posted_roles(env):
    _, cl, reqs = env
    lst = cl["emp"].get("/requisitions").json()["data"]
    assert lst and {x["status"] for x in lst} <= POSTED
    ids = {x["req_id"] for x in lst}
    assert reqs["internal"] in ids and reqs["public"] in ids and reqs["draft"] not in ids
    for k in ("internal", "public"):
        d = cl["emp"].get(f"/requisitions/{reqs[k]}").json()["data"]
        assert d["status"] in POSTED and d["owned_by_me"] is False
        assert all(i["user_note"] is None for i in d["items"])          # the HM's own words never reach employees
    assert cl["emp"].get(f"/requisitions/{reqs['draft']}").status_code == 404   # existence not revealed
    hr_all = cl["hr"].get("/requisitions").json()["data"]
    hidden = [x["req_id"] for x in hr_all if x["status"] not in POSTED]
    assert hidden and not set(hidden) & ids                               # seeded Draft / With HR stay hidden


def test_employee_me_and_no_leaks_in_text(env):
    _, cl, reqs = env
    me = cl["emp"].get("/users/me").json()["data"]
    assert me["roles"] == ["employee"]
    blob = cl["emp"].get("/requisitions").text + cl["emp"].get(f"/requisitions/{reqs['internal']}").text
    assert "HM private note" not in blob
    assert not re.search(r"person_ref|recognition|consent", blob)


def test_employee_cannot_move_or_edit_posted_roles(env):
    _, cl, reqs = env
    rid = reqs["internal"]
    v = cl["hr"].get(f"/requisitions/{rid}").json()["data"]["row_version"]
    assert cl["emp"].post(f"/requisitions/{rid}/transitions", json={"to": "Filled internally", "row_version": v}
                          ).status_code == 403
    assert cl["emp"].patch(f"/requisitions/{rid}/details", json={"row_version": v, "route": "Internal"}
                           ).status_code == 403
    assert cl["hr"].get(f"/requisitions/{rid}").json()["data"]["status"] == "Posted internally"
