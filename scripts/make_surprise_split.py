"""Surprise set: 3 labelling workbooks of 10 postings (Dhanush, Priyanka, Lochan). Kept out of git (data/eval/*).

  python scripts/make_surprise_split.py

Split: each sector shuffled (seed 21), sectors concatenated, postings dealt round-robin -> 10 per person, 3-4 per
sector each. Sheet "Label": row 1 = instruction note, row 2 = header (posting_id, sector, title, description,
gold_skills, library_check, notes); description = the masked text the final run will see. Sheet "Rules": condensed
LABELING_RULES_v5.1.md + v9a decisions. Refuses to overwrite an existing workbook (it may hold labels).
Scored later by: python src/evaluate.py --allow-surprise --run <run folder>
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
PEOPLE = ["Dhanush", "Priyanka", "Lochan"]
SEED = 21
NOTE = "Label by hand from the posting text only. No AI tools, no model output."
HEAD = ["posting_id", "sector", "title", "description", "gold_skills", "library_check", "notes"]

RULES = [
    ("Scope", "Label every skill the posting asks for, from the DESCRIPTION only (the job title is never evidence). "
              "Also skills from another sector (a help-desk posting that asks for Python -> Python)."),
    ("Label it", "Tools/software (Python, Westlaw, Active Directory); methods (statistical analysis, contract drafting); "
                 "knowledge areas (GDPR, TCP/IP, contract law); soft skills when stated (written communication); "
                 "human languages (Spanish)."),
    ("Do NOT label", "Degrees; years of experience; licences and certifications, also when they do not say 'certified' "
                     "(CompTIA A+, Security+, CCNA, CISSP, ITIL Foundation, PMP, Series 7, bar admission, 'licensed in "
                     "Texas'); routine duties; personality traits (team player, attention to detail, adaptability, "
                     "self-starter); benefits, company info, physical demands, schedules, travel."),
    ("Writing", "One skill per item; the posting's own wording and spelling; 1-4 words (keep full names of laws, "
                "standards, products); drop filler (strong, excellent, proficiency in, knowledge of). Drop 'skills' only "
                "when a noun remains ('communication skills' -> communication; 'analytical skills' stays). Each skill "
                "once per posting; time/scope variants of one skill are one item ('daily, weekly and monthly backups' -> "
                "daily backups). Separate items with ';'. A posting with no skills: write '-' (never leave it blank)."),
    ("Duty skills", "Write as nouns: 'draft affidavits' -> affidavit drafting; 'configure firewall rules' -> firewall "
                    "configuration. A duty that names no tool, method, law or knowledge area is a task: skip it."),
    ("A. Atomic names", "Each named law, standard or tool separately (Okta; Jamf; Intune). 'Comply with X' -> X. "
                        "Internal tools count. A product the worker uses = tool; a company only as employer/client/vendor "
                        "= nothing. Specific and broad are different skills (GDPR != privacy frameworks)."),
    ("B. Duties", "Specialised duty -> its skill. Routine duty -> nothing (reset passwords, attend court hearings, file "
                  "records, calendaring, preparing reports, coordinate with vendors). 'Build dashboards' -> nothing; "
                  "'build dashboards in Tableau' -> Tableau. Mentoring/training others counts (mentoring; training)."),
    ("C. Soft skills", "Only when stated as an ability or a clearly worded duty ('collaborate with data scientists' -> "
                       "collaboration). Never from the role. Personality or recruiting wording = nothing."),
    ("D. Rewriting", "Allowed: plural -> singular, drop filler, action -> skill noun. Not allowed: a broader, narrower or "
                     "related concept ('deploy models on SageMaker' -> SageMaker, NOT 'MLOps')."),
    ("E. References", "ESCO / O*NET decide skill vs trait. Lightcast libraries (sprint-5/*.xlsx) only to learn what an "
                      "unfamiliar term IS; then fill library_check (yes + row name). Never copy library entries."),
    ("F. Context", "Does the WORKER need it? 'Implement GDPR processes' -> GDPR; 'our GDPR-compliant platform' -> nothing. "
                   "'Preferred' skills count. 'All applicable laws', 'legal requirements', 'regulatory requirements' -> "
                   "nothing; a named domain counts (data privacy laws). Never infer from sector, employer or title. "
                   "Read by the worker's duties (an IT technician at a law firm is an IT job). Unclear -> notes."),
    ("v9a decisions", "General support or operations experience -> nothing ('provide technical support to end users'). "
                      "Broad occupational experience -> nothing ('experience in paralegal work'). Named tools or methods "
                      "inside such phrases still count ('help desk experience with Zendesk' -> Zendesk). A document the "
                      "worker drafts or prepares -> '<document> drafting' / '<document> preparation' ('draft motions' -> "
                      "motion drafting; 'prepare privilege logs' -> privilege log preparation); a document type only "
                      "mentioned -> nothing. 'analytical skills' is kept as written."),
    ("Order of work", "Label each posting fully by hand. No AI tools, no model output, no LLM suggestions. Full rules: "
                      "data/gold/LABELING_RULES_v5.1.md."),
]


def book(rows, path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Label"
    ws.append([NOTE])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(HEAD))
    ws["A1"].font = Font(bold=True, color="C00000", size=12)
    ws.append(HEAD)
    for r in rows.itertuples():
        ws.append([r.posting_id, r.sector, r.title, hide_contacts(r.description), "", "", ""])
    for col, w in dict(A=16, B=10, C=30, D=110, E=45, F=22, G=30).items():
        ws.column_dimensions[col].width = w
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if c.row > 2 and c.column >= 5:
                c.fill = yellow
    for c in ws[2]:
        c.font = Font(bold=True)
    ws.freeze_panes = "E3"
    rules = wb.create_sheet("Rules")
    rules.append(["Rule", "What it says (condensed from LABELING_RULES_v5.1.md and the v9a decisions)"])
    for r in RULES:
        rules.append(list(r))
    rules.column_dimensions["A"].width = 18
    rules.column_dimensions["B"].width = 120
    for row in rules.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for c in rules[1]:
        c.font = Font(bold=True)
    wb.save(path)


def main():
    outs = {p: E / f"surprise_labelling_{p}.xlsx" for p in PEOPLE}
    if any(o.exists() for o in outs.values()):
        sys.exit("a surprise_labelling_*.xlsx exists: not overwriting (it may hold labels).")
    s = pd.read_csv(E / "surprise_30.csv", encoding="utf-8-sig")
    order = pd.concat(g.sample(frac=1, random_state=SEED) for _, g in s.groupby("sector")).reset_index(drop=True)
    order["who"] = [PEOPLE[i % 3] for i in range(len(order))]
    for p, path in outs.items():
        rows = order[order.who == p].sort_values(["sector", "posting_id"])
        book(rows, path)
        print(f"{path.name}: {len(rows)} postings {rows.sector.value_counts().to_dict()}")
    order[["posting_id", "sector", "who"]].to_csv(E / "surprise_assignment.csv", index=False)


if __name__ == "__main__":
    main()
