"""Turn workbook_findings_raw.csv (script output) into the reviewable files. Run after audit_workbooks.py.

    .venv/bin/python reports/it_ai_data_validation/2026-11-15_1218/scripts/curate_workbook_findings.py

- Heuristic hits that a read of the name shows are false positives are moved to workbook_heuristic_dismissed.csv
  with the reason (e.g. "HPE Integrity Servers" matched the trait word "integrity").
- Manually reviewed candidates (Claude's reading of names/notes, NOT a human decision) are added by name and
  their row numbers are looked up from the workbook, so every finding keeps file + original row.
- Bulk metadata gaps (blank lightcast_type, blank URL, rule column pattern) go to workbook_metadata_gaps.csv.
Proposed decisions are suggestions; nothing is applied to the workbooks.
"""
from pathlib import Path

import pandas as pd

AUDIT = Path(__file__).resolve().parents[1]
IT, AI = "lightcast_reference_library_IT.xlsx", "lightcast_reference_library_AI_Data.xlsx"
REVIEWED = "semantic: AI-reviewed candidate (Claude; needs human decision)"
MECH = "mechanical: confirmed"

raw = pd.read_csv(AUDIT / "workbook_findings_raw.csv")
rows = pd.read_csv(AUDIT / "workbook_rows.csv")

# ---- 1. heuristic hits dismissed after reading the name (kept for transparency) ----
DISMISS = {
    "yes_trait_like": "false positive: 'integrity'/'resilient'/'initiative'/'confidence'/'patient' is part of a product, "
                      "data or statistics term, not a trait",
    "yes_certification_like": "false positive: MCP = Unisys/Burroughs OS or Model Context Protocol; 'Credential "
                              "Manager/Providers' and 'License Verification Systems' are tools",
    "yes_generic": "false positive: 'Mathematics' and 'Statistics' are knowledge areas (rule table: knowledge areas count)",
    "cert_name_skill_like": "false positive: every name is a certificate or endorsement title",
    "cert_unverified": "replaced by the full list of 118 'name does not say so' rows below (check type on Lightcast)",
}
KEEP_INDUSTRY = {"Telecommunications"}
KEEP_LAW = {"Database Directive", "AI-Based Legal Compliance"}
LAW_FP = "false positive: technical/protocol standard (SQL, CAN bus, PCI bus, character sets) or a statistics term, not a law"
IND_FP = "false positive: 'industry'/'sector' is part of a technical name (ISA bus, boot sector, CRISP-DM)"

dismissed, kept = [], []
for r in raw.to_dict("records"):
    c = r["check"]
    if c in DISMISS:
        dismissed.append({**r, "dismiss_reason": DISMISS[c]})
    elif c == "yes_industry_like" and r["skill"] not in KEEP_INDUSTRY:
        dismissed.append({**r, "dismiss_reason": IND_FP})
    elif c == "yes_law_standard" and r["skill"] not in KEEP_LAW:
        dismissed.append({**r, "dismiss_reason": LAW_FP})
    else:
        kept.append(r)
kept = pd.DataFrame(kept)

# ---- 2. bulk metadata gaps -> separate file ----
BULK = {"missing_type", "missing_url"}
gaps = kept[kept.check.isin(BULK)].copy()
kept = kept[~kept.check.isin(BULK)].copy()
# rule column: the file maps decisions to rules by pattern (depends -> 'A' even for generic terms; A = laws/tools/industries)
pat = rows[(rows.counts_under_our_rules == "depends on context") & (rows.rule == "A") &
           ~rows.note.fillna("").str.contains(r"law|standard|framework|policy", case=False)]
gaps = pd.concat([gaps, pd.DataFrame([{
    "filename": r.filename, "sheet": "Library", "original_row": r.row, "skill": r.skill_name,
    "current_decision": r.counts_under_our_rules, "check": "rule_column_pattern",
    "issue": f"rule 'A' cited, but the note describes a different case: {str(r.note)[:80]}",
    "proposed_decision": "", "reason": "rule A covers named laws/standards/tools and industries; generic terms fit rule B/D",
    "review_status": REVIEWED, "priority": "low"} for r in pat.itertuples()])])

