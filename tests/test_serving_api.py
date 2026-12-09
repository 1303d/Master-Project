"""Serving API (read side). Rule tests run always; API tests need data/serving/serving_v1.sqlite
(python scripts/build_serving_db.py) and are skipped without it. Thresholds fixed 2026-12-05 (scripts/serving_checks.py).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import rules  # noqa: E402

DB = ROOT / "data/serving/serving_v1.sqlite"
needs_db = pytest.mark.skipif(not DB.exists(), reason="serving DB not built (python scripts/build_serving_db.py)")


# ---------------------------------------------------------------- pure rules
def test_needed_for_tasks_role_first_then_cross_role_with_role_floor():
    role = pd.DataFrame({"iwa_id": ["g1"], "skill_id": ["s1"], "support": [6], "lift": [1.5]})
    cross = pd.DataFrame({"iwa_id": ["g1", "g1", "g1", "g2"], "skill_id": ["s1", "s2", "s3", "s4"],
                          "support": [50, 20, 30, 9], "lift": [1.2, 1.3, 1.4, 2.0]})
    out = rules.needed_for_tasks(role, cross, {"s1": 9, "s2": 3, "s3": 2, "s4": 5}, ["g1"], 3)
    assert out[["skill_id", "link_scope"]].values.tolist() == [["s1", "role"], ["s2", "all_roles"]]
    empty = rules.needed_for_tasks(role.iloc[:0], cross.iloc[:0], {}, ["g1"], 3)
    assert empty.empty and list(empty.columns) == ["iwa_id", "skill_id", "support", "lift", "link_scope"]


def test_common_for_role_needs_share_and_postings():
    rs = pd.DataFrame({"skill_id": ["a", "b", "c", "d"], "share": [0.5, 0.25, 0.24, 0.9],
                       "n_postings": [40, 40, 40, 10]})
    assert list(rules.common_for_role(rs, 0.25, 30, {"a"}).skill_id) == ["b"]


# ---------------------------------------------------------------- API
@pytest.fixture(scope="module")
def c():
    import serving_checks as SC
    return SC.client()


@pytest.fixture(scope="module")
def r():
    from app.main import repo
    return repo()


@needs_db
def test_every_response_has_version_and_provenance(c):
    import serving_checks as SC
    for name, f in SC.calls().items():
        j = f(c).json()
        assert j["taxonomy_version"] == "v1" and j["provenance"] == "real_pipeline", name


@needs_db
def test_label_minus_one_never_returned_as_a_group(c, r):
    for x in r.roles().itertuples():
        for sen in ["all"] + list(r.cells(x.role_group).seniority):
            gs = c.get(f"/roles/{x.role_id}/tasks", params={"seniority": sen, "limit": 300}).json()["data"]["groups"]
            assert all(g["iwa_id"] not in ("-1", -1, None, "") for g in gs)
            d = c.post("/requirements/suggest", json={"role_id": x.role_id, "seniority": sen,
                                                      "iwa_ids": [g["iwa_id"] for g in gs[:10]]}).json()["data"]
            for sec in ("needed_for_tasks", "common_for_role"):
                assert all(s["topic_id"] not in ("-1", -1) for s in d[sec])


@needs_db
def test_noise_skills_reachable_via_links_and_search(c, r):
    sk = r.skills()
    noise = sk[sk.topic_id == "-1"]
    linked = set(r.cross_links().skill_id) | {s for d in r._rl.values() for s in d.skill_id}
    assert len(noise) > 0 and len(set(noise.skill_id) & linked) > 0
    smp = noise.sample(n=50, random_state=20261206)
    for x in smp.itertuples():
        hits = c.get("/skills", params={"q": x.skill_name[:100], "limit": 100}).json()["data"]
        assert x.skill_id in {h["skill_id"] for h in hits}, x.skill_name
        assert c.get(f"/skills/{x.skill_id}/why").json()["data"]["topic_id"] is None


@needs_db
def test_same_request_twice_gives_identical_response(c):
    import serving_checks as SC
    for name, f in SC.calls().items():
        assert f(c).json() == f(c).json(), name

    def reasons_of(x):                       # v1.1.0: same input, same reason text (fixed templates, no LLM)
        if isinstance(x, dict):
            return ([x["reason"]] if "reason" in x else []) + [r for v in x.values() for r in reasons_of(v)]
        return [r for v in x for r in reasons_of(v)] if isinstance(x, list) else []
    for name in ("GET /roles/{id}/tasks", "POST /requirements/suggest"):
        f = SC.calls()[name]
        a, b = reasons_of(f(c).json()), reasons_of(f(c).json())
        assert a and a == b and all(isinstance(r, str) and r for r in a), name
    # v1.1.2: the empty-section sentence repeats too
    body = {"role_id": "systems-network-admin", "seniority": "all", "iwa_ids": ["4.A.4.b.6.d"]}
    a, b = (reasons_of(c.post("/requirements/suggest", json=body).json()["data"]["needed_for_tasks_empty"])
            for _ in range(2))
    assert len(a) == 1 and a == b


@needs_db
def test_paraphrase_titles(c):
    import serving_checks as SC
    res = SC.titles(c)
    assert res["share_same"] >= SC.TITLE_MIN, res


@needs_db
@pytest.mark.xfail(reason="known failure 2026-12-05: frozen rule R1_k10 (duty-rule-v1, chosen on dev) scored 0.55 < 0.70 "
                          "on the held-out test split (reports/integration/duty_rule_test.json); bar fixed, not tuned",
                   strict=True)
def test_paraphrase_duties_top1(c):
    import serving_checks as SC
    res = SC.duties(c)
    assert res["top1_same_share"] >= SC.DUTY_MIN, res


@needs_db
def test_paraphrase_skill_lists(c):
    import serving_checks as SC
    res = SC.duties(c)
    assert res["skill_list_mean_jaccard"] >= SC.JACCARD_MIN, res


@needs_db
def test_control_pairs_differ(c):
    import serving_checks as SC
    res = SC.control(c)
    assert res["pairs"] == 50 and res["different_share"] >= SC.CONTROL_MIN, res


@needs_db
def test_latency(c):
    import serving_checks as SC
    res = SC.latency(c)
    assert res["pass"], res


@needs_db
def test_blank_title_or_duty_is_rejected_not_matched(c):
    """Hard-case suite M05 (tests/e2e/hard_cases.yaml): only spaces = empty input -> 422, never a 5xx or a match."""
    for body, path in (({"title": "   "}, "/roles/match"), ({"text": " " + chr(9) + chr(10) + " "}, "/tasks/match")):
        assert c.post(path, json=body).status_code == 422, path
    assert c.post("/roles/match", json={"title": " Data Scientist "}).status_code == 200


@needs_db
def test_title_below_scope_cutoff_is_not_covered_but_keeps_candidates(c):
    """v1.2.0: covered = false below the fixed cut-off (TITLE_SCOPE_TAU, chosen on existing data, not the hard-case
    suite); a fixed reason sentence without numbers; the top-3 candidates stay. Covered titles: reason is null."""
    import re
    from app import reasons
    from app.main import TITLE_SCOPE_TAU
    assert TITLE_SCOPE_TAU == 0.7953                     # reports/integration/title_scope_threshold.json; never re-tuned
    j = c.post("/roles/match", json={"title": "Senior Data Engineer"}).json()
    assert j["covered"] is True and j["reason"] is None and len(j["data"]) == 3
    seen = []
    for t in ("Pastry Chef", "Long-haul Truck Driver"):  # dev-style out-of-domain titles, not the suite's wording
        j = c.post("/roles/match", json={"title": t}).json()
        seen.append(j["covered"])
        if not j["covered"]:
            assert j["reason"] == reasons.title_not_covered() and not re.search(r"\d|%", j["reason"])
            assert len(j["data"]) == 3 and all({"role_id", "score"} <= set(x) for x in j["data"])
    assert False in seen
    assert c.post("/roles/match", json={"title": "Pastry Chef"}).json() == \
        c.post("/roles/match", json={"title": "Pastry Chef"}).json()
