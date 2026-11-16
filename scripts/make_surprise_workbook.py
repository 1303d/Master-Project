"""Task 5: data/eval/surprise_30_labelling.xlsx for Dhanush (kept out of git: data/eval/* is ignored).

Sheet "Label": posting_id, sector, title, description (contacts masked, same text the final run will see),
gold_skills / library_check / notes (blank). Sheet "Rules": condensed LABELING_RULES_v5.md.
Label BEFORE looking at any prompt output on these postings. Refuses to overwrite an existing workbook.
"""
import sys
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gold_tool import hide_contacts  # noqa: E402

E = ROOT / "data" / "eval"
OUT = E / "surprise_30_labelling.xlsx"

RULES = [
    ("Scope", "Label every skill the posting asks for, in the DESCRIPTION only (job title is never evidence). "
              "F5: also skills from another sector or out of IT scope (help-desk posting asks for Python -> Python)."),
    ("Label it", "Tools/software (Python, Westlaw, Active Directory); methods (statistical analysis, contract drafting); "
                 "knowledge areas (GDPR, TCP/IP, contract law); soft skills when asked (written communication); languages."),
    ("Do NOT label", "Degrees; years of experience; licences and certifications (CompTIA A+, Network+, Security+, CCNA, "
                     "CCNP, CISSP, CISM, ITIL Foundation, PMP, Series 7/63/66, bar admission, 'licensed in Texas'); "
                     "task-only duties; personality traits; benefits / company info; physical demands, schedules."),
    ("Writing", "1 skill per item; posting's wording and spelling; 1-4 words (keep full law/tool names); drop filler "
                "(strong, excellent, proficiency in, knowledge of, skills); once per posting; separate with ';'."),
    ("Duty skills", "Write as nouns: 'draft affidavits' -> affidavit drafting; 'build ETL pipelines' -> ETL pipelines. "
                    "A duty that names no tool/method/knowledge area is a task: skip it."),
    ("A. Atomic names", "Each named law, standard, tool separately (Okta; Jamf; Intune). 'Comply with X' -> X. Internal "
                        "tools count. Product the worker uses = tool; company only as employer/client/vendor = nothing. "
                        "Specific vs broad are different skills (GDPR != privacy frameworks)."),
    ("B. Duties", "Specialised duty -> underlying skill (configure firewall rules -> firewall configuration). Routine "
                  "duty -> nothing (reset passwords, attend court hearings, file records)."),
    ("C. Soft skills", "Only when stated as an ability or a clearly worded duty ('collaborate with data scientists' -> "
                       "collaboration). Never inferred from the role. Personality wording ('team player') = trait."),
    ("D. Rewriting", "Allowed: plural -> singular, drop filler, action -> skill noun. Not allowed: broader/narrower/"
                     "related concept (deploy models on SageMaker -> NOT 'MLOps')."),
    ("E. References", "ESCO/O*NET decide skill vs trait (Work Styles, ESCO attitudes = trait). Lightcast libraries "
                      "(sprint-5/*.xlsx) only to learn what an unfamiliar term IS; fill library_check (yes + row name). "
                      "Never copy library entries, never add skills the posting did not state."),
    ("F. Context", "Does the WORKER need it? 'Implement GDPR processes' -> GDPR; 'our GDPR-compliant platform' -> "
                   "nothing. 'Preferred' skills count. Generic 'all applicable laws' -> nothing; a named domain counts. "
                   "Never infer from sector/employer/title. Sector by worker's duties (F3). Unclear -> notes."),
    ("Worked example", "IT Support at a law firm: 'support 200 users on Windows 11 and Microsoft 365, administer Active "
                       "Directory, troubleshoot network issues. CompTIA A+ required. Strong customer service skills. "
                       "iManage preferred. Lift 40 lbs.' -> Windows 11; Microsoft 365; Active Directory; "
                       "troubleshooting; customer service; iManage"),
    ("Order of work", "Label each posting fully BEFORE looking at any LLM output on it. Full rules: "
                      "data/gold/LABELING_RULES_v5.md."),
]


def main():
    if OUT.exists():
        sys.exit(f"{OUT} exists: not overwriting (it may hold labels).")
    s = pd.read_csv(E / "surprise_30.csv", encoding="utf-8-sig").sort_values(["sector", "rank"])
    wb = Workbook()
    ws = wb.active
    ws.title = "Label"
    head = ["posting_id", "sector", "title", "description", "gold_skills", "library_check", "notes"]
    ws.append(head)
    for r in s.itertuples():
        ws.append([r.posting_id, r.sector, r.title, hide_contacts(r.description), "", "", ""])
    widths = dict(A=16, B=10, C=30, D=110, E=45, F=22, G=30)
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if c.row > 1 and c.column >= 5:
                c.fill = yellow
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "E2"
    rules = wb.create_sheet("Rules")
    rules.append(["Rule", "What it says (condensed from LABELING_RULES_v5.md)"])
    for r in RULES:
        rules.append(list(r))
    rules.column_dimensions["A"].width = 18
    rules.column_dimensions["B"].width = 120
    for row in rules.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for c in rules[1]:
        c.font = Font(bold=True)
    rules.freeze_panes = "A2"
    wb.save(OUT)
    print(f"wrote {OUT}: {len(s)} postings", s.sector.value_counts().to_dict())


if __name__ == "__main__":
    main()
