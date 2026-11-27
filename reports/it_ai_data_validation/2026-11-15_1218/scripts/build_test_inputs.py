"""Build the 20 test postings (10 IT, 10 AI/Data) for the v8 extraction test. Read-only on project data.

    .venv/bin/python reports/it_ai_data_validation/2026-11-15_1218/scripts/build_test_inputs.py

Real postings: DEV split only (data/gold/gold_split.csv split == dev). The script refuses any test posting.
Only 7 IT-duty and 3 AI/Data-duty postings exist in the 50 dev postings (raw Kaggle data is not on this machine),
so 3 IT + 7 AI/Data SYNTHETIC postings fill the gap. They are written by Claude, labelled synthetic, and come
with AI-REVIEWED EXPECTATIONS (Claude, written before any model run), not human gold.

Outputs (audit folder): test_inputs.jsonl, inputs/postings_for_runner.csv (n, posting_id, description)
"""
import hashlib
import json
from pathlib import Path

import pandas as pd

AUDIT = Path(__file__).resolve().parents[1]
ROOT = AUDIT.parents[2]
GOLD = ROOT / "data" / "gold"

# ---------------- real DEV postings, chosen by worker duties ----------------
REAL = [
    # (posting_id, sector, selection reason, case tags)
    ("li_3901945232", "IT", "Duties: build software that integrates AWS APIs (S3, DynamoDB, Lambda); backend developer.",
     ["tool_list", "required_vs_preferred", "certification_vs_capability", "trait_vs_soft_skill"]),
    ("li_3906221602", "IT", "Duties: audit IT infrastructure, applications, information security, third-party IT risk. "
     "IT audit by duties although the employer is a credit union.",
     ["laws_standards", "certification_vs_capability", "skills_in_duties", "generic_law_phrase"]),
    ("li_3886826327", "IT", "Duties: QA/test automation for web and mobile software (Selenium, Appium, Cypress).",
     ["tool_list", "skills_in_duties", "company_background", "trait_vs_soft_skill"]),
    ("li_3899523375", "IT", "Duties: MuleSoft API/integration development and deployment (title says Software Engineer).",
     ["tool_list", "skills_in_duties", "certification_vs_capability", "eeo_text"]),
    ("li_3902868050", "IT", "Duties: Windows server, Active Directory and Office 365 administration; end-user support.",
     ["tool_list", "certification_vs_capability", "trait_vs_soft_skill", "skills_in_duties"]),
    ("li_3901614633", "IT", "Duties: Go back-end development, AWS, Terraform, Docker/Kubernetes, CI/CD. Telemetry data "
     "collection is mentioned, but the work is software/infrastructure -> IT, not AI/Data.",
     ["tool_list", "trait_vs_soft_skill", "required_vs_preferred"]),
    ("li_3901699515", "IT", "Duties: .NET / BizTalk / Windows Server architecture and AWS migration.",
     ["tool_list", "skills_in_duties", "trait_vs_soft_skill"]),
    ("li_3900963551", "AI/Data", "Duties: data models in Snowflake, DBT transformations, ETL/ELT pipelines. Data engineering "
     "overlaps IT; assigned AI/Data because the work is data modelling and pipelines. The employer (biotech) is background.",
     ["tool_list", "skills_in_duties", "required_vs_preferred", "company_background", "trait_vs_soft_skill"]),
    ("li_3899527449", "AI/Data", "Duties: statistical models, regulatory impact and benefit-cost analysis (R, Python, SAS).",
     ["laws_standards", "skills_in_duties", "trait_vs_soft_skill", "tool_list"]),
    ("li_3899523363", "AI/Data", "Duties: ETL/DW, data lake modelling, data governance, BI (title Lead Data Analyst; the "
     "work is data engineering, overlaps IT; assigned AI/Data).",
     ["tool_list"]),
]

