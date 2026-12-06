"""API v1.1.0: reason text (fixed templates, no numbers) and the company standard section (auto-added, cannot be
removed, admin-only edits for new drafts only, precedence). Free, local, fictional sample data.
Needs the read-side DB (python scripts/build_serving_db.py); skipped without it.
"""
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import reasons  # noqa: E402

SERVING_DB = ROOT / "data/serving/serving_v1.sqlite"
needs_db = pytest.mark.skipif(not SERVING_DB.exists(), reason="serving DB not built")
NUMBER = re.compile(r"[0-9%]")
DEMO_ROLES = ("systems-network-admin", "paralegal-legal-assistant", "data-scientist")


def without_names(text: str, role_names) -> str:
    """The reason minus the names put into it (quoted task-group names, role names): an item's own name may contain
    digits, the template text may not."""
    t = re.sub("“[^”]*”", "", text)
    for n in role_names:
        t = t.replace(n, "")
    return t


def test_templates_have_no_numbers_or_percentages():
    for k, v in reasons.TEMPLATES.items():
        assert not NUMBER.search(v), k


def test_templates_follow_the_section():
    assert reasons.needed(["Resolve computer problems."]) == "Linked to your task group “Resolve computer problems”."
    assert reasons.needed(["Resolve computer problems.", "Set up networks."]) == \
        "Linked to your task groups “Resolve computer problems” and “Set up networks”."
    # the screen shows the section heading: no section-name prefix in any sentence
    for v in reasons.TEMPLATES.values():
        for prefix in ("Needed for your tasks", "Also common", "Company standard"):
            assert not v.startswith(prefix), v
    assert "paralegal / legal assistant" in reasons.common("paralegal / legal assistant")
    assert reasons.common("x") == "Often asked for in x job postings."
    assert reasons.company_standard() == "Your company asks for this skill in every requisition."
    assert reasons.added_by_user() == "Added by you."
    assert reasons.task_group("data scientist", True) != reasons.task_group("data scientist", False)


# ---------------------------------------------------------------- API (seeded store)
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


def client(user_id=None):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    if user_id:
        assert c.post("/session", json={"user_id": user_id}).status_code == 200
    return c


@pytest.fixture(scope="module")
def who(store):
    return {k: client(u) for k, u in (("hm", "u-hm"), ("hr", "u-hr"), ("ta", "u-ta"), ("admin", "u-admin"))}


@pytest.fixture(scope="module")
def role_names():
    from app.main import repo
    return sorted(repo().roles().role_group, key=len, reverse=True)


def role_page(c, role, n=3):
    g = c.get(f"/roles/{role}/tasks", params={"seniority": "all"}).json()["data"]["groups"]
    s = c.post("/requirements/suggest", json={"role_id": role, "iwa_ids": [x["iwa_id"] for x in g[:n]],
                                              "added_by_user": ["SKbef45157a4"]}).json()["data"]
    return g, s


@needs_db
def test_seeded_role_pages_and_drafts_have_reasons_without_numbers(who, role_names):
    seen = set()
    for role in DEMO_ROLES:
        g, s = role_page(who["hm"], role)
        for x in g:
            assert x["reason"] and not NUMBER.search(without_names(x["reason"], role_names)), x["reason"]
        for sec in ("needed_for_tasks", "common_for_role", "company_standard", "added_by_user"):
            for x in s[sec]:
                assert x["reason"] and not NUMBER.search(without_names(x["reason"], role_names)), (sec, x["reason"])
                seen.add(sec)
    assert seen == {"needed_for_tasks", "common_for_role", "company_standard", "added_by_user"}
    for rid in ("S-REQ-1", "S-REQ-2", "S-REQ-3"):
        items = who["hr"].get(f"/requisitions/{rid}").json()["data"]["items"]
        assert items and all(i["reason"] and not NUMBER.search(without_names(i["reason"], role_names))
                             for i in items), rid


EMPTY_GROUP = "4.A.4.b.6.d"   # sysadmin: "Advise others on the design or use of technologies." (no linked skill)


@needs_db
def test_empty_needed_section_has_a_fixed_reason_without_numbers(who):
    """v1.1.2: a chosen task group with no skill in "Needed for your tasks" gets the fixed sentence."""
    out = []
    for _ in range(2):
        d = who["hm"].post("/requirements/suggest", json={"role_id": "systems-network-admin", "seniority": "all",
                                                         "iwa_ids": [EMPTY_GROUP]}).json()["data"]
        out.append(d)
    d = out[0]
    assert d["needed_for_tasks"] == [] and d["common_for_role"]
    assert [(e["iwa_id"], e["reason"]) for e in d["needed_for_tasks_empty"]] == [(EMPTY_GROUP, reasons.needed_empty())]
    assert not NUMBER.search(reasons.needed_empty())
    assert out[0] == out[1]                                   # same request, same answer
    d = who["hm"].post("/requirements/suggest", json={"role_id": "systems-network-admin", "seniority": "all",
                                                      "iwa_ids": ["4.A.3.b.1.c", EMPTY_GROUP]}).json()["data"]
    assert d["needed_for_tasks"] and [e["iwa_id"] for e in d["needed_for_tasks_empty"]] == [EMPTY_GROUP]


