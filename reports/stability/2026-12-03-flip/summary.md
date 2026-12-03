# Core/Optional flip test (2026-12-03) — PROVISIONAL (Dhanush confirms)

No Core/Optional cut-off existed in the code, so it was chosen by stability with a rule fixed before the run
(definitions and rule: `src/requirements_tags.py` docstring). Script: `flip_test.py`. Offline, no API.

**Chosen CORE_CUTOFF = 0.25** (source: `run.json`, `selection.csv`).

## Data

- 2000 postings in 13 role groups (`data/batch/batch3s_2000.csv`); 1995 have at least one skill.
- 39821 skill mentions (`prepared_mentions.csv`), all resolved to `canonical_skill_id`; a skill counts once per posting.
- Input sha256 values are in `run.json`.

## Rule (fixed before running)

- Core: share >= cut-off. Optional: 0.05 <= share < cut-off and >= 3 postings in the group. Otherwise not listed.
- Per role group: 1,000 bootstrap resamples of its postings, seed 20261203 (one stream per group, the same for every cut-off).
- flip rate = share of resamples where the skill's tag differs from its full-data tag; borderline = flip rate >= 0.10.
- Choose the cut-off with the lowest median (over role groups) share of borderline Core skills, among cut-offs with a
  median of >= 5 Core skills per role group. Groups with no Core skill are left out of the borderline median. Tie: the higher cut-off.

## Selection (`selection.csv`)

| cut-off | median Core per group | median borderline Core share | qualifies (median Core >= 5) |
|---|---|---|---|
| 0.25 | 8 | 0.2308 | yes |
| 0.33 | 4 | 0.2500 | no |
| 0.5 | 1 | 0.2916 | no |

Only 0.25 qualifies, so it is chosen. 0.33 gives a median of 4 Core skills and 0.50 a median of 1.

## Cut-off 0.25 (`flip_by_cutoff.csv`)

| role group | n postings | Core | Optional | borderline Core share |
|---|---|---|---|---|
| contracts | 10 | 15 | 0 | 0.80 |
| compliance | 50 | 8 | 39 | 0.75 |
| IT management / DBA | 51 | 8 | 76 | 0.50 |
| ML / AI engineer | 101 | 8 | 75 | 0.12 |
| cloud / devops / SRE | 116 | 13 | 88 | 0.23 |
| data scientist | 127 | 7 | 65 | 0.14 |
| security | 151 | 6 | 65 | 0.67 |
| support / help desk | 168 | 7 | 40 | 0.14 |
| systems / network admin | 181 | 4 | 73 | 0.25 |
| paralegal / legal assistant | 208 | 10 | 34 | 0.20 |
| data engineer | 210 | 10 | 79 | 0.10 |
| data analyst | 228 | 12 | 51 | 0.17 |
| attorney / counsel | 399 | 3 | 41 | 0.33 |

## Cut-off 0.33 (`flip_by_cutoff.csv`)

| role group | n postings | Core | Optional | borderline Core share |
|---|---|---|---|---|
| contracts | 10 | 9 | 6 | 0.78 |
| compliance | 50 | 2 | 45 | 0.50 |
| IT management / DBA | 51 | 4 | 80 | 0.25 |
| ML / AI engineer | 101 | 6 | 77 | 0.17 |
| cloud / devops / SRE | 116 | 7 | 94 | 0.14 |
| data scientist | 127 | 6 | 66 | 0.00 |
| security | 151 | 1 | 70 | 1.00 |
| support / help desk | 168 | 4 | 43 | 0.25 |
| systems / network admin | 181 | 1 | 76 | 0.00 |
| paralegal / legal assistant | 208 | 4 | 40 | 0.25 |
| data engineer | 210 | 6 | 83 | 0.33 |
| data analyst | 228 | 7 | 56 | 0.57 |
| attorney / counsel | 399 | 0 | 44 | – |

## Cut-off 0.5 (`flip_by_cutoff.csv`)