# ---------------- synthetic postings (Claude-written; expectations are AI-reviewed, not human gold) ----------------
SYN = [
    dict(posting_id="syn_it_01", sector="IT", title="Cloud Infrastructure Engineer (SYNTHETIC)",
         tags=["company_background", "certification_vs_capability", "tool_list", "routine_duty", "required_vs_preferred"],
         description=(
             "About us: Our SaaS platform runs on AWS and serves 2,000 hospitals. We are SOC 2 certified.\n"
             "What you will do: Administer our Azure environment, including AKS and Entra ID. Set up CI/CD pipelines in "
             "GitHub Actions. Write Terraform modules for new environments. Join the on-call rotation and work on "
             "assigned tickets. Follow ITIL 4 change management practices.\n"
             "Requirements: 4+ years of experience with Linux, Bash and PowerShell. Experience with Prometheus and "
             "Grafana. Strong troubleshooting skills.\n"
             "Preferred: AWS Certified Solutions Architect. Experience with Ansible.\n"
             "We are an equal opportunity employer."),
         expected=["Azure", "AKS", "Entra ID", "CI/CD", "GitHub Actions", "Terraform", "ITIL 4 change management",
                   "Linux", "Bash", "PowerShell", "Prometheus", "Grafana", "troubleshooting", "Ansible"],
         excluded=["AWS (only describes the platform; the AWS certification is not a skill)", "SOC 2 (company)",
                   "on-call rotation", "assigned tickets", "AWS Certified Solutions Architect"]),
    dict(posting_id="syn_it_02", sector="IT", title="Security Operations Analyst (SYNTHETIC)",
         tags=["laws_standards", "company_background", "certification_vs_capability", "trait_vs_soft_skill", "tool_list"],
         description=(
             "We are a payments company and we are SOC 2 certified.\n"
             "Responsibilities: Monitor alerts in Splunk and Microsoft Sentinel. Implement NIST 800-53 controls for new "
             "systems. Support PCI DSS audits by collecting evidence. Perform incident response and threat hunting. "
             "Write clear incident reports.\n"
             "Requirements: CISSP or Security+ certification required; able to perform log analysis. Knowledge of "
             "TCP/IP and firewalls. Calm under pressure and detail-oriented. Excellent written communication.\n"
             "Benefits: 401k, remote work."),
         expected=["Splunk", "Microsoft Sentinel", "NIST 800-53", "PCI DSS", "incident response", "threat hunting",
                   "log analysis", "TCP/IP", "firewalls", "written communication"],
         excluded=["SOC 2 (company)", "payments (industry)", "CISSP", "Security+", "calm under pressure (trait)",
                   "detail-oriented (trait)", "incident reports (routine duty; borderline)"]),
    dict(posting_id="syn_it_03", sector="IT", title="IT Support Technician (SYNTHETIC)",
         tags=["routine_duty", "skills_in_duties", "certification_vs_capability", "tool_list", "trait_vs_soft_skill"],
         description=(
             "Duties: Answer phones and log tickets in ServiceNow. Reset passwords in Active Directory. Image laptops with "
             "SCCM. Troubleshoot hardware and printer issues. Provide technical support to end users. Keep the "
             "equipment room clean.\n"
             "Requirements: CompTIA A+ certification required. Familiarity with Windows 11 and macOS. Customer service "
             "skills. Must be dependable and punctual. Able to lift 50 lbs."),
         expected=["ServiceNow", "Active Directory", "SCCM", "hardware troubleshooting", "Windows 11", "macOS",
                   "customer service"],
         excluded=["answering phones", "log tickets", "keep the equipment room clean", "CompTIA A+",
                   "dependable (trait)", "punctual (trait)", "lifting 50 lbs (physical)"],
         open=["technical support (rule B vs library: gold v2 omits it for a similar duty; proposed gold v3 adds it)",
               "printer troubleshooting (may merge with hardware troubleshooting)", "password reset (routine?)"]),
    dict(posting_id="syn_ai_01", sector="AI/Data", title="Machine Learning Engineer (SYNTHETIC)",
         tags=["tool_list", "skills_in_duties", "required_vs_preferred", "certification_vs_capability", "trait_vs_soft_skill",
               "absent_from_library"],
         description=(
             "Responsibilities: Train and evaluate deep learning models in PyTorch. Deploy models to production with "
             "Amazon SageMaker and track experiments in MLflow. Build feature pipelines with Feast. Run A/B tests to "
             "measure model impact.\n"
             "Requirements: Python, scikit-learn and SQL. Experience with Docker. Clear written communication.\n"
             "Preferred: AWS Certified Machine Learning - Specialty. Experience with LangGraph or DSPy.\n"
             "We want passionate self-starters who love to learn."),
         expected=["deep learning", "PyTorch", "model deployment", "Amazon SageMaker", "MLflow", "Feast", "A/B testing",
                   "Python", "scikit-learn", "SQL", "Docker", "written communication", "LangGraph", "DSPy"],
         excluded=["AWS Certified Machine Learning - Specialty", "passionate", "self-starter", "love to learn"],
         open=["model evaluation (from 'train and evaluate')", "feature pipelines", "experiment tracking"]),
    dict(posting_id="syn_ai_02", sector="AI/Data", title="Healthcare Data Scientist (SYNTHETIC)",
         tags=["laws_standards", "company_background", "skills_in_duties", "tool_list"],
         description=(
             "Our HIPAA-compliant analytics platform helps clinics reduce readmissions.\n"
             "You will: Build readmission prediction models with logistic regression and gradient boosting. Apply "
             "survival analysis to patient outcomes. Ensure all model training data is de-identified according to HIPAA. "
             "Present findings to clinical stakeholders.\n"
             "You have: R, Python and SQL. Knowledge of causal inference. Experience with Epic Clarity data is a plus."),
         expected=["logistic regression", "gradient boosting", "survival analysis", "HIPAA", "R", "Python", "SQL",
                   "causal inference", "Epic Clarity"],
         excluded=["HIPAA-compliant analytics platform (product background; HIPAA is still kept from the worker duty)",
                   "readmissions (business goal)"],
         open=["de-identification", "predictive modeling", "presentation skills (from 'present findings')"]),
    dict(posting_id="syn_ai_03", sector="AI/Data", title="Business Intelligence Analyst (SYNTHETIC)",
         tags=["tool_list", "company_background", "trait_vs_soft_skill", "required_vs_preferred"],
         description=(
             "We are a leader in the retail industry with 300 stores.\n"
             "Requirements: Build dashboards in Tableau and Power BI. Write DAX measures and SQL queries. Experience "
             "with Looker or Qlik Sense preferred. Knowledge of retail merchandising metrics. Strong stakeholder "
             "management. Highly detail-oriented and a self-motivated team player.\n"
             "Bachelor's degree in a quantitative field. 3+ years of experience."),
         expected=["Tableau", "Power BI", "DAX", "SQL", "Looker", "Qlik Sense", "retail merchandising metrics",
                   "stakeholder management"],
         excluded=["retail industry", "detail-oriented", "self-motivated", "Bachelor's degree", "3+ years"],
         open=["dashboards / dashboard development (from 'Build dashboards')", "team player (trait vs teamwork)"]),
    dict(posting_id="syn_ai_04", sector="AI/Data", title="LLM Applications Engineer (SYNTHETIC)",
         tags=["tool_list", "laws_standards", "company_background", "absent_from_library", "skills_in_duties"],
         description=(
             "We are SOC 2 certified and our platform runs on Google Cloud.\n"
             "Responsibilities: Build retrieval-augmented generation (RAG) pipelines with LangChain and pgvector. "
             "Evaluate LLM outputs with Ragas. Write prompt templates and run prompt engineering experiments. "
             "Document model risks in line with the EU AI Act. Fine-tune open models with LoRA.\n"
             "Requirements: Python, FastAPI, and vector databases (Pinecone or Weaviate)."),
         expected=["retrieval-augmented generation", "LangChain", "pgvector", "Ragas", "prompt engineering",
                   "EU AI Act", "LoRA", "Python", "FastAPI", "vector databases", "Pinecone", "Weaviate"],
         excluded=["SOC 2 (company)", "Google Cloud (describes the platform only)"],
         open=["fine-tuning", "LLM evaluation"]),
    dict(posting_id="syn_ai_05", sector="AI/Data", title="Data Associate - zero-skill case (SYNTHETIC)",
         tags=["zero_skills", "company_background", "certification_vs_capability", "trait_vs_soft_skill"],
         description=(
             "Join our AI-first company! We build machine learning products for banks and insurers, and our data "
             "platform processes billions of records every day.\n"
             "Requirements: Bachelor's degree. Google Data Analytics Certificate required. 2+ years of experience. "
             "Must be self-motivated, passionate and detail-oriented.\n"
             "Schedule: Monday to Friday. Benefits: 401k match, health insurance, free lunch.\n"
             "We are an equal opportunity employer."),
         expected=[],
         excluded=["machine learning (company product)", "Google Data Analytics Certificate", "Bachelor's degree",
                   "self-motivated", "passionate", "detail-oriented", "banks/insurers (industry)"]),
    dict(posting_id="syn_ai_06", sector="AI/Data", title="Streaming Data Engineer (SYNTHETIC)",
         tags=["tool_list", "laws_standards", "certification_vs_capability", "skills_in_duties", "scope_repetition"],
         description=(
             "Responsibilities: Build streaming pipelines with Apache Kafka and Spark Structured Streaming. Orchestrate "
             "batch jobs in Airflow and model data with dbt. Implement data retention and deletion workflows to meet "
             "GDPR. Run daily, weekly and monthly data quality checks with Great Expectations.\n"
             "Requirements: Scala or Python; hands-on Databricks experience. Databricks Certified Data Engineer "
             "Associate preferred. Problem-solving skills."),
         expected=["Apache Kafka", "Spark Structured Streaming", "Airflow", "dbt", "GDPR", "data quality checks",
                   "Great Expectations", "Scala", "Python", "Databricks", "problem-solving"],
         excluded=["Databricks Certified Data Engineer Associate", "weekly/monthly data quality checks (rule 12: one item)"],
         open=["data modeling (from 'model data with dbt')", "streaming pipelines", "data retention"]),
    dict(posting_id="syn_ai_07", sector="AI/Data", title="Biostatistician (SYNTHETIC)",
         tags=["laws_standards", "tool_list", "skills_in_duties", "absent_from_library", "certification_vs_capability"],
         description=(
             "Responsibilities: Perform power calculations for clinical trials. Fit mixed-effects models in SAS and R. "
             "Prepare analysis datasets following CDISC SDTM and ADaM standards. Ensure electronic records comply "
             "with 21 CFR Part 11.\n"
             "Requirements: PhD in Biostatistics. Accredited Professional Statistician (PStat) preferred. Knowledge of "
             "Bayesian methods."),
         expected=["power calculations", "mixed-effects models", "SAS", "R", "CDISC SDTM", "ADaM", "21 CFR Part 11",
                   "Bayesian methods"],
         excluded=["PhD in Biostatistics", "PStat (certification)", "clinical trials (setting; borderline)"],
         open=["analysis datasets"]),
]


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def main():
    split = pd.read_csv(GOLD / "gold_split.csv", encoding="utf-8-sig")
    test = set(split.loc[split.split == "test", "posting_id"])
    dev = pd.read_csv(GOLD / "gold_postings_dev.csv", encoding="utf-8-sig").set_index("posting_id")
    recs = []
    for pid, sector, reason, tags in REAL:
        if pid in test:
            raise SystemExit(f"{pid} is a TEST posting: refused")
        r = dev.loc[pid]
        recs.append({"posting_id": pid, "source": "real_dev", "sector": sector, "title": r.title,
                     "company_name": None if pd.isna(r.company_name) else r.company_name, "selection_reason": reason,
                     "case_tags": tags, "description": r.description, "text_sha256": sha(r.description),
                     "expectation_type": "human gold (data/gold/gold_labels_v2.csv; v1 and proposed v3 also scored)"})
    for s in SYN:
        recs.append({"posting_id": s["posting_id"], "source": "synthetic", "sector": s["sector"], "title": s["title"],
                     "company_name": None, "selection_reason": "synthetic: no further dev postings of this sector",
                     "case_tags": s["tags"], "description": s["description"], "text_sha256": sha(s["description"]),
                     "expectation_type": "AI-reviewed expectation (Claude, written before the model run; not human gold)",
                     "ai_expected_skills": s["expected"], "ai_expected_exclusions": s["excluded"],
                     "ai_open_items_not_scored": s.get("open", [])})
    assert len({r["posting_id"] for r in recs}) == 20
    assert sum(r["sector"] == "IT" for r in recs) == 10 and sum(r["sector"] == "AI/Data" for r in recs) == 10
    with (AUDIT / "test_inputs.jsonl").open("w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (AUDIT / "inputs").mkdir(exist_ok=True)
    pd.DataFrame([{"n": i, "posting_id": r["posting_id"], "description": r["description"]} for i, r in enumerate(recs, 1)]
                 ).to_csv(AUDIT / "inputs" / "postings_for_runner.csv", index=False)
    print(pd.DataFrame(recs).groupby(["sector", "source"]).size().to_string())


if __name__ == "__main__":
    main()
