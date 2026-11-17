# Gold Set Labeling Rules (Section B — Skills) — 3-sector version

Version 5.1, 2026-11-17 (v5 of 2026-11-15 is kept as `LABELING_RULES_v5.md`). Matches prompt v9a.
Rules A–F are applied as written; G and the new rows added in v5.1 to B and F1b are **PROPOSED** until the team
confirms them.

Applies to the new gold set: AI/Data, IT and Legal only (~33 postings each).
Rules A–F carry over from the 8-sector version (team decisions of 2026-10-07 to 2026-11-04).
Rule E is updated for the Lightcast library. Rule G is rewritten for the 3 sectors and is **PROPOSED**
until the team confirms it. Changes from version 4 are listed at the end.

Read these before you label. Everyone must follow the same rules.

## What counts as a skill

A skill is something a person can **know** or **do** that the job asks for.

| Label it | Example |
|---|---|
| Tools and software | Python, SQL, Tableau, Active Directory, Westlaw |
| Methods and techniques | statistical analysis, agile, network troubleshooting, contract drafting |
| Knowledge areas | contract law, data privacy, TCP/IP, GDPR |
| Soft skills | written communication, negotiation, collaboration |
| Languages | Spanish |

## What does NOT count

| Do not label | Why | Example |
|---|---|---|
| Degrees | Qualification | "JD required", "Bachelor's in Computer Science" |
| Years of experience | A quantity | "5+ years" → label only the skill after it |
| Licences and certifications | Qualification | "bar admission", "CompTIA Security+", "AWS Certified Solutions Architect" |
| Task-only duties | Section A's job | "attend team meetings", "work assigned tickets" |
| Personality traits | Rule E | "self-starter", "attention to detail" |
| Benefits, company info | Not a requirement | "401k", "fast-paced environment" |