# ---- 3. manually reviewed candidates ----
def find(f, name):
    hit = rows[(rows.filename == f) & (rows.skill_name == name)]
    if len(hit) != 1:
        raise SystemExit(f"{f}: '{name}' found {len(hit)} times")
    return hit.iloc[0]

MANUAL = [
    # (file, names, issue, proposed, reason, priority)
    (IT, ["Computer Terminals", "Handheld PC", "HP Compaq TC1100", "IBM Personal Computer/AT", "IBM Personal System/2",
          "Office Equipment", "Personal Computers", "Personal Digital Assistant", "Tablets", "Mobile Devices"],
     "device noun marked yes, while sibling devices in the same sub-category (Mobile Phones, Apple IPad, Keypad, Stylus, "
     "Trackpad, Calculators) are 'depends on context'", "depends on context",
     "same kind of item, two decisions; a device is a skill only when the worker supports/repairs/uses it as a stated "
     "requirement (v8 rule 13)", "medium"),
    (IT, ["Keypress", "Mousemove"], "UI/event noun marked yes; siblings Keyboard Layout, Desktop Shortcut are 'depends'",
     "depends on context", "generic term, usually part of a larger skill (the file's own 'Generic term' note)", "low"),
    (IT, ["Information Technology Enabled Service (ITES)"], "an industry/service-sector label marked yes",
     "no: industry", "rule A / v8 rule 10: an industry on its own is not a skill; sibling 'Information Technology & "
     "Computing Services' is already 'depends on context'", "medium"),
    (IT, ["Telecommunications"], "industry name on its own marked yes", "depends on context",
     "v8 rule 10: include a field only when the posting asks for knowledge of it", "medium"),
    (IT, ["Information Technology Outsourcing"], "business model marked yes", "depends on context",
     "a skill only when the worker manages outsourcing; otherwise company description (v8 rule 13)", "low"),
    (IT, ["Digital Transformation"], "often company-description wording, marked yes", "depends on context",
     "same reasoning the AI/Data file uses for 'AI Innovation' / 'AI Adoption' (depends on context)", "medium"),
    (IT, ["ITIL 4", "Microsoft Operations Framework", "The Open Group Architecture Framework (TOGAF)", "Zachman Framework"],
     "method framework marked 'depends on context', while related items are 'yes' (ITIL Security Management, "
     "IT Service Management, Enterprise Architecture Framework, Service Delivery Framework)", "yes",
     "RECOMMENDATION (not documented policy): treat method frameworks as methods (v8 'methods and techniques'); keep "
     "'depends on context' for compliance standards (ISO/IEC 27001, NIST 800-53, FedRAMP, FISMA, CMMC). Team to decide", "medium"),
    (IT, ["Cybersecurity Ethic and Legal Framework"], "a legal framework marked yes", "depends on context",
     "Read me: 'depends on context = e.g. a law or standard'; siblings FISMA/NIST are 'depends'", "medium"),
    (IT, ["Data Privacy", "Information Privacy"], "law-adjacent knowledge area marked yes; frequently employer text "
     "('we take data privacy seriously')", "depends on context", "v8 rule 13 context check; F1 (proposed)", "low"),
    (IT, ["Database Directive"], "probably the EU Database Directive (a law) marked yes", "depends on context",
     "Read me: laws are 'depends on context'; confirm on the Lightcast page what the item is", "medium"),
    (IT, ["Technical Support", "Technical Assistance", "User Assistance", "Help Desk Support", "Desktop Support"],
     "support duty phrase marked yes; human gold v2 does NOT label 'technical support' for dev posting li_3902868050 "
     "('Provide technical support and guidance to end-users'), proposed gold v3 adds it", "depends on context",
     "policy ambiguity between rule B (duty naming no method) and the library; team must decide one treatment", "high"),
    (IT, ["Typing"], "routine-task-like item marked yes", "depends on context",
     "counts when the posting asks for typing ability; never from a duty such as 'type letters' (v8 rule 9)", "low"),
    (IT, ["Digital Citizenship"], "values/education concept marked yes", "depends on context",
     "rarely a worker requirement in IT postings", "low"),
    (IT, ["Dead Reckoning"], "navigation skill filed under Basic Technical Knowledge", "",
     "decision 'yes' is fine; outside IT scope, note only", "low"),
    (AI, ["Artificial General Intelligence", "Artificial Consciousness"], "often mission/company wording ('building AGI'), "
     "marked yes", "depends on context", "same reasoning the file uses for 'AI Innovation' (depends on context, rule F)", "low"),
    (AI, ["Responsible AI", "Ethical AI"], "often company-values wording, marked yes", "depends on context",
     "skill when the worker must implement it; background when it describes the company (v8 rule 13)", "low"),
    (AI, ["AI in Patient Services", "AI in Diagnostics", "AI in EHR Systems", "AI-Driven Treatment Planning Algorithm"],
     "domain application that often describes the product, marked yes", "depends on context",
     "v8 rule 13: 'Build features for our HIPAA-compliant app' -> nothing; product description is not a skill", "low"),
    (AI, ["AI-Based Legal Compliance"], "compliance item marked yes", "depends on context",
     "Read me: laws/standards are 'depends on context'", "low"),
    (AI, ["Customer Centricity"], "'no: trait' cites rule E, which needs a match in O*NET Work Styles or ESCO transversal "
     "attitudes", "", "data/reference/ (ESCO/O*NET files) is not on this machine, so the rule-E match could not be checked", "low"),
    (AI, ["Intertec Superbrain"], "a 1980s microcomputer filed under AI Strategy", "", "decision harmless; misfiled, note only", "low"),
]
manual = []
for f, names, issue, proposed, reason, prio in MANUAL:
    for n in names:
        r = find(f, n)
        manual.append({"filename": f, "sheet": "Library", "original_row": int(r.row), "skill": n,
                       "current_decision": r.counts_under_our_rules, "check": "manual_review", "issue": issue,
                       "proposed_decision": proposed, "reason": reason, "review_status": REVIEWED, "priority": prio})
