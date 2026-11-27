"""Offline tests for src/task_extraction.py (evidence location, gates, statuses) and pilot selection."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import task_extraction as TE  # noqa: E402

TEXT = ("Responsibilities:\n- Build and maintain ETL pipelines in Airflow.\n- Draft discovery responses.\n"
        "- Partner with product managers to define KPIs.\n- Build and maintain ETL pipelines in Airflow.\n"
        "Requirements: 5+ years of experience with Python. We’re an equal opportunity employer.")


# ---------------------------------------------------------------- location
def test_exact_with_offsets():
    loc = TE.locate_evidence(TEXT, "Draft discovery responses")
    assert loc["match_type"] == "exact" and TEXT[loc["start"]:loc["end"]] == "Draft discovery responses"
    assert loc["n_occurrences"] == 1


def test_ambiguous_location_keeps_all_starts():
    loc = TE.locate_evidence(TEXT, "Build and maintain ETL pipelines in Airflow")
    assert loc["match_type"] == "exact" and loc["n_occurrences"] == 2 and len(loc["all_starts"]) == 2


def test_case_insensitive_and_normalized_map_back_to_original():
    loc = TE.locate_evidence(TEXT, "draft DISCOVERY responses")
    assert loc["match_type"] == "case_insensitive" and TEXT[loc["start"]:loc["end"]] == "Draft discovery responses"
    loc = TE.locate_evidence(TEXT, "We're an equal   opportunity employer")  # straight quote + extra spaces
    assert loc["match_type"] == "normalized"
    assert TEXT[loc["start"]:loc["end"]] == "We’re an equal opportunity employer"


def test_fuzzy_and_none():
    loc = TE.locate_evidence(TEXT, "Partner with product manager to define KPIs")
    assert loc["match_type"] == "fuzzy" and loc["fuzzy_ratio"] >= TE.FUZZY_MIN
    assert TE.locate_evidence(TEXT, "Manage the Kubernetes clusters")["match_type"] == "none"
    assert TE.locate_evidence(TEXT, "")["match_type"] == "none"


# ---------------------------------------------------------------- gate
def item(task, ev, sec="duties"):
    return {"task": task, "evidence": ev, "section": sec}


def test_gate_statuses_and_ids():
    ans = {"tasks": [
        item("Draft discovery responses", "Draft discovery responses"),                 # accepted
        item("Build ETL pipelines in Airflow", "Build and maintain ETL pipelines in Airflow"),  # ambiguous -> review
        item("Manage Kubernetes clusters", "Manage the Kubernetes clusters"),           # evidence not found
        item("Negotiate vendor contracts", "Draft discovery responses"),                # unsupported
        item("draft discovery responses.", "Draft discovery responses"),                # duplicate
        item("Experience with Python", "5+ years of experience with Python", "requirements"),  # qualification-like
        {"task": "x", "evidence": 3, "section": "duties"},                              # schema
        item("Define KPIs", "define KPIs", "made_up_section"),                           # schema (section)
    ]}
    rows = TE.gate("li_1", TEXT, ans)
    st = [r["status"] for r in rows]
    assert st == ["accepted", "review", "rejected_evidence_not_found", "rejected_unsupported", "rejected_duplicate",
                  "review", "rejected_schema", "rejected_schema"]
    assert [r["task_statement_id"] for r in rows][:2] == ["li_1:task:1", "li_1:task:2"]
    assert all(r["task_category_id"] == "" for r in rows)          # category id is a separate, empty column
    assert "ambiguous_location" in rows[1]["flags"]
    assert "reads_like_qualification" in rows[5]["flags"]
    r0 = rows[0]
    assert TEXT[r0["evidence_start"]:r0["evidence_end"]] == r0["evidence_text"]
    assert set(TE.ROW_COLUMNS) <= set(rows[0])


def test_gate_keeps_every_item_and_empty_answer():
    assert TE.gate("li_2", TEXT, {"tasks": []}) == []
    assert len(TE.gate("li_2", TEXT, {"tasks": [item("a", "b")] * 5})) == 5


def test_support_overlap_handles_word_forms():
    assert TE.support_overlap("Provision infrastructure", "provisioning infrastructure with Terraform") == 1.0
    assert TE.support_overlap("Develop dashboards", "development of dashboards") == 1.0
    assert TE.support_overlap("Negotiate contracts", "Draft discovery responses") == 0.0


def test_schema_problem():
    assert TE.schema_problem({"tasks": []}) is None
    assert TE.schema_problem({"items": []}) and TE.schema_problem([])


# ---------------------------------------------------------------- pilot selection
def test_select_pilot_deterministic_and_spread():
    import extract_tasks as ET
    rows = []
    for sec, groups in {"AI/Data": ["a", "b", "c"], "IT": ["d", "e"], "Legal": ["f", "g", "h", "i"]}.items():
        for g in groups:
            rows += [{"posting_id": f"li_{sec[:2]}{g}{k}", "sector": sec, "role_group": g} for k in range(8)]
    df = pd.DataFrame(rows)
    a, b = ET.select_pilot(df), ET.select_pilot(df.sample(frac=1, random_state=1))
    assert list(a.posting_id) == list(b.posting_id)
    assert a.sector.value_counts().to_dict() == {"AI/Data": 10, "IT": 10, "Legal": 10}
    legal = a[a.sector == "Legal"].role_group.value_counts()
    assert legal.max() - legal.min() <= 1                                   # round robin over role groups
