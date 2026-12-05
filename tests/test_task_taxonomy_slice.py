"""Task taxonomy thin slice: canonical, dedup, onet_map, emerging, task_skill (synthetic data only, no models)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from task_taxonomy import canonical as C, dedup as D, emerging as E, onet_map as O, task_skill as TS  # noqa: E402


# ---------------------------------------------------------------- c. canonical
@pytest.mark.parametrize("task,verb,obj", [
    ("Design the reports for the finance team", "design", "reports"),
    ("Monitor servers by interacting with the end-user", "monitor", "servers"),
    ("Proactively manage all vendor contracts, budgets and renewals", "manag", "vendor contracts"),
    ("Develop programs/procedures to enhance the Cloud/LAN/WAN", "develop", "programs/procedures"),
    ("Draft pleadings in order to support counsel", "draft", "pleadings"),
    ("Review contracts using CLM tools", "review", "contracts"),
    ("Provide technical expertise in network troubleshooting", "provid", "technical expertise in network troubleshooting"),
])
def test_canonical_verb_and_object(task, verb, obj):
    c = C.canonical(task)
    assert (c["verb"], c["object"], c["canonical_key"]) == (verb, obj, f"{verb}|{obj}")


def test_canonical_uses_scorer_v3_lemmatiser_and_is_deterministic():
    import task_scoring_v3 as SV
    assert C.canonical("Managed servers")["verb"] == SV.verb_lemma("managing")
    tasks = ["Design reports", "Lead the team", "Apply patches with Ansible"]
    assert [C.canonical(t) for t in tasks] == [C.canonical(t) for t in tasks]


# ---------------------------------------------------------------- d. dedup
def fake_embed(table):
    return lambda texts: np.array([table[t] for t in texts], dtype=np.float32)


def test_dedup_exact_then_same_verb_near():
    df = pd.DataFrame([C.canonical(t) for t in ["Design reports", "Design the reports", "Design report layouts",
                                                "Test report layouts", "Design dashboards"]])
    v = {"reports": [1, 0], "report layouts": [0.95, 0.312], "dashboards": [0, 1]}
    v = {k: np.array(x) / np.linalg.norm(x) for k, x in v.items()}
    out, merges = D.dedup(df, fake_embed(v))
    assert out.group_id.iloc[0] == out.group_id.iloc[1]                     # exact
    assert out.group_id.iloc[2] == out.group_id.iloc[0]                     # same verb, cosine 0.95
    assert out.group_id.iloc[3] != out.group_id.iloc[2]                     # same object, other verb: never merged
    assert out.group_id.iloc[4] != out.group_id.iloc[0]                     # cosine 0
    assert [(m["verb"], m["a"], m["b"]) for m in merges] == [("design", "design|report layouts", "design|reports")]
    assert merges[0]["cosine"] == pytest.approx(0.95, abs=1e-3)
    assert list(out.merge_step) == ["near", "near", "near", "none", "none"]


# ---------------------------------------------------------------- f. onet_map + e. emerging
def test_dwa_score_is_max_of_title_and_best_linked_statement():
    task = np.array([[1.0, 0.0]])
    titles = np.array([[0.5, 0.866], [0.0, 1.0]])            # title cosines 0.5, 0.0
    stmts = np.array([[0.9, 0.436], [0.2, 0.98]])            # statement cosines 0.9, 0.2
    s = O.dwa_scores(task, titles, stmts, np.array([0, 1]), np.array([1, 1]))   # both statements link to DWA 1
    assert np.allclose(s, [[0.5, 0.9]])


def test_assign_threshold_and_margin():
    scores = np.array([[0.70, 0.65, 0.1],     # assigned (margin 0.05)
                       [0.70, 0.69, 0.1],     # margin 0.01 -> unmatched
                       [0.55, 0.10, 0.0]])    # below 0.60 -> unmatched
    r = O.assign(scores, ["A", "B", "C"])
    assert [x["dwa_id"] for x in r] == ["A", O.UNMATCHED, O.UNMATCHED]
    assert r[0]["top10_ids"] == ["A", "B", "C"] and len(r[0]["top10_scores"]) == 3
    u = E.unmatched(pd.DataFrame(r))
    assert list(u.reason) == ["small_margin", "low_score"]


def test_load_onet_hierarchy(tmp_path):
    w = lambda n, s: (tmp_path / n).write_text(s, encoding="utf-8")
    w("GWAs to IWAs to DWAs.txt", "GWA Element ID\tIWA Element ID\tDWA Element ID\tDWA Element Name\n"
                                  "4.A.1\t4.A.1.a\t4.A.1.a.1\tReview reports.\n")
    w("GWAs to IWAs.txt", "GWA Element ID\tIWA Element ID\tIWA Element Name\n4.A.1\t4.A.1.a\tRead documents.\n")
    w("Work Activities.txt", "O*NET-SOC Code\tElement ID\tElement Name\n11-1.00\t4.A.1\tGetting Information\n")
    w("Tasks to DWAs.txt", "O*NET-SOC Code\tTask ID\tDWA Element ID\tDate\tDomain Source\n11-1.00\t7\t4.A.1.a.1\tx\ty\n")
    w("Task Statements.txt", "O*NET-SOC Code\tTask ID\tTask\n11-1.00\t7\tReview monthly reports.\n11-1.00\t8\tOther.\n")
    o = O.load_onet(tmp_path)
    d = o["dwas"].iloc[0]
    assert (d.iwa, d.gwa) == ("Read documents.", "Getting Information")
    assert list(o["statements"].task_id) == ["7"] and O.occupations_of("4.A.1.a.1", o["links"]) == {"11-1.00"}


# ---------------------------------------------------------------- g. task_skill
TEXT_A = "Duties: Build ETL pipelines in Python. Present results to leaders. Requirements: SQL and Tableau."
TEXT_B = "Duties: Review contracts. Requirements: Python."


def _tasks():
    return pd.DataFrame([
        {"task_id": "A1", "posting_id": "A", "evidence": "Build ETL pipelines in Python",
         "spans": [(8, 37)], "group_id": "build|etl pipelines"},
        {"task_id": "A2", "posting_id": "A", "evidence": "Present results to leaders",
         "spans": [(39, 65)], "group_id": "present|results"},
        {"task_id": "B1", "posting_id": "B", "evidence": "Review contracts", "spans": [(8, 24)], "group_id": "review|contracts"}])


def _mentions():
    return pd.DataFrame([
        {"posting_id": "A", "statement_id": "A:1", "skill_id": "S_py", "skill": "Python", "skill_name": "Python",
         "evidence": "Python"},
        {"posting_id": "A", "statement_id": "A:2", "skill_id": "S_etl", "skill": "ETL", "skill_name": "ETL",
         "evidence": "Build ETL pipelines"},
        {"posting_id": "A", "statement_id": "A:3", "skill_id": "S_tab", "skill": "Tableau", "skill_name": "Tableau",
         "evidence": "SQL and Tableau"},
        {"posting_id": "B", "statement_id": "B:1", "skill_id": "S_py", "skill": "Python", "skill_name": "Python",
         "evidence": "Python"}])


def test_explicit_and_posting_links_and_no_cross_posting():
    assert TEXT_A[8:37] == "Build ETL pipelines in Python" and TEXT_B[8:24] == "Review contracts"
    lk = TS.link_all({"A": TEXT_A, "B": TEXT_B}, _tasks(), _mentions())
    got = {(r.task_id, r.skill_id): r.link_type for r in lk.itertuples()}
    assert got[("A1", "S_etl")] == TS.EXPLICIT and got[("A1", "S_py")] == TS.EXPLICIT
    assert got[("A1", "S_tab")] == TS.POSTING and got[("A2", "S_py")] == TS.POSTING
    assert got[("B1", "S_py")] == TS.POSTING                     # Python is in B, but not in B1's sentence
    m = _mentions().set_index("statement_id").posting_id
    assert (lk.statement_id.map(m) == lk.posting_id).all()       # no link leaves its posting
    assert not any(k[0].startswith("B") and k[1] in ("S_etl", "S_tab") for k in got)


def test_pair_stats_pending_below_min_support():
    tasks = _tasks()
    lk = TS.link_all({"A": TEXT_A, "B": TEXT_B}, tasks, _mentions())
    st = TS.pair_stats(lk, tasks, _mentions())
    assert len(st) and (st.lift == TS.PENDING).all() and (st.stable == TS.PENDING).all()


def test_pair_stats_computes_when_support_reaches_min():
    n = 8
    tasks = pd.DataFrame([{"task_id": f"t{i}", "posting_id": f"p{i}", "group_id": "g"} for i in range(n)])
    links = pd.DataFrame([{"posting_id": f"p{i}", "task_id": f"t{i}", "skill_id": "S", "link_type": TS.EXPLICIT}
                          for i in range(5)])
    ments = pd.DataFrame([{"posting_id": f"p{i}", "skill_id": "S"} for i in range(5)])
    st = TS.pair_stats(links, tasks, ments)
    assert st.support.iloc[0] == 5 and st.lift.iloc[0] == 1.0 and not st.stable.iloc[0]


# ---------------------------------------------------------------- canonical v2 fixes (2026-12-04)
def test_eg_and_ie_end_the_object():
    assert C.canonical("Configure network devices (e.g., routers, switches)")["object"] == "network devices"
    assert C.canonical("Design reports i.e. monthly ones")["object"] == "reports"


def test_empty_object_taken_from_evidence_after_frame_phrase():
    c = C.canonical("Work with the vendor", "Work closely with the vendor and users")
    assert (c["object"], c["canonical_status"]) == ("vendor and users", "from_evidence")
    c = C.canonical("Assist with", "Assists with client-related projects as needed")
    assert c["canonical_key"] == "assist|client-related projects as needed"


def test_frame_only_when_nothing_follows():
    c = C.canonical("Work with", "Work with")
    assert (c["canonical_key"], c["canonical_status"]) == ("work|", "frame_only")
    assert C.canonical("Design reports")["canonical_status"] == "ok"


# ---------------------------------------------------------------- O*NET v2 variants
from task_taxonomy import onet_variants as OV  # noqa: E402

DWAS = pd.DataFrame({"dwa_id": ["d1", "d2", "d3", "d4"], "iwa_id": ["i1", "i1", "i2", "i3"]})


def test_iwa_first_picks_top_iwa_then_best_dwa_inside():
    s = np.array([[0.70, 0.80, 0.75, 0.10]])
    r = OV.iwa_first(s, DWAS)
    assert (r.iwa_id[0], r.dwa_id[0], r.top3_iwa[0]) == ("i1", "d2", ["i1", "i2", "i3"])
    assert r.iwa_margin[0] == pytest.approx(0.05) and r.dwa_margin[0] == pytest.approx(0.10)


def test_iwa_first_with_max_aggregation_equals_v1_top():
    rng = np.random.default_rng(0)
    s = rng.random((50, 4))
    assert (OV.iwa_first(s, DWAS).dwa_id == OV.v1(s, DWAS).dwa_id).all()


def test_prior_mask_restricts_and_falls_back():
    links = pd.DataFrame({"soc": ["A", "A", "B"], "dwa_id": ["d3", "d4", "d1"]})
    mask, fb = OV.prior_mask(["g1", "g2"], {"g1": {"A"}}, links, list(DWAS.dwa_id))
    assert mask[0].tolist() == [False, False, True, True] and mask[1].all() and fb == ["g2"]
    r = OV.iwa_first(np.array([[0.9, 0.9, 0.7, 0.6]] * 2), DWAS, mask)
    assert list(r.dwa_id) == ["d3", "d1"]
    assert np.isnan(r.dwa_margin[0])                         # only one allowed DWA in i2: no runner-up


def test_assigned_uses_score_floor_and_consistency():
    s = np.array([[0.65, 0.1, 0.1, 0.1], [0.55, 0.1, 0.1, 0.1]])
    r = OV.iwa_first(s, DWAS)
    assert r.assigned.tolist() == [True, False]
    links = pd.DataFrame({"soc": ["A"], "dwa_id": ["d1"]})
    assert OV.consistency(r, ["g", "g"], {"g": {"A"}}, links) == 1.0       # only assigned tasks count


def test_selection_rule():
    t = pd.DataFrame({"variant": ["V1", "V2", "V3", "V4", "V5", "V6"],
                      "iwa_stability": [0.4, 0.4, 0.6, 0.7, 0.7, 0.9],
                      "consistency": [0.3, 0.3, 1.0, 0.35, 1.0, 0.2]})
    assert OV.select(t) == "V4"                                   # V6 fails consistency; V4 = V5 tie -> simpler
    t.loc[t.variant == "V2", "iwa_stability"] = 0.7
    assert OV.select(t) == "V2"
    assert OV.agreement(pd.Series(["a", "b"]), pd.Series(["a", "c"])) == 0.5