# all 'certification (name does not say so)' rows: confirm type on Lightcast (IT decisions are unreviewed)
for r in rows[rows.note.fillna("").str.contains("name does not say so")].itertuples():
    manual.append({"filename": r.filename, "sheet": "Library", "original_row": int(r.row), "skill": r.skill_name,
                   "current_decision": r.counts_under_our_rules, "check": "cert_type_unverified",
                   "issue": "certification decision rests on Claude's knowledge that the name is a credential; "
                            "lightcast_type was filled by the same pass, so it is not independent evidence",
                   "proposed_decision": "", "reason": "spot-read: all names look like real credentials; confirm the "
                   "Lightcast type on the page", "review_status": REVIEWED, "priority": "low"})

manual_keys = {(m["filename"], m["original_row"]) for m in manual}
kept = kept[[(f, r) not in manual_keys for f, r in zip(kept.filename, kept.original_row)]]  # manual entry wins
final = pd.concat([kept.assign(review_status=kept.review_status.replace(
    {"semantic: candidate (needs human review)": REVIEWED})), pd.DataFrame(manual)], ignore_index=True)
order = {"high": 0, "medium": 1, "low": 2}
final = final.sort_values(["priority", "filename", "original_row"], key=lambda s: s.map(order) if s.name == "priority" else s)
cols = ["filename", "sheet", "original_row", "skill", "current_decision", "issue", "proposed_decision", "reason",
        "review_status", "priority", "check"]
final[cols].to_csv(AUDIT / "workbook_findings.csv", index=False)
gaps[cols].to_csv(AUDIT / "workbook_metadata_gaps.csv", index=False)
pd.DataFrame(dismissed).to_csv(AUDIT / "workbook_heuristic_dismissed.csv", index=False)
print(final.groupby(["filename", "priority", "check"]).size().to_string())
print("metadata gaps:", gaps.groupby(["filename", "check"]).size().to_dict())
print("dismissed heuristic hits:", len(dismissed))
