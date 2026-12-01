"""task_skill_match_v3 on synthetic fixtures (no real taxonomy, no model): candidates, ranking + allocation, generic
lexical suppression, contextual disambiguation, de-duplicated payload, gate rules, validation, exports, and an end-to-end
run/collect with a fake client and a tmp ledger."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import task_skill_match as M  # noqa: E402
import match_task_skills as MS  # noqa: E402
import extract_tasks as ET  # noqa: E402
import spend_tracker as S  # noqa: E402
from test_batch_runner import FakeBatches, FakeClient  # noqa: E402
from test_extract_tasks_cli import env  # noqa: E402,F401

TEXT = ("Responsibilities: Manage SQL Server databases and tune queries. Schedule meetings in Microsoft Teams. "
        "Collaborate with cross-functional teams. Provide user level access to applications. "
        "Maintain the follow-up calendar. Store backups in AWS S3 buckets. Participate in yearly PC refresh. "
        "Track litigation deadlines. Oversee records management. "
        "Requirements: SQL Server, MS Access, Python, S3. SQL Server experience.")

SK = {sid: M.Skill(sid, key, label, kind, tree, names, pc) for sid, key, label, kind, tree, names, pc in [
    ("SK_sql", "sql server", "SQL Server", "tool", "Tools", ["sql server", "mssql"], 120),
    ("SK_teams", "teams", "Teams", "tool", "Tools", ["teams"], 24),
    ("SK_access", "microsoft access", "Microsoft Access", "tool", "Tools", ["microsoft access", "access", "ms access"], 30),
    ("SK_dbadmin", "database administration", "Database administration", "concept", "Concept", ["database administration"], 50),
    ("SK_tuning", "query tuning", "Query tuning", "concept", "Concept", ["query tuning"], 5),
    ("SK_python", "python", "Python", "tool", "Tools", ["python"], 900),
    ("SK_collab", "collaboration", "Collaboration", "concept", "Concept", ["collaboration"], 700),
    ("SK_db", "databases", "Databases", "concept", "Concept", ["databases"], 300),          # generic one-word concept
    ("SK_s3", "s3", "S3", "tool", "Tools", ["s3"], 40),
    ("SK_pc", "pc", "PC", "tool", "Tools", ["pc"], 3),
    ("SK_lit", "litigation", "litigation", "concept", "Noise", ["litigation"], 150),       # frequent + noise topic
    ("SK_mgmt", "management", "management", "concept", "Concept", ["management"], 500),   # explicit stop-list word
]}
INDEX = {}
for sid, s in SK.items():
    for n in s.names:
        INDEX.setdefault(n, set()).add(sid)
SIM = {"SK_sql": 0.60, "SK_teams": 0.40, "SK_access": 0.30, "SK_dbadmin": 0.70, "SK_tuning": 0.55, "SK_python": 0.20,
       "SK_collab": 0.35, "SK_db": 0.65, "SK_s3": 0.25, "SK_pc": 0.30, "SK_lit": 0.5, "SK_mgmt": 0.4}


def span(q):
    s = TEXT.index(q)
    return [(s, s + len(q))]


def task(i, t, ev, status="accepted"):
    return M.Task(task_id=f"p1:task:{i}", posting_id="p1", task=t, evidence=ev, spans=span(ev), status=status)


T1 = task(1, "Manage SQL Server databases", "Manage SQL Server databases")
T2 = task(2, "Schedule meetings in Microsoft Teams", "Schedule meetings in Microsoft Teams")
T3 = task(3, "Collaborate with cross-functional teams", "Collaborate with cross-functional teams")
T4 = task(4, "Provide user level access to applications", "Provide user level access to applications")
T5 = task(5, "Maintain the follow-up calendar", "Maintain the follow-up calendar", status="review")
T6 = task(6, "Store backups in AWS S3 buckets", "Store backups in AWS S3 buckets")
T7 = task(7, "Participate in yearly PC refresh", "Participate in yearly PC refresh")
T8 = task(8, "Track litigation deadlines", "Track litigation deadlines")
T9 = task(9, "Oversee records management", "Oversee records management")
TASKS = [T1, T2, T3, T4, T5, T6, T7, T8, T9]
MENTIONS = {sid: [{"quote": q, "spans": M.all_spans(TEXT, q)}] for sid, q in
            [("SK_sql", "SQL Server"), ("SK_access", "MS Access"), ("SK_python", "Python"), ("SK_s3", "S3")]}
EMB = [("SK_dbadmin", 0.7), ("SK_tuning", 0.55), ("SK_collab", 0.35)]


def cands_for(t, emb=EMB, cap=M.MAX_CANDIDATES, alloc=None, sim=SIM, mentions=MENTIONS):
    return M.build_candidates(TEXT, t, SK, mentions, INDEX, list(emb), sim, cap, alloc)


CANDS = {t.task_id: cands_for(t) for t in TASKS}


def C(tid, sid):
    return next((c for c in CANDS[tid] if c["skill_id"] == sid), None)


# ---------------------------------------------------------------- candidates
def test_all_occurrences_of_a_repeated_quote_are_kept():
    assert len(M.all_spans(TEXT, "SQL Server")) == 3
    c = C(T1.task_id, "SK_sql")
    assert c["n_occurrences"] == 3 and len(c["mention_spans"]) == 3


def test_signals_relevance_and_bucket():
    c = C(T1.task_id, "SK_sql")
    assert c["sig_overlap"] and c["sig_same_sentence"] and c["sig_lexical"] == "sql server" and c["bucket"] == "proximity"
    assert c["relevance"] == pytest.approx(0.60 + M.W_OVERLAP + M.W_SAME_SENTENCE + M.W_LEXICAL)
    assert CANDS[T1.task_id][0]["skill_id"] == "SK_sql"
    assert C(T1.task_id, "SK_python")["bucket"] == "same_posting" and C(T1.task_id, "SK_dbadmin")["bucket"] == "embedding"


def test_v3_frequency_and_noise_topics_no_longer_suppress_meaningful_lexical_matches():
    assert C(T1.task_id, "SK_db")["sig_lexical"] == "databases"          # frequent one-word concept (v2 suppressed it)
    lit = C(T8.task_id, "SK_lit")
    assert lit["sig_lexical"] == "litigation" and lit["lexical_suppressed"] == "" and lit["sent_to_model"]   # noise tree
    assert not M.generic_trigger(SK["SK_lit"], "litigation") and not M.generic_trigger(SK["SK_db"], "databases")
    assert not hasattr(M, "GENERIC_MIN_POSTINGS")


def test_v3_explicit_stop_list_suppresses_the_trigger_not_the_skill():
    assert C(T9.task_id, "SK_mgmt") is None                              # "management" only a stop-listed trigger
    with_emb = cands_for(T9, emb=EMB + [("SK_mgmt", 0.4)])
    m = next(x for x in with_emb if x["skill_id"] == "SK_mgmt")
    assert m["sig_lexical"] == "" and m["lexical_suppressed"] == "generic:management" and m["bucket"] == "embedding"
    assert M.generic_trigger(SK["SK_mgmt"], "management") and not M.generic_trigger(SK["SK_python"], "python")  # tools kept
    assert not M.generic_trigger(SK["SK_dbadmin"], "database administration")                               # multi-word
    assert {"management", "build", "work"} <= M.GENERIC_STOP and "litigation" not in M.GENERIC_STOP


def test_task_specific_ranking_chooses_more_similar_same_posting_skill():
    rows = cands_for(T5, emb=[], cap=2, alloc={"proximity": 0, "lexical": 0, "embedding": 0, "same_posting": 2},
                     sim={**SIM, "SK_access": 0.9, "SK_python": 0.1, "SK_sql": 0.5, "SK_s3": 0.2})
    assert sorted(r["skill_id"] for r in rows if r["sent_to_model"]) == ["SK_access", "SK_sql"]


def test_allocation_slots_then_refill():
    alloc = {"proximity": 1, "lexical": 0, "embedding": 1, "same_posting": 0}
    rows = cands_for(T1, cap=4, alloc=alloc)
    sent = [r for r in rows if r["sent_to_model"]]
    assert len(sent) == 4
    slots = [r for r in sent if r["selected_by"] == "slot"]
    assert sorted(r["bucket"] for r in slots) == ["embedding", "proximity"]
    assert sum(r["selected_by"] == "refill" for r in sent) == 2
    assert [r["candidate_rank"] for r in rows] == list(range(1, len(rows) + 1))
    assert any(not r["sent_to_model"] for r in rows)                       # not-sent candidates are kept


def test_contextual_disambiguation_replaces_short_label_rule():
    assert C(T2.task_id, "SK_teams")["ambiguity_resolved"] is True        # "Microsoft Teams"
    assert C(T3.task_id, "SK_teams") is None                              # "teams" of people: lexical trigger suppressed
    s3 = C(T6.task_id, "SK_s3")
    assert s3["ambiguous"] and s3["ambiguity_resolved"] is True and not s3["unconfirmed"]    # AWS context
    pc = C(T7.task_id, "SK_pc")
    assert pc["sig_lexical"] == "pc" and pc["ambiguity_resolved"] is True                    # "PC refresh"
    assert M.lexical_hits(M.Task("x", "p1", "pc support", "pc support", []), SK, INDEX) == {}  # short: exact case only


def test_unresolved_non_lexical_candidates_are_kept_but_unconfirmed():
    acc = C(T4.task_id, "SK_access")                                       # "user level access" + MS Access in posting
    assert acc["sig_same_posting"] and acc["sig_lexical"] == "" and acc["lexical_suppressed"] == "ambiguous_unresolved:access"
    assert acc["unconfirmed"] and acc["ambiguity_resolved"] is False
    s3 = C(T1.task_id, "SK_s3")                                            # S3 mentioned in the posting, not in the task
    assert s3["unconfirmed"] and s3["kind"] == "tool"
    p = json.loads(M.build_payload("p1", TEXT, [T1, T4], CANDS))
    t1 = next(t for t in p["tasks"] if t["task_id"] == T1.task_id)
    assert "SK_s3" in t1["unconfirmed_ids"] and "SK_sql" not in t1["unconfirmed_ids"]


def test_payload_deduplicates_skill_details_and_carries_no_scores():
    p1 = M.build_payload("p1", TEXT, [T2, T1, T4], CANDS)
    assert p1 == M.build_payload("p1", TEXT, [T1, T4, T2], CANDS)
    d = json.loads(p1)
    refs = [sid for t in d["tasks"] for sid in t["candidate_ids"]]
    assert len(refs) > len(d["skills"]) and set(refs) == set(d["skills"])  # each skill's details once per request
    assert p1.count('"label": "SQL Server"') == 1
    assert set(next(iter(d["skills"].values()))) == {"label", "kind", "ambiguous_label", "posting_quotes"}
    assert "relevance" not in p1 and "rank" not in p1 and "sig_" not in p1 and "bucket" not in p1


def test_schema_problem():
    assert M.schema_problem({"tasks": [{"task_id": "x", "no_match": True, "links": []}]}) is None
    assert M.schema_problem({"tasks": [{"task_id": "x", "no_match": "no", "links": []}]})


# ---------------------------------------------------------------- gate
def L(sid, rel="explicit", q="Manage SQL Server databases", why="uses it"):
    return {"skill_id": sid, "relation": rel, "support_quote": q, "rationale": why}


def A(*items):
    return {"tasks": [{"task_id": tid, "no_match": nm, "links": links} for tid, nm, links in items]}


def run_gate(ans, tasks=TASKS):
    return M.gate(TEXT, tasks, CANDS, SK, ans, "req1")


def test_gate_statuses_and_reasons():
    ans = A((T1.task_id, False, [L("SK_sql"), L("SK_sql"), L("SK_tuning", "inferred", "tune queries"),
                                 L("SK_python", "inferred", "Python"), L("SK_nope"),
                                 L("SK_dbadmin", "explicit", "not in the posting"),
                                 L("SK_s3", "explicit", "S3")]),                     # unconfirmed tool, quote far away
            (T2.task_id, False, [L("SK_teams", q="Microsoft Teams")]),
            (T3.task_id, False, [L("SK_teams", q="teams")]),                        # no longer a candidate
            (T4.task_id, False, [L("SK_access", q="MS Access")]),
            (T5.task_id, True, []), (T6.task_id, False, [L("SK_s3", q="AWS S3")]), (T7.task_id, True, []),
            ("p1:task:99", False, [L("SK_sql")]))
    links, trows = run_gate(ans)
    st = [(l["task_id"].split(":")[-1], l["skill_id"], l["status"], l["reasons"]) for l in links]
    assert st[0] == ("1", "SK_sql", "accepted", "")
    assert [x[2:] for x in st[1:6]] == [("rejected", "duplicate_pair"), ("review", "inferred_needs_review"),
                                        ("rejected", "tool_requires_explicit"), ("rejected", "not_a_candidate"),
                                        ("rejected", "quote_not_found")]
    assert st[6][2] == "unresolved" and "explicit_quote_not_near_task" in st[6][3]
    assert st[7][2] == "accepted"
    assert st[8][2:] == ("rejected", "not_a_candidate")
    assert st[9][2] == "unresolved" and "ambiguous_label_unresolved" in st[9][3]
    assert st[10][2] == "accepted"                                                  # S3 resolved by AWS context
    assert st[11][2:] == ("rejected", "unknown_task")
    assert len(trows) == len(TASKS)


def test_contradictory_and_missing_task_outputs():
    links, trows = run_gate(A((T1.task_id, True, [L("SK_sql")]), (T2.task_id, False, [])), tasks=[T1, T2, T3])
    st = {r["task_id"]: r["match_status"] for r in trows}
    assert st == {T1.task_id: "contradictory_no_match_with_links", T2.task_id: "contradictory_no_links_without_no_match",
                  T3.task_id: "missing_in_output"}
    assert links[0]["status"] == "review" and "contradicts_no_match" in links[0]["reasons"]


def test_validate_coverage_pairs_and_candidate_restriction():
    links, trows = run_gate(A(*[(t.task_id, True, []) for t in TASKS]))
    assert M.validate(TASKS, trows, links, CANDS) == []
    assert any("task coverage" in p for p in M.validate(TASKS, trows[:-1], links, CANDS))
    assert any("not a supplied candidate" in p for p in
               M.validate(TASKS, trows, [{"task_id": T1.task_id, "skill_id": "SK_nope", "status": "review"}], CANDS))
    assert any("not unique" in p for p in
               M.validate(TASKS, trows, [{"task_id": T1.task_id, "skill_id": "SK_sql", "status": "accepted"}] * 2, CANDS))


def test_failed_requests_keep_every_task():
    rows = M.failed_task_rows(TASKS, "req9", "failed_not_succeeded")
    assert [r["task_id"] for r in rows] == [t.task_id for t in TASKS]


# ---------------------------------------------------------------- exports
def test_blind_export_no_model_output_taxonomy_ids_validated(tmp_path):
    from openpyxl import load_workbook
    p = tmp_path / "cov.xlsx"
    MS.export_coverage_blind(p, {t.task_id: "x" for t in TASKS}, TASKS, CANDS, {"p1": TEXT}, {"p1": "IT"}, SK)
    wb = load_workbook(p)
    hdr = [c.value for c in wb["candidates"][1]]
    assert "unconfirmed" in hdr and not {"relation", "rationale", "gate_status", "relevance", "candidate_rank", "bucket"} & set(hdr)
    assert sum(1 for _ in wb["candidates"].iter_rows(min_row=2)) == sum(c["sent_to_model"] for cs in CANDS.values() for c in cs)
    assert sorted(r[0] for r in wb["taxonomy"].iter_rows(min_row=2, values_only=True)) == sorted(SK)
    dvs = wb["tasks"].data_validations.dataValidation
    assert any("taxonomy!" in (d.formula1 or "") and "H2:J" in str(d.sqref) for d in dvs)
    with pytest.raises(SystemExit):
        MS.export_coverage_blind(p, {}, TASKS, CANDS, {"p1": TEXT}, {"p1": "IT"}, SK)


def test_link_review_export_keeps_rejected_and_unresolved(tmp_path):
    from openpyxl import load_workbook
    links, trows = run_gate(A((T1.task_id, False, [L("SK_sql"), L("SK_nope")]), (T4.task_id, False, [L("SK_access", q="MS Access")])),
                            tasks=[T1, T4])
    MS.export_link_review(tmp_path / "lr.xlsx", links, trows, [T1, T4], {"p1": TEXT})
    vals = [r[8] for r in load_workbook(tmp_path / "lr.xlsx")["links"].iter_rows(min_row=2, values_only=True)]
    assert sorted(vals) == ["accepted", "rejected", "unresolved"]


def test_review_sample_is_deterministic():
    a = MS.review_sample(TASKS, CANDS)
    assert a == MS.review_sample(TASKS, CANDS) and len(a) <= MS.REVIEW_PER_POSTING


# ---------------------------------------------------------------- end to end (fake client, tmp ledger)
def make_dir(tmp_path, version=M.MATCH_VERSION):
    d = tmp_path / "dry"
    d.mkdir(parents=True)
    reqs = {"p1__01": [T1, T2, T3], "p1__02": [T4, T5, T6, T7, T8, T9]}
    pd.DataFrame([{"task_id": t.task_id, "posting_id": "p1", "sector": "IT", "task": t.task, "evidence": t.evidence,
                   "spans": ";".join(f"{s}-{e}" for s, e in t.spans), "task_status": t.status, "flags": "",
                   "request_id": cid} for cid, ts in reqs.items() for t in ts]).to_csv(d / "tasks.csv", index=False)
    with open(d / "candidates.jsonl", "w") as f:
        for cs in CANDS.values():
            for c in cs:
                f.write(json.dumps(c) + "\n")
    payloads = {cid: M.build_payload("p1", TEXT, ts, CANDS) for cid, ts in reqs.items()}
    with open(d / "payloads.jsonl", "w") as f:
        for cid, p in payloads.items():
            f.write(json.dumps({"custom_id": cid, "payload": p}) + "\n")
    (d / "dryrun_report.json").write_text(json.dumps({"match_version": version, "chunk_size": 4, "outputs_sha256": {
        n: MS.sha(d / n) for n in ("tasks.csv", "candidates.jsonl", "payloads.jsonl")}}))
    return d, payloads


def test_end_to_end_run_collect_with_reservations_and_failures(env, tmp_path, monkeypatch):
    d, payloads = make_dir(tmp_path)
    ans1 = json.dumps(A((T1.task_id, False, [L("SK_sql"), L("SK_nope")]), (T2.task_id, False, [L("SK_teams", q="Microsoft Teams")]),
                        (T3.task_id, True, [])))
    fb = FakeBatches({"p1__01": ("succeeded", ("end_turn", ans1)), "p1__02": ("errored", None)})
    client = FakeClient(fb, count_tokens=lambda **kw: NS(input_tokens=1000))
    monkeypatch.setattr(ET, "live_client", lambda: client)
    monkeypatch.setattr(MS, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(MS, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(MS, "load_skills", lambda: (SK, INDEX))
    monkeypatch.setattr(ET, "eval_postings", lambda: pd.DataFrame({"posting_id": ["p1"], "description": [TEXT]}))
    a = NS(from_dir=d, live=True, max_tokens=8000, force_unlock=False, max_usd=0.0001)
    with pytest.raises(SystemExit):
        MS.run(a)
    assert fb.created == []
    a.max_usd = 1.0
    MS.run(a)
    R = MS.runner(4, max_tokens=8000)
    st = ET.spend_status(R)
    assert len(fb.created) == 1 and st["run_pending"] > 0 and st["all_pending"] == pytest.approx(st["run_pending"])
    fb.end()
    MS.collect(a)
    out = R.run_dir
    links, ts = pd.read_csv(out / "links.csv"), pd.read_csv(out / "task_match_status.csv")
    assert sorted(ts.task_id) == sorted(t.task_id for t in TASKS)
    s = ts.set_index("task_id").match_status.to_dict()
    assert s[T1.task_id] == "linked" and s[T3.task_id] == "no_match" and s[T4.task_id] == "request_failed_not_succeeded"
    assert set(links.status) == {"accepted", "rejected"}
    assert json.loads((out / "validation.json").read_text())["problems"] == []
    assert {r["run_id"] for r in S.rows() if r["run_id"].startswith("task_skill")} == {"task_skill_match_v3_pilot12"}
    assert ET.spend_status(R)["run_pending"] == 0


def test_export_coverage_from_a_dry_run_folder(tmp_path, monkeypatch):
    d, _ = make_dir(tmp_path)
    monkeypatch.setattr(MS, "load_skills", lambda: (SK, INDEX))
    monkeypatch.setattr(ET, "eval_postings", lambda: pd.DataFrame({"posting_id": ["p1"], "description": [TEXT], "sector": ["IT"]}))
    MS.export_coverage(NS(from_dir=d))
    assert (d / "coverage_review_blind.xlsx").exists()
    with pytest.raises(SystemExit):
        MS.export_coverage(NS(from_dir=d))                                  # never overwrites


def test_run_refuses_changed_or_other_version_dry_runs(tmp_path):
    d, _ = make_dir(tmp_path)
    (d / "payloads.jsonl").write_text((d / "payloads.jsonl").read_text() + "\n")
    with pytest.raises(SystemExit):
        MS.load_dir(d)
    d2, _ = make_dir(tmp_path / "v1", version="task_skill_match_v1")
    with pytest.raises(SystemExit):
        MS.load_dir(d2)
