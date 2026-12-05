"""Serving API checks (2026-12-05). Thresholds fixed before the run (brief Part D, step 7). Free, local, no API calls.

  python scripts/serving_checks.py     # -> reports/integration/serving_checks.json (also used by tests/test_serving_api.py)

PARAPHRASE  titles: 5 hand-written wordings per role group (65) -> POST /roles/match top-1 = the role group, >= 0.90.
            duties: 200 real paraphrase pairs sampled (seed 20261206) from the dedup near-merge pairs
            (data/processed/tasks_v1/dedup_near_merges.csv: same verb, object cosine >= 0.90); each side's real wording =
            its canonical key's first task row; role = that posting's role group -> POST /tasks/match top-1 IWA group
            equal, >= 0.70. Also reported, not tested: the same with the pair's own unique task held out of the index.
            skill lists: POST /requirements/suggest for each side's top-1 group -> mean Jaccard of all returned skill IDs
            >= 0.70 (also reported: needed_for_tasks only).
CONTROL     50 hand-written pairs with clearly different meaning -> different top-1 IWA group, >= 0.90.
LATENCY     every read endpoint: median of 20 calls < 300 ms (after one warm-up call).
"""
from __future__ import annotations

import json, statistics, sys, time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

TITLE_MIN, DUTY_MIN, JACCARD_MIN, CONTROL_MIN, LATENCY_MS = 0.90, 0.70, 0.70, 0.90, 300
DUTY_PAIRS, SEED = 200, 20261206

TITLES = {
    "attorney / counsel": ["Corporate Attorney", "Litigation Associate", "In-house Legal Counsel",
                           "Senior Associate Attorney - Employment Law", "General Counsel"],
    "cloud / devops / SRE": ["DevOps Engineer", "Site Reliability Engineer", "Cloud Infrastructure Engineer (AWS)",
                             "Platform Engineer - Kubernetes", "Azure Cloud Engineer"],
    "compliance": ["Compliance Officer", "Regulatory Compliance Analyst", "Compliance Manager",
                   "AML Compliance Specialist", "Corporate Compliance Associate"],
    "contracts": ["Contract Manager", "Contracts Administrator", "Contract Specialist", "Commercial Contracts Manager",
                  "Contract Negotiator"],
    "data analyst": ["Data Analyst", "Business Intelligence Analyst", "Reporting Analyst",
                     "Junior Data Analyst - SQL/Tableau", "Marketing Data Analyst"],
    "data engineer": ["Data Engineer", "Big Data Engineer", "ETL Developer", "Senior Data Engineer (Spark, Snowflake)",
                      "Data Pipeline Engineer"],
    "data scientist": ["Data Scientist", "Senior Data Scientist", "Applied Scientist - Statistics",
                       "Data Scientist, Machine Learning", "Quantitative Data Scientist"],
    "IT management / DBA": ["Database Administrator", "IT Manager", "SQL Server DBA", "Director of IT",
                            "Oracle Database Administrator"],
    "ML / AI engineer": ["Machine Learning Engineer", "AI Engineer", "Deep Learning Engineer", "MLOps Engineer",
                         "Computer Vision Engineer"],
    "paralegal / legal assistant": ["Paralegal", "Legal Assistant", "Litigation Paralegal", "Legal Secretary",
                                    "Corporate Paralegal"],
    "security": ["Cybersecurity Analyst", "Information Security Engineer", "SOC Analyst", "Security Engineer",
                 "Penetration Tester"],
    "support / help desk": ["Help Desk Technician", "IT Support Specialist", "Service Desk Analyst",
                            "Desktop Support Technician", "Technical Support Representative"],
    "systems / network admin": ["Systems Administrator", "Network Administrator", "Network Engineer",
                                "Linux System Administrator", "Windows Systems Administrator"],
}

