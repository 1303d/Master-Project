# O*NET mapping v3: soft prior, IWA mean-of-top-3, chance-corrected stability — FROZEN (2026-12-04)

Run: `python scripts/task_taxonomy_onet_v3.py run` (offline; local models; no API), then `freeze` and `verify`.
Same 148 E01-E13 gold tasks as the thin slice and v2. Numbers come from `variants.csv` and `metrics.json` unless another
file is named. Rules were fixed in `src/task_taxonomy/occupation_sets.py` and `src/task_taxonomy/onet_v3.py` before the
run; nothing was tuned on review data (no human verdicts exist yet). This is the last mapping round before freezing.

**Superseded:** `../2026-12-03-slice/onet_review.xlsx` (v1) and `../2026-12-04-onet-v2/onet_review_v2.xlsx` (v2).
Review `onet_review_final.xlsx` only. The v1 and v2 folders are kept unchanged as history.

## 1. Occupation sets per role group (`config/role_onet_map_v2.csv`)
Posting titles (`batch3s_2000.csv`, 2,000 postings) were embedded with bge-small. Each title was matched to O*NET 31.0
occupation titles plus `Job Titles.txt` (31.0's name for "Alternate Titles.txt"; same columns). Only occupations with
at least 1 DWA link were candidates, because the set is only used through the DWA bonus. An occupation joins if it is
top-1 for >= 5% of the group's postings. Each set holds 3 to 12 occupations, in rank order. The set is then unioned with
`config/role_onet_map.csv` (source = data / manual / both). Top-15 ranking per group: `occupation_ranking.csv`.

| role group | postings | set: SOC, occupation (source, top-1 share) |
|---|---|---|
| IT management / DBA | 51 | 15-1242.00 Database Administrators (both, 78%); 11-1021.00 General and Operations Managers (data, 6%); 15-1243.00 Database Architects (data, 4%); 11-3021.00 Computer and Information Systems Managers (manual, 0%) |
| ML / AI engineer | 101 | 15-1221.00 Computer and Information Research Scientists (both, 73%); 17-2061.00 Computer Hardware Engineers (data, 5%); 15-1252.00 Software Developers (data, 4%); 15-2051.00 Data Scientists (manual, 1%) |
| attorney / counsel | 399 | 23-1011.00 Lawyers (both, 68%); 23-1012.00 Judicial Law Clerks (data, 16%); 13-1031.00 Claims Adjusters, Examiners, and Investigators (data, 2%) |
| cloud / devops / SRE | 116 | 15-1252.00 Software Developers (both, 43%); 15-1231.00 Computer Network Support Specialists (data, 21%); 15-1221.00 Computer and Information Research Scientists (data, 18%); 15-1299.08 Computer Systems Engineers/Architects (data, 8%); 15-1241.00 Computer Network Architects (manual, 0%) |
| compliance | 50 | 13-1041.00 Compliance Officers (both, 48%); 11-9199.02 Compliance Managers (data, 16%); 11-9199.01 Regulatory Affairs Managers (data, 16%); 13-1041.07 Regulatory Affairs Specialists (data, 8%) |
| contracts | 10 | 13-1023.00 Purchasing Agents, Except Wholesale, Retail, and Farm Products (data, 40%); 11-3061.00 Purchasing Managers (data, 30%); 23-2011.00 Paralegals and Legal Assistants (data, 20%); 23-1022.00 Arbitrators, Mediators, and Conciliators (data, 10%); 13-1041.00 Compliance Officers (manual, 0%) |
| data analyst | 228 | 13-2099.01 Financial Quantitative Analysts (data, 44%); 15-2051.01 Business Intelligence Analysts (both, 25%); 13-1071.00 Human Resources Specialists (data, 5%); 15-2041.00 Statisticians (manual, 2%) |
| data engineer | 210 | 15-1242.00 Database Administrators (data, 60%); 15-2041.00 Statisticians (data, 18%); 15-1243.01 Data Warehousing Specialists (both, 5%); 15-1243.00 Database Architects (manual, 2%) |
| data scientist | 127 | 15-2051.00 Data Scientists (both, 76%); 15-2041.00 Statisticians (data, 3%); 13-2099.01 Financial Quantitative Analysts (data, 2%) |
| paralegal / legal assistant | 208 | 23-2011.00 Paralegals and Legal Assistants (both, 86%); 43-6012.00 Legal Secretaries and Administrative Assistants (both, 9%); 23-1011.00 Lawyers (data, 3%) |
| security | 151 | 15-1212.00 Information Security Analysts (both, 32%); 15-1299.05 Information Security Engineers (both, 23%); 13-1199.07 Security Management Specialists (data, 21%); 15-1299.04 Penetration Testers (data, 9%) |
| support / help desk | 168 | 15-1232.00 Computer User Support Specialists (both, 62%); 15-1231.00 Computer Network Support Specialists (both, 19%); 49-2098.00 Security and Fire Alarm Systems Installers (data, 3%) |
| systems / network admin | 181 | 15-1241.01 Telecommunications Engineering Specialists (data, 40%); 15-1242.00 Database Administrators (data, 21%); 15-1244.00 Network and Computer Systems Administrators (both, 18%); 15-1241.00 Computer Network Architects (both, 9%); 15-1299.08 Computer Systems Engineers/Architects (data, 6%) |

**Contracts check:** the set now holds two legal occupations, 23-2011.00 Paralegals and Legal Assistants and 23-1022.00
Arbitrators, Mediators, and Conciliators. It does not hold 23-1011.00 Lawyers. The top two are purchasing occupations.

## 2-4. Variants (soft prior +0.05, all 2,087 DWAs possible, no score floor)
| | method |
|---|---|
| V4 | ensemble (mean of bge-small and MiniLM DWA scores); IWA = max of its DWAs (= DWA-first) |
| V7 | V4 + soft prior (+0.05 when the DWA links to an occupation in the role group's set) |
| V8 | V7, but IWA score = mean of its top-3 DWA scores; then the best DWA inside the top IWA |
| V1 (reference) | bge-small, top DWA, its IWA (thin slice without the margin rule) |
| V5 (reference) | the v2 choice: hard prior (old 1-2 occupations) + ensemble; not eligible |

## 5. Results (`variants.csv`)
Stability = agreement of the top IWA (DWA) when one model of the ensemble is dropped (each in turn; the lower counts).
Chance-corrected = (observed - expected) / (1 - expected). Expected = mean over tasks of 1 / (possible IWAs or DWAs).

| variant | IWA raw | IWA expected | **IWA corrected** | DWA raw | DWA corrected | consistency (v2 sets) | median score | top IWA differs from V7 |
|---|---|---|---|---|---|---|---|---|
| V1 (ref.) | 0.372 | 0.0030 | 0.370 | 0.304 | 0.304 | 0.426 | 0.798 | 0.547 |
| V5 (ref.) | 0.655 | 0.0440 | 0.640 | 0.635 | 0.622 | 1.000 | 0.663 | 0.372 |
| V4 | 0.514 | 0.0030 | 0.512 | 0.459 | 0.459 | 0.419 | 0.701 | 0.358 |
| V7 | 0.554 | 0.0030 | 0.553 | 0.514 | 0.513 | 0.811 | 0.738 | 0 |
| **V8** | 0.595 | 0.0030 | **0.593** | 0.493 | 0.493 | 0.730 | 0.671 | 0.554 |

- Soft prior: every task can take any of the 332 IWAs and 2,087 DWAs, so the expected value is 1/332 and 1/2,087.
- In every ensemble variant, the lower swap is "drop MiniLM" (bge-small alone), e.g. V8 0.770 (drop bge) / 0.595.

## 6. Selection (fixed before the run)
Rule: the highest chance-corrected IWA stability among V4, V7 and V8. Tie: the simpler (V4, V7, V8). Occupation
consistency is reported but not used, because it is circular with the prior. **Chosen: V8** (0.593; V7 0.553; V4 0.512).
DWA level for V8: raw 0.493, corrected 0.493.

## Caveats (flagged; the rules were applied as fixed)
1. **Chance correction changes almost nothing under the soft prior** (expected 0.003). It does answer the v2 question:
   V5's hard prior still scores 0.640 corrected (expected 0.044), so its v2 win was not only the smaller pool. V5 is
   higher than V8 but was not eligible (it is a filter).
2. **Some data-driven occupations look wrong** (title-matching noise, not reviewed): data analyst → Financial
   Quantitative Analysts (top, 44%) and Human Resources Specialists; systems / network admin → Telecommunications
   Engineering Specialists (top, 40%); support / help desk → Security and Fire Alarm Systems Installers; ML / AI
   engineer → Computer Hardware Engineers; attorney → Claims Adjusters. The bonus is small (+0.05), but these are part
   of the frozen config. A human check of `role_onet_map_v2.csv` would need a new version (v4), not an edit.
3. **The 5% rule rarely decides:** most groups have only 1-2 occupations at >= 5%, so the minimum of 3 fills the sets
   (some "data" members have 2-4% shares). The maximum of 12 never applies.
4. **Mean-of-top-3 slightly favours small IWAs:** 54 of 332 IWAs have fewer than 3 DWAs (19 have only 1), and their
   mean uses what they have. V8's top IWA is such an IWA for 10.1% of tasks (V7: 6.1%).
5. Unlike v2's IWA-first (identical to DWA-first), V8 really changes the top IWA: it differs from V7 for 55% of tasks.
6. Stability means agreement between two embedding models, not correctness. The review sheet is the correctness check.

## "review contracts" (E06:B10, role group contracts)
- V1: "Approve expenditures." (IWA: Authorize business activities or transactions) — wrong.
- V5 (v2): "Verify accuracy of records." — still not right.
- **V8:** "Examine financial records to ensure compliance with policies or regulations." (IWA: Examine financial
  activities, operations, or systems) — closer (compliance review), but still financial, not legal contract review.
  V8 top-3 IWAs: Examine financial activities, operations, or systems | Evaluate the quality or accuracy of data |
  Read documents or materials to inform work processes.

## 10 examples, V1 vs V8 (`examples.csv`; E06:B10 + the same 9 seeded tasks as v2)
| task | canonical | V1 DWA | V8 DWA (IWA) |
|---|---|---|---|
| E06:B10 | review\|contracts | Approve expenditures. | Examine financial records to ensure compliance with policies or regulations. (Examine financial activities, operations, or systems.) |
| E02:B8 | work\|director of infrastructure | Coordinate project activities with other personnel or departments. | Supervise information technology personnel. (Supervise personnel activities.) |
| E07:B11 | provid\|general legal | Direct administrative or support services. | Prepare information or documentation related to legal or regulatory matters. (Prepare legal or regulatory documents.) |
| E10:B13 | resolv\|user's technical issues | Provide technical support for software maintenance or use. | same DWA (IWA: Advise others on the design or use of technologies.) |
| E03:B26 | train\|search models and architectures | Train personnel on proper operational procedures. | same DWA (Train others on operational or work procedures.) |
| E04:B17 | develop\|actionable recommendations | Recommend changes to improve computer or information systems. | Advise others on analytical techniques. (Advise others on business or operational matters.) |
| E10:B21 | escalat\|complex problems | Collaborate with others to resolve information technology issues. | same DWA (Coordinate with others to resolve problems.) |
| E12:B8 | build\|machine-learning models | Build models, patterns, or templates. | Create models of engineering designs or methods. (Develop models of systems, processes, or products.) |
| E01:B36 | liais\|project stakeholders on ongoing basis | Discuss business strategies, practices, or policies with managers. | Coordinate resource procurement activities. (Direct organizational operations, activities, or procedures.) |
| E07:B16 | maintain\|contractual agreements and corporate governance documents | Maintain records of sales or other business transactions. | Prepare documentation for contracts, transactions, or regulatory compliance. (Prepare documentation for contracts, applications, or permits.) |

My reading (not a verdict; the review decides): V8 is better for E07:B11 and E07:B16, and arguably E06:B10; worse for
E01:B36; "train search models" is still wrong (O*NET "train" = teaching people).

## Review workbook
`onet_review_final.xlsx` (gitignored; copied to `C:\Users\dhanu\Downloads\`): the same 40 task IDs as `onet_review.xlsx`
(`review_same_ids_as_v1` = true). Per task: V8's top-3 IWAs with their scores and the best DWA inside each, plus empty
"human verdict", "better_choice" and "reason" columns. No contact-like cells.

## Freeze
`data/task_extraction/onet_mapping_v3_manifest.json`: the chosen variant and its config (bonus 0.05, IWA = mean of top-3,
no floor, occupation-set rule), sha256 of `onet_v3.py`, `occupation_sets.py`, `onet_map.py`, `embed.py`, the runner and
`config/role_onet_map_v2.csv`, the pinned models, the O*NET file hashes and library versions. Never overwritten.
Check: `python scripts/task_taxonomy_onet_v3.py verify` (also `tests/test_onet_v3.py::test_repo_manifest_matches`).
