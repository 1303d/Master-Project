# prompt v9a_cc: changes from v9 (written 2026-11-17, not run)

Inputs: prompts/skill_extraction_v9.txt, data/gold/LABELING_RULES_v5.md, docs/eval180/v9a_notes.md (a–m and the
Opus/Sonnet reviewer notes). `docs/eval180/review_notes_opus_sonnet.md` does not exist; Lochan's audit
(`lochan/reports/audit_dev_blind.csv`) has no decisions filled, so it added nothing. Output schema unchanged
(runner's strict JSON: skill, evidence, type). All new examples are invented; phrases of 2+ words were checked against
dev_150 and data/gold/*.csv (only generic skill labels such as "legal research" occur there). The surprise set was
not read.

| # | Change | Note |
|---|---|---|
| 1 | Removed `"build dashboards" -> "dashboard development"`; new rule 13: dashboards/reports/visualizations are outputs, label only the tool or method | a, j; aligns with rules v5 G1 |
| 2 | Rule 12 rewritten: routine duty = generic object + no tool/method/law; list of generic objects and banned words (reporting, coordination, calendaring, case file management, job monitoring, document preparation, equipment setup, vendor coordination) | b, e |
| 3 | Rule 21: no named law/standard/domain -> nothing ("legal requirements", "regulatory requirements", "company policies") | c, F1b |
| 4 | Rule 11: traits own rule; never rename a trait into a skill ("team player" -> not "teamwork"); stated ability still counts | d, R126-type error |
| 5 | Rule 14: vague objects/goals with no named technology ("work with servers", "risk mitigation plans") | f |
| 6 | Rule 4: no broadening; every content word of the label must be in the evidence | g, rules v5 D |
| 7 | Rule 3: hard 1–4 word noun phrase with two invented examples | h (Opus long labels) |
| 8 | Rule 15: roles / broad experience fields ("help desk experience", "paralegal-type work") -> nothing; tools inside still count | i |
| 9 | Rule 17: bare document types -> nothing; drafting a document -> "<document> drafting" | k |
| 10 | Rule 6: evidence must contain the label's words; method and tools in one sentence get separate evidence | l |
| 11 | Duty scan (19) keeps named methods the reviewers sometimes rejected but rules v5 count (requirements gathering, legal research, incident management) | m: reviewer verdicts stricter than the rules |
| 12 | Rules renumbered 1–23 in reading order (v9 had 17 after 12) | cosmetic |

Open points for the team:
- Rules v5 G3 labels "Prepare discovery responses and privilege logs" as `discovery responses; privilege logs`; v9a rule 17
  would give nothing for a bare document list and "<doc> drafting" for drafting. Align G3 if v9a is adopted.
- Reviewers marked some ESCO skills as duties (legal research, stakeholder management). v9a follows the rules, not
  those verdicts.