CONTROL = [
    ("Draft motions for summary judgment", "Configure firewall rules on network routers"),
    ("Reset user passwords in Active Directory", "Negotiate commercial lease agreements"),
    ("Train machine learning models on image data", "File court documents with the clerk"),
    ("Build ETL pipelines in Apache Spark", "Answer customer calls about billing problems"),
    ("Prepare deposition summaries", "Patch Linux servers every month"),
    ("Monitor SIEM alerts for intrusions", "Write SQL queries to analyze sales trends"),
    ("Review vendor contracts for indemnity clauses", "Install printers for office staff"),
    ("Deploy Kubernetes clusters on AWS", "Conduct legal research on case law"),
    ("Back up Oracle databases nightly", "Mentor junior attorneys"),
    ("Create Tableau dashboards for executives", "Perform penetration tests on web applications"),
    ("Schedule client meetings for partners", "Tune hyperparameters of neural networks"),
    ("Investigate phishing incidents", "Prepare exhibits for trial"),
    ("Manage the IT budget and vendor licenses", "Clean and validate survey data"),
    ("Replace failed hard drives in laptops", "Advise clients on regulatory compliance"),
    ("Write unit tests for data pipelines", "Organize case files and discovery documents"),
    ("Design the network topology for a new office", "Calculate statistical significance of A/B tests"),
    ("Respond to subpoenas", "Automate infrastructure with Terraform"),
    ("Draft employment agreements", "Troubleshoot VPN connection issues"),
    ("Conduct anti-money-laundering reviews", "Optimize slow database indexes"),
    ("Image new laptops for employees", "Argue motions in court"),
    ("Build recommendation models for e-commerce", "Maintain the litigation docket calendar"),
    ("Configure backup software for file servers", "Present findings to the board of directors"),
    ("Track contract renewal dates", "Fine-tune large language models"),
    ("Write incident response playbooks", "Transcribe attorney dictation"),
    ("Migrate on-premise workloads to Azure", "Interview witnesses for a lawsuit"),
    ("Log support tickets in ServiceNow", "Develop forecasting models for demand"),
    ("Audit access permissions for compliance", "Set up CI/CD pipelines in GitHub Actions"),
    ("Draft privacy policies", "Monitor network bandwidth usage"),
    ("Label training data for computer vision", "Negotiate settlement terms"),
    ("Maintain SQL Server high availability", "Proofread legal briefs"),
    ("Analyze customer churn with Python", "Install network cabling in a data center"),
    ("Coordinate e-discovery with vendors", "Build data warehouses in Snowflake"),
    ("Manage Windows Group Policy settings", "Draft cease and desist letters"),
    ("Evaluate model fairness and bias", "Replace toner in office printers"),
    ("Respond to security questionnaires from customers", "Prepare tax schedules for clients"),
    ("Supervise a team of help desk technicians", "Write Spark jobs for streaming data"),
    ("File trademark applications", "Harden server configurations against attacks"),
    ("Create data quality rules", "Represent clients at administrative hearings"),
    ("Configure load balancers", "Summarize medical records for personal injury cases"),
    ("Develop chatbots with NLP models", "Notarize legal documents"),
    ("Perform vulnerability scans with Nessus", "Prepare closing binders for real estate deals"),
    ("Create KPIs for marketing campaigns", "Rack and stack servers"),
    ("Draft board resolutions", "Monitor cloud costs and usage"),
    ("Onboard new hires with laptop setup", "Research securities regulations"),
    ("Build feature stores for ML", "Serve legal papers on defendants"),
    ("Manage DNS and DHCP servers", "Write audit reports on internal controls"),
    ("Translate business questions into SQL analyses", "Manage encryption keys"),
    ("Draft licensing agreements for software", "Restore deleted files from backups"),
    ("Run regression analyses in R", "Investigate insider threats"),
    ("Train staff on compliance policies", "Containerize applications with Docker"),
]


def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def role_id(rg):
    from app.main import repo
    ro = repo().roles()
    return ro.role_id[ro.role_group == rg].iloc[0]


def titles(c):
    rows = []
    for rg, ts in TITLES.items():
        for t in ts:
            top = c.post("/roles/match", json={"title": t}).json()["data"][0]["role_group"]
            rows.append({"role_group": rg, "title": t, "top1": top, "ok": top == rg})
    d = pd.DataFrame(rows)
    return {"n": len(d), "share_same": round(float(d.ok.mean()), 4), "threshold": TITLE_MIN,
            "pass": bool(d.ok.mean() >= TITLE_MIN), "misses": d[~d.ok][["title", "role_group", "top1"]].values.tolist()}


def duty_pairs():
    d = ROOT / "data/processed/tasks_v1"
    mg = pd.read_csv(d / "dedup_near_merges.csv", keep_default_na=False)
    m = pd.read_csv(d / "task_mentions.csv", keep_default_na=False, usecols=["task_statement_id", "canonical_key", "task",
                                                                           "role_group", "group_id"])
    first = m.sort_values("task_statement_id").drop_duplicates("canonical_key").set_index("canonical_key")
    mg = mg[mg.a.isin(first.index) & mg.b.isin(first.index)]
    mg = mg[first.task.reindex(mg.a).to_numpy() != first.task.reindex(mg.b).to_numpy()]
    smp = mg.sample(n=min(DUTY_PAIRS, len(mg)), random_state=SEED).reset_index(drop=True)
    return [{"a": first.task[x.a], "b": first.task[x.b], "a_key": x.a, "b_key": x.b, "role_group": first.role_group[x.a],
             "group_id": first.group_id[x.a]} for x in smp.itertuples()], len(mg)


