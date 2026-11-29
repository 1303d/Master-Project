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
def item(task, ev, sec="duties", resp="perform"):
    return {"task": task, "evidence": ev, "section": sec, "responsibility": resp}


def test_gate_statuses_and_ids():
    ans = {"tasks": [
        item("Draft discovery responses", "Draft discovery responses"),                 # accepted
        item("Build ETL pipelines in Airflow", "Build and maintain ETL pipelines in Airflow"),  # ambiguous -> review
        item("Manage Kubernetes clusters", "Manage the Kubernetes clusters"),           # evidence not found
        item("Negotiate vendor contracts", "Draft discovery responses"),                # low support -> review (v2)
        item("draft discovery responses.", "Draft discovery responses"),                # duplicate of row 1
        item("Experience with Python", "5+ years of experience with Python", "requirements"),  # qualification-like
        {"task": "x", "evidence": 3, "section": "duties", "responsibility": "perform"},  # schema
        item("Define KPIs", "define KPIs", "made_up_section"),                           # schema (section)
        item("Define KPIs", "define KPIs", "duties", "boss"),                            # schema (responsibility)
        {"task": "Define KPIs", "evidence": "define KPIs", "section": "duties"},          # schema (v2 needs it)
    ]}
    rows = TE.gate("li_1", TEXT, ans)
    st = [r["status"] for r in rows]
    assert st == ["accepted", "review", "rejected_evidence_not_found", "review", "rejected_duplicate",
                  "review", "rejected_schema", "rejected_schema", "rejected_schema", "rejected_schema"]
    assert set(st) <= set(TE.STATUSES)
    assert [r["task_statement_id"] for r in rows][:2] == ["li_1:task:1", "li_1:task:2"]
    assert all(r["task_category_id"] == "" for r in rows)          # category id is a separate, empty column
    assert all(r["prompt_version"] == "task_extraction_v2" for r in rows)
    assert "ambiguous_location" in rows[1]["flags"]
    assert "low_support" in rows[3]["flags"]
    assert rows[4]["duplicate_of"] == "li_1:task:1"
    assert "reads_like_qualification" in rows[5]["flags"]
    r0 = rows[0]
    assert TEXT[r0["evidence_start"]:r0["evidence_end"]] == r0["evidence_text"]
    assert set(TE.ROW_COLUMNS) <= set(rows[0]) and set(TE.ROW_COLUMNS) <= set(rows[6])


def test_low_support_goes_to_review_not_rejected():
    rows = TE.gate("li_1", TEXT, {"tasks": [item("Negotiate vendor contracts", "Draft discovery responses")]})
    assert rows[0]["status"] == "review" and "low_support" in rows[0]["flags"]
    assert "rejected_unsupported" in TE.LEGACY_STATUSES and "rejected_unsupported" in TE.ALL_STATUSES


def test_non_exact_evidence_is_flagged_for_review():
    for ev, mt in [("draft DISCOVERY responses", "case_insensitive"),
                   ("We're an equal   opportunity employer", "normalized"),
                   ("Partner with product manager to define KPIs", "fuzzy")]:
        r = TE.gate("li_1", TEXT, {"tasks": [item("Draft discovery responses" if mt == "case_insensitive" else
                                                  "Define KPIs with product managers", ev)]})[0]
        assert r["evidence_match_type"] == mt and "evidence_not_exact" in r["flags"] and r["status"] == "review", mt
    r = TE.gate("li_1", TEXT, {"tasks": [item("Draft discovery responses", "Draft discovery responses")]})[0]
    assert "evidence_not_exact" not in r["flags"] and r["status"] == "accepted"


def test_rejected_first_copy_does_not_shadow_a_good_duplicate():
    t = "You will draft memos. Review contracts."
    rows = TE.gate("li_9", t, {"tasks": [item("Draft memos", "Manage Kubernetes"),    # evidence not found
                                         item("Draft memos", "draft memos"),          # kept
                                         item("draft memos", "draft memos")]})        # duplicate of the kept one
    assert [r["status"] for r in rows] == ["rejected_evidence_not_found", "accepted", "rejected_duplicate"]
    assert rows[2]["duplicate_of"] == "li_9:task:2" and rows[0]["duplicate_of"] == ""


def test_assist_wording_and_responsibility_are_review_heuristics():
    t = "You will assist attorneys with trial preparation. Help maintain case files. Lead a team of 3 analysts."
    rows = TE.gate("li_7", t, {"tasks": [
        item("Assist attorneys with trial preparation", "assist attorneys with trial preparation", resp="assist"),
        item("Help maintain case files", "Help maintain case files", resp="assist"),
        item("Maintain case files", "Help maintain case files", resp="perform"),        # wording + level dropped
        item("Lead a team of 3 analysts", "Lead a team of 3 analysts", resp="lead"),
        item("Prepare trial binders", "assist attorneys with trial preparation", resp="lead"),
    ]})
    st = {r["task"]: (r["status"], r["flags"]) for r in rows}
    assert st["Assist attorneys with trial preparation"][0] == "accepted"
    assert st["Help maintain case files"][0] == "accepted"
    assert st["Lead a team of 3 analysts"][0] == "accepted"
    s, f = st["Maintain case files"]
    assert s == "review" and "assist_wording_dropped" in f and "responsibility_mismatch" in f
    s, f = st["Prepare trial binders"]
    assert s == "review" and "lead_not_in_evidence" in f       # 'lead' must be stated in the evidence