@needs_db
def test_reason_wording_follows_the_section(who):
    from app.main import repo
    iw = repo().iwas().iwa
    g, s = role_page(who["hm"], "systems-network-admin")
    for x in s["needed_for_tasks"]:
        assert x["reason"].startswith("Linked to your task group") and \
            "“" + iw[x["iwa_id"]].rstrip(".") + "”" in x["reason"]
    assert all(x["reason"] == reasons.common("systems / network admin") for x in s["common_for_role"])
    assert all(x["reason"] == reasons.company_standard() for x in s["company_standard"])
    assert [x["reason"] for x in s["added_by_user"]] == ["Added by you."]


@needs_db
def test_same_items_give_the_same_reasons(who):
    g, s = role_page(who["hm"], "systems-network-admin")
    items = [{"kind": "task", "ref_id": x["iwa_id"], "source": "posting_data"} for x in g[:3]]
    items += [{"kind": "skill", "ref_id": x["skill_id"], "source": "posting_data"} for x in s["needed_for_tasks"][:3]]
    items += [{"kind": "skill", "ref_id": "SKbef45157a4", "source": "added_by_user", "reason": "team uses it"}]
    out = []
    for _ in range(2):
        q = who["hm"].post("/requisitions", json={"title": "Same", "role_id": "systems-network-admin"}).json()["data"]
        q = who["hm"].put(f"/requisitions/{q['req_id']}/items", json={"row_version": 1, "items": items}).json()["data"]
        out.append([(i["ref_id"], i["section"], i["reason"], i["user_note"]) for i in q["items"]])
    assert out[0] == out[1]
    assert ("SKbef45157a4", "added_by_user", "Added by you.", "team uses it") in out[0]   # user's text kept apart


@needs_db
def test_user_note_and_deprecated_reason_input_both_end_up_in_user_note(who):
    q = who["hm"].post("/requisitions", json={"title": "Note", "role_id": "data-scientist"}).json()["data"]
    url = f"/requisitions/{q['req_id']}/items"
    a, b = "SKbef45157a4", "SK5e2a42b0e3"
    res = who["hm"].put(url, json={"row_version": 1, "items": [
        {"kind": "skill", "ref_id": a, "source": "added_by_user", "user_note": "new form"},
        {"kind": "skill", "ref_id": b, "source": "added_by_user", "reason": "old form"}]})      # deprecated alias
    assert res.status_code == 200, res.text
    got = {i["ref_id"]: (i["reason"], i["user_note"]) for i in res.json()["data"]["items"]}
    assert got[a] == ("Added by you.", "new form") and got[b] == ("Added by you.", "old form")
    both = [{"kind": "skill", "ref_id": a, "source": "added_by_user", "user_note": "x", "reason": "x"}]
    assert who["hm"].put(url, json={"row_version": 2, "items": both}).status_code == 200      # same text: fine
    clash = [{"kind": "skill", "ref_id": a, "source": "added_by_user", "user_note": "x", "reason": "y"}]
    assert who["hm"].put(url, json={"row_version": 3, "items": clash}).status_code == 422
    long = [{"kind": "skill", "ref_id": a, "source": "added_by_user", "user_note": "n" * 301}]
    assert who["hm"].put(url, json={"row_version": 3, "items": long}).status_code == 422


# ---------------------------------------------------------------- company standard
def std_ids(c):
    return [x["skill_id"] for x in c.get("/org/standards").json()["data"]["skills"]]


@needs_db
def test_seeded_list_is_the_config_file_and_esco_mapped(who):
    import yaml
    cfg = yaml.safe_load((ROOT / "config/company_standards.yaml").read_text(encoding="utf-8"))
    d = who["hm"].get("/org/standards").json()["data"]
    assert [x["skill_id"] for x in d["skills"]] == [x["skill_id"] for x in cfg["skills"]]
    assert all("communicat" in x["name"] or "listening" in x["name"] for x in d["skills"])
    assert all(x["esco_id"] for x in d["skills"])


@needs_db
def test_auto_added_on_create(who):
    q = who["hm"].post("/requisitions", json={"title": "Std", "role_id": "data-scientist"}).json()["data"]
    assert [(i["ref_id"], i["source"], i["section"]) for i in q["items"]] == \
        [(s, "company_standard", "company_standard") for s in std_ids(who["hm"])]