def skill_ids(c, rid, iwa):
    d = c.post("/requirements/suggest", json={"role_id": rid, "iwa_ids": [iwa]}).json()["data"]
    need = {x["skill_id"] for x in d["needed_for_tasks"]}
    return need | {x["skill_id"] for x in d["common_for_role"]}, need


def jac(a, b):
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def duties(c):
    from app.main import embed, match_tasks, repo
    r = repo()
    pairs, pool = duty_pairs()
    same, held, js, jn = [], [], [], []
    for p in pairs:
        rid = role_id(p["role_group"])
        ta = c.post("/tasks/match", json={"text": p["a"], "role_id": rid}).json()["data"][0]["iwa_id"]
        tb = c.post("/tasks/match", json={"text": p["b"], "role_id": rid}).json()["data"][0]["iwa_id"]
        same.append(ta == tb)
        ex = frozenset([p["group_id"]])
        ha = match_tasks(r, embed(p["a"]), p["role_group"], 1, ex)[0]["iwa_id"]
        hb = match_tasks(r, embed(p["b"]), p["role_group"], 1, ex)[0]["iwa_id"]
        held.append(ha == hb)
        (sa, na), (sb, nb) = skill_ids(c, rid, ta), skill_ids(c, rid, tb)
        js.append(jac(sa, sb))
        if na or nb:
            jn.append(jac(na, nb))
    return {"pairs": len(pairs), "pool": pool, "seed": SEED,
            "top1_same_share": round(float(np.mean(same)), 4), "threshold": DUTY_MIN,
            "pass": bool(np.mean(same) >= DUTY_MIN),
            "held_out_top1_same_share": round(float(np.mean(held)), 4),
            "skill_list_mean_jaccard": round(float(np.mean(js)), 4), "jaccard_threshold": JACCARD_MIN,
            "jaccard_pass": bool(np.mean(js) >= JACCARD_MIN),
            "needed_only_mean_jaccard": round(float(np.mean(jn)), 4) if jn else None, "needed_only_pairs": len(jn)}


def control(c):
    diff = [c.post("/tasks/match", json={"text": a}).json()["data"][0]["iwa_id"] !=
            c.post("/tasks/match", json={"text": b}).json()["data"][0]["iwa_id"] for a, b in CONTROL]
    return {"pairs": len(CONTROL), "different_share": round(float(np.mean(diff)), 4), "threshold": CONTROL_MIN,
            "pass": bool(np.mean(diff) >= CONTROL_MIN),
            "same_pairs": [list(p) for p, d in zip(CONTROL, diff) if not d]}


def calls():
    return {"GET /roles": lambda c: c.get("/roles"),
            "GET /roles/{id}/tasks": lambda c: c.get("/roles/data-analyst/tasks", params={"seniority": "Entry level"}),
            "POST /roles/match": lambda c: c.post("/roles/match", json={"title": "Senior Data Engineer"}),
            "POST /tasks/match": lambda c: c.post("/tasks/match", json={"text": "Build ETL pipelines in Airflow",
                                                                          "role_id": "data-engineer"}),
            "POST /requirements/suggest": lambda c: c.post("/requirements/suggest", json={
                "role_id": "data-engineer", "iwa_ids": ["4.A.2.b.2.f", "4.A.3.b.2.f"]}),
            "GET /skills/{id}/why": lambda c: c.get("/skills/SKdb1dfd45b1/why", params={"role": "data-analyst"}),
            "GET /skills?q=": lambda c: c.get("/skills", params={"q": "sql"})}


def latency(c):
    out = {}
    for name, f in calls().items():
        assert f(c).status_code == 200, name
        ts = []
        for _ in range(20):
            t0 = time.perf_counter()
            f(c)
            ts.append((time.perf_counter() - t0) * 1000)
        out[name] = round(statistics.median(ts), 1)
    return {"median_ms": out, "threshold_ms": LATENCY_MS, "pass": all(v < LATENCY_MS for v in out.values())}


def main():
    c = client()
    M = {"titles": titles(c), "duties": duties(c), "control": control(c), "latency": latency(c)}
    (ROOT / "reports/integration/serving_checks.json").write_text(json.dumps(M, indent=1), encoding="utf-8")
    print(json.dumps(M, indent=1))


if __name__ == "__main__":
    main()