def test_word_forms_of_assist_count_as_kept():
    assert TE.responsibility_flags("Help maintain files", "helping maintain files", "assist") == []
    assert TE.responsibility_flags("Provide Tier 2 support", "Provide Tier 2 support", "perform") == []


def test_v1_answers_still_gate_without_responsibility():
    rows = TE.gate("li_1", TEXT, {"tasks": [{"task": "Draft discovery responses", "evidence":
                                             "Draft discovery responses", "section": "duties"}]},
                   prompt_version=TE.PROMPT_VERSION_V1)
    assert rows[0]["status"] == "accepted" and rows[0]["responsibility"] == ""
    assert rows[0]["prompt_version"] == "task_extraction_v1"
    assert "responsibility" not in TE.SCHEMA_V1["properties"]["tasks"]["items"]["properties"]


def test_long_tasks_allowed_but_flagged_past_limit():
    t = "Configure and document firewall rules in Palo Alto Panorama for the three regional data centers today."
    ok = " ".join(["Configure"] + ["rules"] * (TE.MAX_TASK_WORDS - 1))
    assert "long_task_text" not in TE.gate("x", t, {"tasks": [item(ok, "Configure")]})[0]["flags"]
    long_ = ok + " extra"
    assert "long_task_text" in TE.gate("x", t, {"tasks": [item(long_, "Configure")]})[0]["flags"]


def test_v1_prompt_file_unchanged_and_v2_exists():
    import hashlib
    v1 = (ROOT / "prompts/task_extraction_v1.txt").read_bytes()
    assert hashlib.sha256(v1).hexdigest() == "1d926b47ace45d68fc66a5ccc5f48fe6fbc1c5ce97878a64ff0e1ef89a33b36c"
    v2 = (ROOT / "prompts/task_extraction_v2.txt").read_text()
    assert '"responsibility"' in v2 and "3-12 words" in v2 and "Never turn \"help maintain\"" in v2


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


# ---------------------------------------------------------------- gate_v2.1 (synthetic sentences only; no posting text)
@pytest.mark.parametrize("task,want", [
    ("Draft and file motions", ["coordinated_verbs"]),
    ("Review contracts for compliance and draft amendments", ["coordinated_verbs"]),       # verb after a prep tail
    ("Provide training and documentation for team members", ["coordinated_activities"]),
    ("Work on model accuracy, data analysis, modeling, feature engineering", ["coordinated_activities"]),
    ("Prepare budgets and forecasts", ["coordinated_objects"]),                         # the prompt's own example
    ("Review contracts and leases", ["coordinated_objects"]),
    # brackets / purpose / relative / example clauses are scanned, not ignored
    ("Install clusters (and patch them monthly)", ["activity_in_clause"]),
    ("Implement CI/CD pipelines to automate delivery and document release steps", ["activity_in_clause"]),
    ("Maintain case files that attorneys use and prepare trial exhibits", ["activity_in_clause"]),
    ("Perform server maintenance such as patching servers and rotating credentials", ["activity_in_clause"]),
    # one activity: no compound flag
    ("Install clusters across environments (dev/staging/prod)", []),
    ("Manage cluster scaling (adding/removing nodes) to meet capacity demands", []),
    ("Implement CI/CD pipelines to automate software delivery", []),
    ("Develop scripts for provisioning, configuration, and deployment using Terraform and Ansible", []),
    ("Set up monitoring to track system performance, application performance, and infrastructure health", []),
    ("Implement scalable, high-performance architectures for applications", []),
    ("Propose enhancements that elevate the user experience and drive conversions", []),
    ("Design cloud infrastructure on AWS and Kubernetes", []),
    ("Provide training to development teams", []),                                      # 'to' + recipient, not purpose
])
def test_compound_flags(task, want):
    assert TE.compound_flags(task) == want


def _q(text, ev):
    s = text.index(ev)
    return TE.qualification_evidence(text, s, s + len(ev), ev)


