# Prompt v9a and rules v5.1 — changes from v9 / v5

Written by Claude, 2026-11-17, from the 11-bug review of v9, the v8/v9 and Opus/Sonnet blind reviews,
the reviewer notes, Lochan's audit (R1–R7) and Anthropic's prompting guidance (clear role and motivation,
XML sections, 3–5 diverse examples in `<example>` tags).
Model: claude-sonnet-5-5 (locked). Test plan: v9a vs v9 on the 150 dev postings only.

## Prompt changes

| # | Change | Source |
|---|---|---|
| 1 | "skills" removed only when a noun remains; "analytical skills" kept | bug 1; v8/v9 review (13 rows) |
| 2 | Routine-task list restored and extended: preparing reports, monthly reporting, report development, calendaring, schedule management, case file management, job monitoring, coordinate with vendors, document preparation, build dashboards | bug 2; both reviews; adjudication (R026, R028, R062) |
| 3 | Rule 9 example changed to "daily, weekly and monthly backups" (the old one implied reporting is a skill) | bug 3 |
| 4 | Agreements written in the drafting form, same as rules G3 | bug 4 |
| 5 | Dashboards: generic "build dashboards" is a task; named tool inside still counts ("build dashboards in Tableau" → Tableau) | bug 5; R001 unresolved → decided here |
| 6 | Generic law phrases → nothing: "legal requirements", "regulatory requirements", "federal, state, or local laws" | bug 6; v8/v9 review |
| 7 | Human languages typed as skill | bug 7; Lochan R3 |
| 8 | Traits added: adaptable/adaptability, work independently, eager listener; recruiting wording ("engage your critical thinking side") is nothing | bug 8; R047, R067 |
| 9 | Label length: core noun phrase example (ETL pipelines); full names of laws/standards/products kept | bug 9; Opus long labels; Lochan R2 |
| 10 | Evidence copied character for character; no "..." | bug 10; Lochan's Qwen finding; Haiku evidence errors |
| 11 | Rules renumbered in working order and grouped in XML sections | bug 11; Lochan R6 |
| 12 | **Decision:** general support / operations experience is a task; named tools and methods inside it count | Lochan R4; R080 |
| 13 | **Decision:** broad occupational experience ("paralegal work") is not a skill | R068 |
| 14 | Training/mentoring others is a skill ("mentor and train junior DBAs" → mentoring, training) | R013 (all 3 votes correct) |
| 15 | Document types the worker prepares are labelled (discovery responses, privilege logs) | R089 (vote correct), rules G3 |
| 16 | Background hosting is not a skill ("hosted on Google Cloud") | R088 note |
| 17 | Role sentence + why precision matters; 3 invented worked examples (IT, Legal, AI/Data) | Anthropic prompting guidance |

Examples are invented, not taken from any eval or gold posting.

## Matching edits to `LABELING_RULES_v5.md` → v5.1

Apply so that labellers and the prompt follow the same rules:
1. "How to write each skill" 4: add the "skills" exception (keep "analytical skills").
2. Add rule 12 from the prompt (time/scope variants → one item) to "How to write each skill" (Lochan R5).
3. Rule B table: add "Provide technical support to end users" → not a skill; "IT operations support experience in Linux and Windows" → `Linux; Windows`; "Mentor and train junior DBAs" → `mentoring; training`; "Build dashboards" → not a skill; "Build dashboards in Tableau" → `Tableau`.
4. Rule A: add "Experience in paralegal work" → nothing (broad occupation).
5. F1b: add "legal requirements", "regulatory requirements", "federal, state, or local laws" → nothing.
6. Rule E trait examples: add adaptability, eager listener.
7. G3: change "SaaS, NDA and vendor agreements" row to the drafting form (already so); keep "discovery responses; privilege logs".
8. Alias table: `HIPAA compliance` → `HIPAA` (Lochan R1).
9. Header: version 5.1, date, "rules A–F applied as written; G and the new B/F1b rows PROPOSED until the team confirms".

## Still open (not decided by v9a)

- R012: an item correct but with evidence not found as written; score skill and evidence separately later.
- R060: what the worker does with RFP/RFI/DDQs (needs the full posting).
- Formal team confirmation of A–G (Lochan's audit, section 1).

## Update 2026-11-17 (merged version: `skill_extraction_v9a_merged.txt`)

- **Leakage fixed.** Claude Code found about 10 rule examples copied word for word from dev postings (from the
  reviewed rows R013, R067, R068, R080 and others). Every rule example is now an invented phrase. The three worked
  examples were already invented. A mechanical check against dev_150 and surprise_30 must pass before any run.
- **Added from v9a_cc:** no renaming of traits into skills; vague objects → nothing; no broadening or narrowing,
  label key word must be in the evidence; separate evidence for a method and its tools; generic-object test for
  routine tasks; named methods such as requirements gathering and incident management.
- **Kept from v9 (v9a_cc had dropped them):** reset passwords, file and maintain records, work with large datasets.
- **Analytical:** "analytical mindset" = trait, "analytical skills" = skill (rule E split).
- **Decision — document types:** a document the worker drafts or prepares → "<document> drafting / preparation";
  a document type only mentioned → nothing. Rules v5.1 G3 must change "prepare discovery responses and privilege
  logs" → `discovery response preparation; privilege log preparation`.
