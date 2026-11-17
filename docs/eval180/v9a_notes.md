# Notes for prompt v9a (from the blinded v8 vs v9 review, 2026-11-16)

Not applied yet. v8 and v9 stay frozen; these are inputs for a later v9a.

a. **"build dashboards".** Prompt v9 rule 4 gives `"build dashboards" -> "dashboard development"` as a skill
   example, but rules v5 G1 labels only the tools (`"Build dashboards in Tableau or Power BI"` -> `Tableau; Power BI`).
   The reviewer marked generic "dashboards" items wrong. Settle this in v9a (drop the example, or align the rules).
b. **Routine-duty words** the reviewer rejected as skills: reporting, coordination, calendaring, case file
   management, job monitoring, document preparation.
c. **Generic law phrases without a domain** were rejected: "legal requirements", "regulatory requirements".
   Only a named domain counts (e.g. a named law or practice area).
d. **"team player"** is a trait, not a skill.

## IT items marked wrong in the blinded review (2026-11-16, unblinded after the prompt decision)

| Pattern | v9 only (both runs) | v8 only (both runs) |
|---|---|---|
| Routine duty turned into a skill | "equipment setup" (Set up & maintain equipment (PCs, Thin Clients, etc.)); "job monitoring" (Monitor database jobs and scheduled processes); "vendor coordination" (Coordinate with vendor support) | — |
| Vague object / outcome, no method or tool | "clustering" (the person will work with clusters); "mitigation strategies" (develop mitigation strategies) | "clusters" (same evidence); "knowledge articles" (Knowledge Articles) |
| Label broader than the evidence | "networking" (network layer) | — |
| Trait | — | "teamwork" (good team player) |
| Unsure | "RDS KPI design" (RDS KPI design and management) | — |

e. **v9's extra IT errors are mostly routine duties** (verb + generic object: set up, monitor, coordinate). v9a: a duty
   counts only if it names a tool, method or knowledge area (rule 4); "maintain equipment", "monitor jobs" and
   "coordinate with vendors" do not.
f. **Vague objects** ("work with clusters", "develop mitigation strategies") need a named technology or method
   (e.g. "Kubernetes clusters") to count. Both prompts make this error.
g. **Do not generalize a label** beyond the evidence ("network layer" -> "networking").

## From the model comparison (step 4, 2026-11-16)

h. **Label length on Opus:** labels over 4 words are 15.3 per 100 postings on Opus 5.5 (Sonnet 4.0). Consider a
   stricter length example in v9a (short noun phrase; drop the rest of the evidence sentence).

## From the Opus vs Sonnet human review (2026-11-17; reviewers Dhanush, Priyanka, Lochan)

i. **Broad occupational experience** is not a skill: "Paralegal Work" (R068, *experience in Paralegal Work*),
   "IT operations support" (R080, *IT operations support experience*). v9a: "experience in <field/role>" gives no
   skill unless a named method, tool or knowledge area is inside it.
j. **Deliverables without a named tool:** "self-service dashboards" (R001), "report development" (R026), "report
   preparation" (R062). Reviewers saw these as duties/outputs. Same issue as note a; v9a should state one rule
   (tool named -> the tool; no tool -> nothing, or one agreed generic label).
k. **Document types** are not skills by themselves: "briefs" (R089, *pleadings, briefs, infringement contentions*).
   A drafting skill needs a verb + domain (e.g. "legal brief drafting") and must follow rules v5 G3.
l. **Evidence-span vs skill error:** "infrastructure as code" (R012) is a real skill, but the reviewer flagged it
   because the evidence quotes the tools sentence (*infrastructure-as-code tools such as Terraform and
   CloudFormation*). v9a: the evidence must contain the words of the label; tools named in it get their own items.
m. **Reviewer calibration (for the report, not the prompt):** several notes call ESCO-listed skills "a duty"
   (e.g. legal research, requirements gathering, stakeholder management, regulatory compliance) and mark soft skills
   "unsure". Rules v5 rule E (ESCO/O*NET) would label some of these skills, so these verdicts are stricter than the rules.

### All reviewer notes (verbatim, typos kept; label fidelity was not judged)