@needs_db
def test_hm_cannot_remove_them(who):
    std = std_ids(who["hm"])
    q = who["hm"].post("/requisitions", json={"title": "Std", "role_id": "data-scientist"}).json()["data"]
    url = f"/requisitions/{q['req_id']}/items"
    res = who["hm"].put(url, json={"row_version": 1, "items": [
        {"kind": "skill", "ref_id": "SKbef45157a4", "source": "added_by_user"}]})
    assert res.status_code == 200
    got = res.json()["data"]["items"]
    assert [i["ref_id"] for i in got if i["section"] == "company_standard"] == std      # still there
    res = who["hm"].put(url, json={"row_version": 2, "items": []})
    assert [i["ref_id"] for i in res.json()["data"]["items"]] == std
    # a skill that is not on this draft's list cannot be sent as company_standard
    assert who["hm"].put(url, json={"row_version": 3, "items": [
        {"kind": "skill", "ref_id": "SKbef45157a4", "source": "company_standard"}]}).status_code == 422
    # seniority can still change: standard items do not count as items
    assert who["hm"].patch(f"/requisitions/{q['req_id']}", json={"row_version": 3, "seniority": "Entry level"}) \
        .status_code == 200


@needs_db
def test_only_admin_changes_the_list(who):
    std = std_ids(who["hm"])
    for k in ("hm", "hr", "ta"):
        assert who[k].put("/org/standards", json={"skill_ids": std[:1]}).status_code == 403
        assert who[k].get("/org/standards").status_code == 200
    assert client().get("/org/standards").status_code == 401
    assert who["admin"].put("/org/standards", json={"skill_ids": ["SK_nope"]}).status_code == 422
    assert who["admin"].put("/org/standards", json={"skill_ids": [std[0], std[0]]}).status_code == 422
    assert std_ids(who["hm"]) == std


@needs_db
def test_admin_edits_apply_to_new_drafts_only(who):
    std = std_ids(who["hm"])
    old = who["hm"].post("/requisitions", json={"title": "Old", "role_id": "data-scientist"}).json()["data"]
    try:
        assert who["admin"].put("/org/standards", json={"skill_ids": ["SKbef45157a4"]}).status_code == 200
        new = who["hm"].post("/requisitions", json={"title": "New", "role_id": "data-scientist"}).json()["data"]
        assert [i["ref_id"] for i in new["items"]] == ["SKbef45157a4"]
        again = who["hm"].get(f"/requisitions/{old['req_id']}").json()["data"]
        assert [i["ref_id"] for i in again["items"]] == std                               # unchanged
        # saving the old draft keeps its own list, not the new one
        res = who["hm"].put(f"/requisitions/{old['req_id']}/items", json={"row_version": 1, "items": []})
        assert [i["ref_id"] for i in res.json()["data"]["items"]] == std
        assert [i["ref_id"] for i in who["hr"].get("/requisitions/S-REQ-1").json()["data"]["items"]
                if i["section"] == "company_standard"] == std                             # seeded drafts too
    finally:
        assert who["admin"].put("/org/standards", json={"skill_ids": std}).status_code == 200


@needs_db
def test_precedence_company_standard_wins_no_duplicate(who):
    """Rule (guide section 4): a skill on the company standard list is shown only under company_standard; it is left
    out of needed_for_tasks and common_for_role, and a draft stores it once, in the company standard section."""
    std = std_ids(who["hm"])
    g, s = role_page(who["hm"], "systems-network-admin")
    x = s["needed_for_tasks"][0]["skill_id"]
    # real seeded data: "communication" is common for this role, so it shows only as a company standard
    assert "SK60c58ad2ef" in [y["skill_id"] for y in s["company_standard"]]
    assert "SK60c58ad2ef" not in [y["skill_id"] for y in s["common_for_role"] + s["needed_for_tasks"]]
    try:
        assert who["admin"].put("/org/standards", json={"skill_ids": std + [x]}).status_code == 200
        _, s2 = role_page(who["hm"], "systems-network-admin")
        assert x in [y["skill_id"] for y in s2["company_standard"]]
        assert x not in [y["skill_id"] for y in s2["needed_for_tasks"] + s2["common_for_role"]]
        q = who["hm"].post("/requisitions", json={"title": "Prec", "role_id": "systems-network-admin"}).json()["data"]
        items = [{"kind": "task", "ref_id": y["iwa_id"], "source": "posting_data"} for y in g[:3]]
        items += [{"kind": "skill", "ref_id": x, "source": "posting_data"}]               # sent as "needed"
        res = who["hm"].put(f"/requisitions/{q['req_id']}/items", json={"row_version": 1, "items": items})
        assert res.status_code == 200, res.text
        got = [(i["ref_id"], i["section"]) for i in res.json()["data"]["items"] if i["ref_id"] == x]
        assert got == [(x, "company_standard")]
    finally:
        assert who["admin"].put("/org/standards", json={"skill_ids": std}).status_code == 200