| role group | n postings | Core | Optional | borderline Core share |
|---|---|---|---|---|
| contracts | 10 | 3 | 12 | 0.33 |
| compliance | 50 | 0 | 47 | – |
| IT management / DBA | 51 | 1 | 83 | 1.00 |
| ML / AI engineer | 101 | 3 | 80 | 0.33 |
| cloud / devops / SRE | 116 | 1 | 100 | 1.00 |
| data scientist | 127 | 4 | 68 | 0.25 |
| security | 151 | 0 | 71 | – |
| support / help desk | 168 | 1 | 46 | 0.00 |
| systems / network admin | 181 | 1 | 76 | 0.00 |
| paralegal / legal assistant | 208 | 1 | 43 | 0.00 |
| data engineer | 210 | 3 | 86 | 0.33 |
| data analyst | 228 | 1 | 62 | 0.00 |
| attorney / counsel | 399 | 0 | 44 | – |

## Most at risk: the 3 smallest role groups

- **contracts**: 10 postings, 15 Core, borderline Core share 0.80.
- **compliance**: 50 postings, 8 Core, borderline Core share 0.75.
- **IT management / DBA**: 51 postings, 8 Core, borderline Core share 0.50.
- contracts: with 10 postings, 3 postings = share 0.30 >= 0.25, so no skill can be Optional (Optional = 0).
  Tags for this group are not reliable at any cut-off.

## 10 most borderline skills per role group at 0.25 (`top_borderline.csv`; full list `requirements_flip.csv`)

Format: skill (tag, share, flip rate). Most are skills near the 0.05 Optional floor, not near the Core cut-off.