**Certifications that do not say "certified".** Many credentials are written as a plain name. They are
still certifications and get no label: CompTIA A+, Network+, Security+; CCNA, CCNP; CISSP, CISM; ITIL
Foundation (the exam); LPIC; PMP; FINRA Series 7, 63, 66; bar admission or "licensed in Texas". If the
posting also asks for the ability, label the ability ("Security+ required; experience hardening Windows
servers" → `Windows server hardening`). When you are not sure whether a name is a credential, check the
Lightcast library (rule E).

## How to write each skill

1. One skill per item. "Python and SQL" → `Python; SQL`
2. Use the posting's wording. Do not rename or "improve" it. Keep the posting's spelling; the alias table
   fixes typos and synonyms later.
3. Short labels of 1–4 words. Keep the full name of a tool, law or concept when shortening would change its
   meaning (`Computer Fraud and Abuse Act`, not `Fraud Act`).
4. Remove filler: "strong", "excellent", "proficiency in", "knowledge of", "skills". Remove "skills" only when a
   noun remains ("communication skills" → `communication`); keep it when only an adjective would remain
   ("analytical skills" stays `analytical skills`). *(v5.1)*
5. The same skill repeated with only a time or scope word changed is one item, named with the first variant:
   "daily, weekly and monthly backups" → `daily backups`. Different methods or tools stay apart even if they share
   words. Do not invent a combined name the posting does not use. *(v5.1, Lochan R5)*
6. Label each skill once per posting. Do not merge different skills because they are related (`SQL` and
   `database management` stay two).
7. Duty skills are written as nouns: "draft affidavits" → `affidavit drafting`; "build ETL pipelines" →
   `ETL pipelines`; "harden servers" → `server hardening`.
8. Separate skills with `;` in the `gold_skills` column.

## Where to look

Read the **whole** description, but only the description: the job title is never evidence.

**Duties:** a duty that **names** a tool, method or knowledge area is labelled. A duty that names none is a
task: skip it, and do not invent the skill it implies.

## A. Named laws, standards and tools are atomic

Label each one separately when the posting asks for knowledge of it or ability to use it.
- "Experience with Okta, Jamf and Intune" → `Okta; Jamf; Intune`
- "Knowledge of GDPR and CCPA" → `GDPR; CCPA`
- "Experience with privacy frameworks" (no names) → `privacy frameworks`
- "Experience in paralegal work" → nothing (broad occupation, not a skill) *(v5.1, R068)*
- "Comply with X" → label only X (SkillSpan rule).
- Internal or unfamiliar tools are labelled too (no exception for names you do not recognise).
- Keep the meaning of the phrase:

  | Posting wording | Label |
  |---|---|
  | "Knowledge of HIPAA" | `HIPAA` |
  | "HIPAA compliance experience" | `HIPAA compliance` |
  | "Ensure systems meet HIPAA requirements" | `HIPAA` |
  | "HIPAA certification preferred" | nothing (certification) |
  | "Our HIPAA-compliant platform" | nothing (describes the product) |

- **Company names vs product names.** A product or platform the worker uses is a tool (`ServiceNow`,
  `Splunk`, `Snowflake`). A company named only as the employer, client or vendor is nothing. When a posting
  uses a company name to mean its product ("experience with SolarWinds"), label it as written.
- **Do not infer from the job title or the sector.**
- A specific item and a broad one are different skills ("GDPR" ≠ "privacy frameworks").

## B. Specialised duties → the underlying skill

| Posting wording | Label |
|---|---|
| Develop data models | `data modeling` |
| Configure firewall rules | `firewall configuration` |
| Draft settlement agreements | `settlement agreement drafting` |
| Troubleshoot data pipelines | `troubleshooting` |
| Reset user passwords | not a skill (routine) |
| Provide technical support to end users | not a skill (general support) *(v5.1)* |
| IT operations support experience in Linux and Windows | `Linux; Windows` (named tools inside general experience) *(v5.1, R080)* |
| Mentor and train junior DBAs | `mentoring; training` *(v5.1, R013)* |
| Build dashboards | not a skill (output, no tool named) *(v5.1)* |
| Build dashboards in Tableau | `Tableau` *(v5.1)* |
| Attend court hearings | not a skill (routine) |
| File and maintain records | not a skill |

Test: does the phrase name a specific ability, method, tool or knowledge area, or does it only describe
something the employee does?

## C. Soft skills only when the posting asks for them

Accept a soft skill when the wording states it as an ability or a clearly worded duty, anywhere in the
posting. Never infer it from the role.

| Wording | Decision |
|---|---|
| "Strong written communication skills" | `written communication` |
| "Ability to explain technical issues to non-technical users" | `technical communication` |
| "Partners with engineering on product launches" | `collaboration` |
| "Works in teams" / "collaborate with data scientists" | `collaboration` (stated ability or duty) |
| "Team player" / "analytical" (personality wording) | trait, not labelled (rule E) |
| "The role involves working with lawyers" | not a skill (only inferred) |

## D. How far a label may be rewritten

Keep the employer's wording. Allowed: plural → singular, dropping filler, turning a stated action into its
skill noun. Not allowed: replacing a term with a broader, narrower or related concept ("draft affidavits"
→ ~~`legal expertise`~~; "deploy models on SageMaker" → ~~`MLOps`~~). Synonyms are handled later by the
alias table. The exact source phrase is stored separately from the label.

## E. Reference sources for doubtful items

Three references, for the **kind** of item only, never for **whether** the posting asks for it:
- **ESCO v1.2 and O\*NET 31.0** (`data/reference/`): an O\*NET Work Style or one of ESCO's 18 transversal
  attitudes is a **trait** (attention to detail, dependability, initiative, adaptability, work
  independently). ESCO's split applies to teamwork and analytical: a stated ability or duty is a skill,
  personality wording is a trait. More trait examples: adaptability, eager listener. *(v5.1)*
- **Lightcast reference libraries** (`sprint-5/lightcast_reference_library_AI_Data.xlsx`, `_IT.xlsx`, `_Legal.xlsx`,
  hand-copied, 2026-11): use them only when you meet a term you do not know. They tell you what a term is
  (a tool, a certification, a statute, a company, a consumer product) and how our libraries classified it.
  When you use them, fill the `library_check` column (yes + the library row name).
- **Neither source has it:** decide with rules A–D. An item is never rejected only because it is missing.
- **Never** copy library entries into a label, never look up a library to find skills the posting did not
  state, and never use the libraries for scoring or in the extraction prompt.

## F. Context rule: does the worker need it?

Rules A–E apply first. An item they exclude stays excluded.

**F1. Who needs the item?**

| Posting wording | Who needs it | Label |
|---|---|---|
| "Implement GDPR data-subject request processes" | the worker must apply the law | `GDPR` |
| "Our GDPR-compliant analytics platform" | describes the product | nothing |
| "Knowledge of SOX IT general controls" | the worker must know it | `SOX IT general controls` |
| "We are a SOC 2 certified company" | describes the company | nothing |

- **"Preferred" still counts** for skills ("Tableau preferred" → `Tableau`). A preferred degree, licence,
  certification or trait is still excluded.

**F1b. Generic law phrases.** Label a compliance phrase when it names a specific law, standard or a domain
of rules (data privacy, export control, employment law). Label nothing for "all applicable laws" with no
domain.
Also nothing: "legal requirements", "regulatory requirements", "federal, state, or local laws" (no domain). *(v5.1)*

**F2. Do not infer.** Never add a skill because of the sector, employer, job title, what the occupation
usually needs, or a match in ESCO, O\*NET or Lightcast.

**F3. Pick the sector from the worker's role and duties**, not the employer's industry. A paralegal at a
software company follows the Legal examples. A network engineer at a law firm follows the IT examples. A
data scientist building fraud models at a bank follows AI/Data.

**F4. Unclear items** go to the `notes` column and the `new_candidate` review queue, as before.

**F5. Scope is not a labelling question.** Label every skill the posting asks for, even when it belongs to
another sector or is out of our IT scope (a help-desk posting that asks for Python → `Python`). Filters
such as "out of scope (software development)" are applied later in the pipeline, not while labelling.
Core vs additional is also decided later from counts. *(Team decision needed: confirm F5 before labelling.)*

## G. Sector examples (PROPOSED for the 3 sectors)

These are examples of rules A–F, not new rules. Rows marked *illustrative* are written for this document;
replace them with real sentences from the new **dev** postings as labelling finds disagreements. Never take
examples from test postings.

### G1. AI / Data

Default: named languages, libraries, platforms and methods the worker uses are skills. The employer's AI
product, its "data-driven culture" and model names used only as marketing are background.

| Posting wording | Label | Source |
|---|---|---|
| "Experience with Python, PyTorch and scikit-learn" | `Python; PyTorch; scikit-learn` | illustrative |
| "Build RAG pipelines with LangChain on top of GPT-4" | `RAG; LangChain; GPT-4` | illustrative |
| "Fine-tune LLMs for document classification" | `LLM fine-tuning; document classification` | illustrative |
| "Our AI-powered platform helps retailers forecast demand" | nothing (product) | illustrative |
| "Design A/B tests and analyse results" | `A/B testing` | illustrative |
| "Build dashboards in Tableau or Power BI" | `Tableau; Power BI` | illustrative |
| "Develop data models" | `data modeling` | rule B |
| "Knowledge of statistics and experimental design" | `statistics; experimental design` | illustrative |
| "Work with large datasets" | nothing (no named method or tool) | illustrative |
| "Ensure models comply with the EU AI Act" | `EU AI Act` | illustrative |
| "Google Cloud Professional Data Engineer preferred" | nothing (certification) | illustrative |

### G2. IT (infrastructure, operations, security, support)

Default: named systems, platforms, protocols and security standards the worker configures, supports or
audits are skills. Routine ticket work is a task.

| Posting wording | Label | Source |
|---|---|---|
| "Administer Active Directory, Group Policy and Intune" | `Active Directory; Group Policy; Intune` | illustrative |
| "Configure VLANs, VPNs and firewall rules" | `VLANs; VPNs; firewall configuration` | illustrative |
| "Troubleshoot hardware, software and network issues" | `troubleshooting` | rule B |
| "Reset passwords and unlock accounts" | nothing (routine) | illustrative |
| "Log and update tickets in ServiceNow" | `ServiceNow` | illustrative |
| "Follow ITIL incident and change management processes" | `ITIL; incident management; change management` | illustrative |
| "Implement NIST 800-53 controls" | `NIST 800-53` | illustrative |
| "Our data center is SOC 2 Type II certified" | nothing (company) | illustrative |
| "CompTIA A+ or Network+ required" | nothing (certification) | illustrative |
| "Automate tasks with PowerShell or Bash scripts" | `PowerShell; Bash` | illustrative |
| "Support users on Zoom, Teams and Microsoft 365" | `Zoom; Microsoft Teams; Microsoft 365` | illustrative |
| "Lift up to 50 lbs; occasional on-call" | nothing (physical demand, schedule) | illustrative |

### G3. Legal (practice, support, compliance)

Default: named laws, rules, legal procedures and research tools the worker must know or use are skills.
The firm's practice areas, bar admission and the firm's own compliance text are not.

**Documents (v5.1 decision):** a document the worker drafts or prepares is `<document> drafting` or
`<document> preparation`; a document type that is only mentioned is nothing.

| Posting wording | Label | Source |
|---|---|---|
| "Knowledge of federal and state rules of civil procedures is essential" | `federal rules of civil procedure; state rules of civil procedure` | li_3889760266 |
| "strong legal writing, legal research, and client management skills" | `legal writing; legal research; client management` | li_3884437728 |
| "Draft affidavits" / "Draft settlement agreements" | `affidavit drafting` / `settlement agreement drafting` | rule B |
| "Our team represents clients in matters involving professional liability, labor and employment …" | nothing (practice areas of the firm) | li_3889760266 |
| "IL bar license required" / "should be licensed in Texas" | nothing (licence) | li_3900943350, li_3884437728 |
| "our firm complies with applicable state and local laws governing nondiscrimination" | nothing (employer text) | li_3889760266 |
| "Attend court hearings" | nothing (routine duty) | rule B |
| "Draft and negotiate SaaS, NDA and vendor agreements" | `SaaS agreement drafting; NDA drafting; vendor agreement drafting; contract negotiation` | illustrative |
| "Advise product teams on GDPR and CCPA" | `GDPR; CCPA` | illustrative |
| "Manage the company's patent and trademark portfolio" | `patent portfolio management; trademark portfolio management` | illustrative |
| "Experience with Westlaw, Relativity and Clio" | `Westlaw; Relativity; Clio` | illustrative |
| "Prepare discovery responses and privilege logs" | `discovery response preparation; privilege log preparation` | illustrative (v5.1) |
| "Draft motions to compel" | `motion drafting` | illustrative (v5.1) |
| "Pleadings, motions and memoranda" only mentioned (no drafting or preparing) | nothing (document type only mentioned) | illustrative (v5.1) |
| "Appear before the Labor Court" | nothing (a court is a setting); label the stated procedure if one is named | illustrative |
| "Paralegal certificate required" | nothing (certification) | illustrative |

### G4. Mixed postings

Use F3 for each item.

| Posting wording | Label | Source |
|---|---|---|
| "Legal operations manager: implement e-billing in SimpleLegal; analyse spend in Excel" | `e-billing; SimpleLegal; Excel` | illustrative |
| "Privacy engineer: build data-retention controls to meet GDPR" | `data-retention controls; GDPR` | illustrative |
| "eDiscovery analyst: process data in Nuix; write SQL queries" | `Nuix; SQL` | illustrative |
| "IT support at a law firm: support iManage and NetDocuments" | `iManage; NetDocuments` | illustrative |

## When unsure

- Write the case in `notes`; use the library if the term is unfamiliar (rule E).
- Bring it to the team; agree; add the decision to G as a real dev example.
- Do **not** look at any LLM output before you finish a posting.

## Worked example

> "We are hiring an IT Support Specialist for our law firm. You will support 200 users on Windows 11 and
> Microsoft 365, administer Active Directory, and troubleshoot network issues. CompTIA A+ required. Strong
> customer service skills. Experience with iManage preferred. Must be able to lift 40 lbs."

`gold_skills`: `Windows 11; Microsoft 365; Active Directory; troubleshooting; customer service; iManage`

Not labelled: "law firm" (setting), "CompTIA A+" (certification), "lift 40 lbs" (physical demand),
"support 200 users" (routine).

## Changes in version 5.1 (2026-11-17, to match prompt v9a)

1. "How to write" 4: "skills" removed only when a noun remains ("analytical skills" kept).
2. "How to write" 5 (new): time/scope variants of one skill are one item (Lochan R5); later items renumbered.
3. Rule B: general support → not a skill; named tools inside general experience count; mentoring/training count;
   "build dashboards" → not a skill, but a named tool inside counts.
4. Rule A: broad occupation ("experience in paralegal work") → nothing.
5. F1b: "legal requirements", "regulatory requirements", "federal, state, or local laws" → nothing.
6. Rule E: trait examples adaptability, eager listener.
7. G3: document rule (drafts/prepares → `<document> drafting / preparation`; only mentioned → nothing); the
   discovery row changed to the preparation form; agreements stay in the drafting form.
8. Alias table (not a labelling rule): `HIPAA compliance` → `HIPAA` (Lochan R1). Labels keep the posting wording.
9. Header: rules A–F applied as written; G and the new v5.1 rows in B and F1b PROPOSED until the team confirms.

## Changes from version 4

1. Scope: 3 sectors instead of 8. G rewritten (G1 AI/Data, G2 IT, G3 Legal, G4 mixed). The 7 Legal
   examples from real dev gold postings are kept; the rest are illustrative and marked so.
2. New: list of certifications that do not say "certified" (from the Lightcast library work).
3. New: company names vs product names (rule A).
4. Rule E: Lightcast libraries added as a lookup for unfamiliar terms, with a `library_check` column. The
   "no Lightcast access" note is removed.
5. New F5: scope filters are not applied while labelling (team to confirm).
6. Adopted decisions from 2026-11-04 written into the rules: noun form for duty skills, posting spelling,
   "comply with X" → X, internal tools labelled, job title never evidence, ESCO split for teamwork and
   analytical.
7. Clinical, sales, finance and engineering examples removed (out of scope for this gold set).
