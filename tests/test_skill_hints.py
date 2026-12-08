"""Skill hints (API 1.3.1): short_description / description_source on skill items, from config/skill_glossary.yaml.
- every skill on the demo role pages (all task groups ticked) has a hint, or is listed in MISSING_HINTS;
- no hint is longer than 15 words; ESCO entries match the skill's own ESCO link; the taxonomy name is not changed;
- the tooltip markup is keyboard-reachable (tabindex + :focus rule). The browser check is in scripts/ui_e2e.py.
SQLite only, free, no LLM calls."""
import re
import sqlite3
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import hints  # noqa: E402

SERVING_DB = ROOT / "data/serving/serving_v1.sqlite"
pytestmark = pytest.mark.skipif(not SERVING_DB.exists(), reason="serving DB not built")
DEMO_ROLES = ["systems-network-admin", "paralegal-legal-assistant", "data-scientist", "data-engineer"]
MISSING_HINTS: set[str] = set()      # skill_ids on demo pages with no hint yet (none today); never invent one
SECTIONS = ("needed_for_tasks", "common_for_role", "company_standard")


def glossary():
    return yaml.safe_load((ROOT / "config/skill_glossary.yaml").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def demo_items():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    items = {}
    for role in DEMO_ROLES:
        groups = c.get(f"/roles/{role}/tasks", params={"seniority": "all"}).json()["data"]["groups"]
        res = c.post("/requirements/suggest", json={"role_id": role, "iwa_ids": [g["iwa_id"] for g in groups]})
        assert res.status_code == 200, res.text
        for sec in SECTIONS:
            for x in res.json()["data"][sec]:
                items[x["skill_id"]] = x
    assert len(items) > 100
    return items


def test_every_demo_role_skill_has_a_hint_or_is_listed_missing(demo_items):
    no_hint = {k for k, x in demo_items.items() if not x["short_description"]}
    assert no_hint == MISSING_HINTS, f"skills without a hint, not listed: {sorted(no_hint - MISSING_HINTS)}"
    for x in demo_items.values():
        assert x["description_source"] in (("esco", "glossary") if x["short_description"] else (None,))


def test_no_hint_is_longer_than_the_limit(demo_items):
    g = glossary()
    assert g["max_words"] == hints.MAX_WORDS == 15
    for e in g["skills"]:
        assert len(hints.short_text(e).split()) <= hints.MAX_WORDS, e["id"]
    for x in demo_items.values():
        if x["short_description"]:
            assert len(x["short_description"].split()) <= hints.MAX_WORDS, x["skill_id"]


def test_glossary_entries_are_honest():
    con = sqlite3.connect(SERVING_DB)
    rows = dict((k, (n, u)) for k, n, u in con.execute("select skill_id, skill_name, esco_id from skills"))
    seen = set()
    for e in glossary()["skills"]:
        assert e["id"] not in seen and e["id"] in rows, e["id"]
        seen.add(e["id"])
        assert e["name"] == rows[e["id"]][0], "the glossary must not rename the taxonomy skill"
        assert e["status"] in ("needs review", "approved")
        assert e["source"] in ("esco", "glossary")
        if e["source"] == "esco":     # only where the skill really maps to that ESCO concept, with its full text
            assert e["esco_uri"] == rows[e["id"]][1] and e["description"]
        if e.get("display_name"):
            assert e.get("display_name_reason")


def test_why_has_the_full_description():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    esco = c.get("/skills/SK5363682657/why").json()["data"]           # active listening -> ESCO "listen actively"
    assert esco["description_source"] == "esco" and esco["description"].startswith("Give attention")
    dbt = c.get("/skills/SK2a07432b1b/why").json()["data"]
    assert dbt["short_description"] == "dbt (data build tool): transforms data in a warehouse using SQL"
    assert dbt["description_source"] == "glossary" and dbt["name"] == "DBT"   # taxonomy name unchanged


def test_unknown_skill_gets_no_hint():
    assert hints.hint("SK-not-there") == {"short_description": None, "description_source": None}
    assert hints.full_description("SK-not-there") is None


def test_tooltip_markup_is_keyboard_reachable():
    js = (ROOT / "ui/js/req.js").read_text(encoding="utf-8")
    css = (ROOT / "ui/css/theme.css").read_text(encoding="utf-8")
    assert 'tabindex="0"' in js and 'role="tooltip"' in js and "aria-describedby" in js
    assert re.search(r"\.has-hint:focus \+ \.hint-pop", css) and re.search(r"\.has-hint:hover \+ \.hint-pop", css)
    assert "tip-open" in js and "'Escape'" in js          # tap toggles; Escape closes