| row | sector | item | verdict | note |
|---|---|---|---|---|
| R001 | AI/Data | self-service dashboards | confused -- look at note section | im confused , because on a normal note it’s a task ,but when its re-phrased it will sound like dashboard development -- which can be a tool skill |
| R004 | AI/Data | business analysis | Not a skill | this refers rather an experience and not a duty or task or skill |
| R005 | AI/Data | ML approaches | Skill | why a skill because it falls under either statistical method development or ML model development |
| R006 | AI/Data | product ownership | Not a skill | this refers rather an experience and not a duty or task or skill |
| R008 | Legal | prioritization | Confused | when it read aloud it sounds like a in born trait ,but this can be put under prioritization skill or time management skill |
| R009 | IT | triaging | Skill | this might be a skill coz, right now im confused what triage this individual needs to perform ? So I placed it under skill |
| R010 | IT | IaC | confused | overall it sounds like a duty but Iac, ci/cd pops so this might be a skill |
| R012 | IT | infrastructure as code | unsure | unsure coz no evidence and this might be a skill since infrastructure as a code is mentioned |
| R013 | IT | training | confused | it might fall under training skill |
| R014 | Legal | policies and procedures | Not a skill | disseminate falls under a routine duty one should follow while in legal practice |
| R016 | Legal | contract analysis | unsure | "contract" is an temp job role, the content points to the analysis duties, just analysis then skill |
| R017 | AI/Data | data insights | not a skill | data insights is the output, context gives details of genai role |
| R022 | Legal | coordination | confused | maybe under soft |
| R026 | AI/Data | report development | unsure | it is described as the roles duty in context, reporting is a skill? part of the duty |
| R028 | Legal | schedule management | confused | might fall under work management |
| R029 | Legal | federal cost principles | unsure | it's mentioned as knowledge they must know which its skill |
| R030 | AI/Data | data issue triage | skill | triage is a skill to assesst rapidly based on urgecy and business impacts |
| R032 | IT | executive presence | Not a skill | it’s a way of presenting, also I can't see the word in the context |
| R033 | IT | client collaboration | not a skill | it's a duty of the role |
| R034 | IT | reporting tools | unsure | as the reporting tools aren't mentioned its generaic, ever data role must report which their duty of work, unsure about this |
| R035 | Legal | brief drafting | not a skill | it’s a supporting fact not a skill |
| R038 | AI/Data | iterative development | not a skill | this what they will develop in the role more like duty or work routine |
| R040 | Legal | federal, state, or local laws | not a skill | the company standrads well this these laws that not a skill |
| R042 | AI/Data | model monitoring | not a skill | per context we have to ensure those terms not a skill, more like duty |
| R043 | IT | cluster upgrades | not a skill | mentioend what will be done |
| R045 | Legal | expense report processing | not a skill | it is responsibiliies as mentioned in the context |
| R047 | Legal | active listening | unsure | might be under soft skills |
| R048 | Legal | legal research | not a skill | it’s a duty as legal researcher |
| R049 | AI/Data | foundational models | confused | foundation model is a genratic word, but followed by RAG which is a skill |
| R051 | Legal | regulatory compliance | not a skill | it’s a duty they have to do |
| R052 | Legal | documentation | not a skill | its an esstinal duty |
| R053 | IT | view design | unsure | tables, index, views are part of database, to consider skill must be databse, specified tech works then it’s a skill |
| R055 | IT | automation | not a skill | per content its to take intivaties in these part of wrok which is more like duty |
| R056 | Legal | change order management | not a skill | responsibilities |
| R057 | AI/Data | Jupyter Notebooks | not a skill | experince beyond jupter notebook, its not a skill or the minium reuired skill |
| R058 | Legal | wills | not a skill | it’s a duty to review the client wills |
| R060 | Legal | RFP/RFI/DDQ review | unsure | it’s a legal domain based domain knowledge |
| R061 | IT | requirements gathering | not a skill | its responsibility of the role |
| R062 | Legal | report preparation | confused | prearing report is part of legal work not a skill they need, also can fall under skill? |
| R064 | Legal | policies and procedures management | not a skill | its to manage not the skill they need |
| R067 | Legal | critical thinking | unsure | might be under soft skills |
| R068 | Legal | Paralegal Work | confused | paralegal isn't a genertic, its legal domain might, it’s the work experice not the skill ? |
| R069 | Legal | contractual terms | unsure | might be hard skill |
| R071 | AI/Data | stakeholder management | not a skill | duty |
| R077 | Legal | warrant drafting | not a skill | it’s a follow up duty in legal role |
| R078 | IT | decision making | confused | might be soft skill? |
| R079 | AI/Data | problem-solving | confused | might be soft skill? |
| R080 | IT | IT operations support | confused | it’s an experience not skill right ? |
| R082 | Legal | policy development | skill | Polices and procedures is a skill |
| R083 | AI/Data | preprocessing pipelines | Skill | Technical data engineering |
| R084 | IT | network maintenance | Skill | Maintaining and trouble shooting |
| R085 | AI/Data | multitasking | Skill | Multitasking is a skill |
| R086 | Legal | commercial law | Skill | Law is knowledge and using it is skill |
| R087 | Legal | business management | unsure | Sounds like a skill but worked on facts so unsure |
| R089 | Legal | briefs | unsure | Sounds like a skill but worked on facts so unsure |
| R090 | IT | database reorganization | skill | IT |