@pytest.mark.parametrize("text,ev,want", [
    ("Ability to quantify uplift of campaigns.", "Ability to quantify uplift of campaigns", True),       # in evidence
    ("Ability to accurately and independently quantify uplift.", "quantify uplift", True),             # words between
    ("5+ years building data pipelines in Airflow.", "building data pipelines in Airflow", True),
    ("Engaging with partner teams to refine strategies is key.", "Engaging with partner teams", True),  # trailing cue
    ("Ability to travel. Quantify uplift of campaigns.", "Quantify uplift of campaigns", False),       # sentence boundary
    ("5+ years of experience\nReview contracts weekly.", "Review contracts weekly", False),             # line boundary
    ("Engage with partner teams. Python is a plus.", "Engage with partner teams", False),               # next sentence
    ("Propose enhancements to drive conversions. Expertise in testing is essential.",
     "Propose enhancements to drive conversions.", False),                     # evidence ends in '.' (gate_v2.1 bug)
    ("Experienced DBA to manage and maintain our clusters.", "manage and maintain our clusters", False),
    ("You will be expected to review contracts.", "review contracts", False),
])
def test_qualification_evidence(text, ev, want):
    assert _q(text, ev) is want


def test_qualification_window_is_provisional_and_bounded():
    assert TE.QUAL_WINDOW == 80
    assert _q("Ability to " + "x" * 90 + " quantify uplift.", "quantify uplift") is False             # known limit


def test_qualification_flag_ignores_task_wording_and_only_reviews():
    text = "Duties: Ability to quantify incremental uplift of campaigns."
    rows = TE.gate("li_q", text, {"tasks": [
        {"task": "Measure campaign uplift", "evidence": "quantify incremental uplift of campaigns",  # paraphrased verb
         "section": "duties", "responsibility": "perform"}]})
    assert "qualification_evidence" in rows[0]["flags"] and rows[0]["status"] == "review"
    assert rows[0]["task"] == "Measure campaign uplift"                                     # never rewritten


def _a(task, text, ev):
    s = text.index(ev)
    return TE.assist_wording_dropped(task, ev, text, s, s + len(ev))


@pytest.mark.parametrize("task,text,ev,want", [
    ("Maintain case files", "Help maintain case files.", "Help maintain case files", True),
    ("Maintain case files", "You will help maintain case files.", "maintain case files", True),    # help outside evidence
    ("Draft motions", "Assist the attorneys in drafting motions.", "drafting motions", True),       # words between, -ing
    ("Prepare for trials", "Assist attorneys with trial preparation.",
     "Assist attorneys with trial preparation", True),                                            # paraphrase: fallback
    ("Participate in on-call rotation", "Provide support for production issues and participate in on-call rotation.",
     "Provide support for production issues and participate in on-call rotation", False),         # noun 'support'
    ("Provide training to development teams", "Provide training and support to development teams.",
     "Provide training and support to development teams", False),
    ("Reset passwords for users", "Staff the help desk. Reset passwords for users.", "Reset passwords for users", False),
    ("Help maintain case files", "Help maintain case files.", "Help maintain case files", False),  # wording kept
])
def test_assist_wording_dropped(task, text, ev, want):
    assert _a(task, text, ev) is want


def test_assist_window_known_limits():
    """ASSIST_WINDOW = 4 words is provisional: an assist verb 5+ words before the task verb is missed."""
    assert TE.ASSIST_WINDOW == 4
    assert _a("Draft motions", "Assist the senior attorneys in drafting motions.", "drafting motions") is False
    assert _a("File motions", "Help our attorneys prepare and file motions.", "file motions") is False


def test_responsibility_wording_kept_and_ambiguous_cases_flagged():
    text = "Participate in the development of the ads system. You will be involved in supporting projects."
    rows = TE.gate("li_r", text, {"tasks": [
        {"task": "Participate in the development of the ads system",
         "evidence": "Participate in the development of the ads system", "section": "duties", "responsibility": "assist"},
        {"task": "Support projects", "evidence": "You will be involved in supporting projects",
         "section": "duties", "responsibility": "assist"}]})
    assert [r["task"] for r in rows] == ["Participate in the development of the ads system", "Support projects"]
    assert all("responsibility_ambiguous" in r["flags"] and r["status"] == "review" for r in rows)


def test_requirement_section_reviews_and_rows_carry_gate_version():
    text = "Requirements: you will review contracts weekly."
    rows = TE.gate("li_s", text, {"tasks": [{"task": "Review contracts weekly", "evidence": "review contracts weekly",
                                             "section": "requirements", "responsibility": "perform"}]})
    assert "requirement_section" in rows[0]["flags"] and rows[0]["status"] == "review"
    assert rows[0]["gate_version"] == TE.GATE_VERSION == "gate_v2.2" and "gate_version" in TE.ROW_COLUMNS
    assert "possibly_compound" not in rows[0]["flags"]


def test_ambiguous_role_looks_near_the_task_verb_not_at_sibling_clauses():
    text = "Provide support for production issues and participate in on-call rotation."
    ev = text[:-1]
    flags = lambda task: TE.responsibility_flags(task, ev, "perform", text, 0, len(ev))
    assert "responsibility_ambiguous" not in flags("Provide support for production issues")   # gate_v2.1 bug
    assert "responsibility_ambiguous" in flags("Participate in on-call rotation")            # wording itself
    t2 = "You will be involved in supporting projects across the business."
    assert "responsibility_ambiguous" in TE.responsibility_flags("Support projects", t2[:-1], "assist", t2, 0, len(t2) - 1)