- **IT management / DBA**: MS SQL (Optional, 0.06, 0.44); mentoring (Optional, 0.06, 0.44); load balancing (Optional, 0.06, 0.44); written communication (Core, 0.25, 0.44); access controls (Optional, 0.06, 0.44); database administration (Optional, 0.24, 0.43); database patching (Optional, 0.06, 0.43); PL/SQL (Optional, 0.06, 0.43); Bash (Optional, 0.06, 0.43); database security (Optional, 0.24, 0.43)
- **ML / AI engineer**: chatbot development (Optional, 0.06, 0.47); MXNet (Optional, 0.06, 0.46); CI/CD pipelines (Optional, 0.06, 0.45); Langchain (Optional, 0.06, 0.45); machine learning frameworks (Optional, 0.06, 0.45); Hadoop (Optional, 0.06, 0.44); code reviews (Optional, 0.06, 0.44); prompt engineering (Optional, 0.06, 0.44); Agile methodologies (Optional, 0.06, 0.44); MongoDB (Optional, 0.06, 0.44)
- **attorney / counsel**: outside counsel management (Optional, 0.05, 0.48); arbitrations (Optional, 0.05, 0.47); corporate governance (Optional, 0.05, 0.47); deposition taking (not listed, 0.05, 0.43); communication (Optional, 0.25, 0.43); Microsoft Office (not listed, 0.05, 0.43); Excel (Optional, 0.05, 0.39); legal analysis (Optional, 0.05, 0.38); leadership (not listed, 0.05, 0.36); Spanish (not listed, 0.05, 0.34)
- **cloud / devops / SRE**: ECS (Optional, 0.05, 0.47); Dynatrace (Optional, 0.05, 0.47); debugging (Optional, 0.05, 0.46); system administration (Optional, 0.05, 0.46); microservices (Optional, 0.05, 0.46); UNIX (Optional, 0.05, 0.46); Google Cloud (Optional, 0.05, 0.45); Node.js (Optional, 0.05, 0.45); OpenShift (Optional, 0.05, 0.45); CICD (Optional, 0.05, 0.44)
- **compliance**: control development (Optional, 0.06, 0.45); quality assurance (Optional, 0.06, 0.45); root cause analysis (Optional, 0.06, 0.43); information security (Optional, 0.06, 0.43); policy development (Optional, 0.06, 0.43); regulatory filings preparation (Optional, 0.06, 0.42); PowerPoint (Optional, 0.06, 0.42); prioritization (Optional, 0.24, 0.41); relationship building (Optional, 0.06, 0.41); writing (Optional, 0.06, 0.41)
- **contracts**: communication (Core, 0.30, 0.40); interpersonal skills (Core, 0.30, 0.40); verbal communication (Core, 0.30, 0.39); Outlook (Core, 0.30, 0.39); problem-solving (Core, 0.30, 0.38); contract management (Core, 0.30, 0.38); contract administration (not listed, 0.20, 0.34); multitasking (not listed, 0.20, 0.34); redlining (not listed, 0.20, 0.33); contract preparation (not listed, 0.20, 0.33)
- **data analyst**: statistical methods (Optional, 0.05, 0.46); data extraction (Optional, 0.05, 0.46); Redshift (Optional, 0.05, 0.46); forecasting (Optional, 0.05, 0.46); pivot tables (Optional, 0.05, 0.46); Word (Optional, 0.05, 0.45); Agile (Optional, 0.05, 0.45); Databricks (not listed, 0.05, 0.44); oral communication (not listed, 0.05, 0.43); data integration (not listed, 0.05, 0.42)
- **data engineer**: leadership (Optional, 0.05, 0.48); DynamoDB (Optional, 0.05, 0.48); big data (Optional, 0.05, 0.48); Azure (Optional, 0.25, 0.47); Jira (Optional, 0.05, 0.46); Java (Core, 0.25, 0.46); critical thinking (Optional, 0.05, 0.46); data migration (Optional, 0.05, 0.45); MapReduce (not listed, 0.05, 0.45); Cassandra (not listed, 0.05, 0.44)
- **data scientist**: data visualization (Optional, 0.24, 0.48); Transformers (Optional, 0.06, 0.47); organization (Optional, 0.06, 0.47); leadership (Optional, 0.06, 0.47); data analysis (Optional, 0.24, 0.46); Large Language Models (Optional, 0.06, 0.45); storytelling (Optional, 0.06, 0.45); data manipulation (Optional, 0.06, 0.45); mathematics (Optional, 0.06, 0.45); predictive analytics (Optional, 0.06, 0.44)
- **paralegal / legal assistant**: typing (Optional, 0.05, 0.48); discovery request drafting (Optional, 0.05, 0.46); critical thinking (Optional, 0.05, 0.45); legal terminology (Optional, 0.05, 0.44); document production (not listed, 0.05, 0.43); confidentiality (not listed, 0.05, 0.43); legal procedures (not listed, 0.05, 0.43); Adobe Acrobat (not listed, 0.05, 0.42); motion preparation (not listed, 0.05, 0.41); docketing (not listed, 0.05, 0.38)
- **security**: encryption (Optional, 0.05, 0.50); intrusion detection (Optional, 0.05, 0.47); cybersecurity (Optional, 0.05, 0.47); application security (Optional, 0.05, 0.47); HIPAA (Optional, 0.05, 0.46); scripting (Optional, 0.05, 0.46); security operations (Optional, 0.05, 0.44); LDAP (not listed, 0.05, 0.44); Agile (Optional, 0.05, 0.43); FedRAMP (not listed, 0.05, 0.42)
- **support / help desk**: asset management (Optional, 0.05, 0.48); ITIL (Optional, 0.05, 0.46); decision making (Optional, 0.05, 0.45); DHCP (Optional, 0.05, 0.45); coaching (Optional, 0.05, 0.45); root cause analysis (Optional, 0.05, 0.44); change management (not listed, 0.05, 0.42); Windows 11 (not listed, 0.05, 0.41); O365 (not listed, 0.05, 0.41); Intune (not listed, 0.05, 0.40)
- **systems / network admin**: QoS (Optional, 0.06, 0.47); load balancers (Optional, 0.06, 0.46); server administration (Optional, 0.06, 0.46); Fortinet (Optional, 0.06, 0.46); Wireshark (Optional, 0.06, 0.44); Hyper-V (Optional, 0.06, 0.44); technical documentation (Optional, 0.06, 0.43); Excel (Optional, 0.06, 0.43); root cause analysis (not listed, 0.05, 0.43); Terraform (not listed, 0.05, 0.43)

`requirements_flip.csv`: 4695 rows (every Core/Optional skill, plus not-listed skills that flip at least once); tags {'not listed': 3858, 'Optional': 726, 'Core': 111}; 971 borderline.

## Limits

- 1,000 resamples estimate sampling noise only, not extraction noise (the run-twice test is still open).
- Seniority tags (Entry/Mid/Senior) split groups into smaller samples and need their own flip test.
