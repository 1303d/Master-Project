# IT / AI-Data validation audit — 2026-11-15

Audit of `review_inputs/` (v8 prompt, labelling rules, F/G proposal, two Lightcast workbooks) and a v8
extraction test on 20 postings with two models. Nothing in the project was changed: no source code, inputs,
gold labels or database. All scripts and outputs are in this folder.

**Evidence labels used below.** *Mechanical* = confirmed by code. *AI-reviewed* = Claude's judgement, which still
needs a human decision. *Human gold* = `data/gold/gold_labels_v2.csv` (primary), `gold_labels.csv` (v1), and
`gold_labels_v3_dev_proposed.csv` (a PROPOSED audit, not approved). *Synthetic* = postings written by Claude,
scored against AI-reviewed expectations that were fixed before any model run.

---

## 1. Rules review: v8 vs LABELING_RULES vs F/G

The two `review_inputs` copies match the repo copies apart from line endings (CRLF).

**Documented policy**
- `LABELING_RULES.md` contains the base rules, the duties rule (team decision 2026-10-07) and audit rules A–E.
  The A–E section heading still says **"PROPOSED 2026-10-18 — team to confirm"**, yet rule E says
  "decided by Dhanush 2026-10-20" and gold v2 applies it. So the status of A–E is itself unclear.
- `rules_F_G_proposal.md` is **PROPOSED 2026-10-29**. The README says it moves into LABELING_RULES only after all
  three of you agree. That has not happened: LABELING_RULES contains no F or G.

**How v8 differs**
- v8 already puts the *proposed* rule F into practice:
  - rule 13 (context check) uses the F1/T2 HIPAA examples word for word;
  - rule 14 = F1b (generic law phrases);
  - rule 15 = F2/F3 (read by the worker's duties; the sector never adds a skill);
  - rule 16 = M3 (certification vs. CPR).
- v8 was chosen on 2026-10-30 (`v8_dev_evaluation_2026-10-30/04_prompt_decision.csv`). The extractor therefore
  follows rules the team has not approved yet. The Lightcast Read-me does the same: it says "LABELING_RULES
  (A-G)", and 3 AI/Data rows cite rule F.
- v8-only rules that LABELING_RULES does not document:
  - rule 12 (merge time/scope variants into one item: "month-end close" only);
  - spelling fixes "organized" → "organization" and "multi-tasking" → "multitasking".

**Contradictions and ambiguities (documented, not resolved here)**

| # | Issue | Where |
|---|---|---|
| R1 | **HIPAA label form.** Rule A gives "Ensure HIPAA compliance" → `HIPAA compliance`. F1/T2 and v8 rule 13 give the same kind of compliance duty → `HIPAA`. This changes strict scores. | LABELING_RULES A vs F1, v8 r13 |
| R2 | **Long names.** LABELING_RULES rule 3 says to keep a law's full name (`Unfunded Mandates Reform Act`). v8 rule 2 says "1–4 words" with no exception, and gives the model nothing for names like "Executive Order 12866 Regulatory Planning and Review". | rule 3 vs v8 r2 |
| R3 | **Type for languages.** v8 lists "languages (Spanish)" as skills, but its type field only allows skill/knowledge/tool and says "if none of these three, leave it out". | v8 |
| R4 | **Support duties.** Is "Provide technical support to end users" a skill? Human gold v2 says no (li_3902868050); proposed gold v3 adds `technical support`; the IT workbook marks "Technical Support" `yes`. Opus extracts it, Qwen does not. | rule B, gold v2/v3, workbook |
| R5 | **Rule 12 vs rule 5.** LABELING_RULES 5 says "do not merge different skills because they are related"; v8 rule 12 merges scope variants. The two can conflict on borderline cases (weekly vs monthly checks). | |
| R6 | v8 rule numbering runs 1–12, then 17, then 13–16. The order of steps is stated in words, but the numbering is confusing. | v8 |
| R7 | **Lightcast's role is undocumented.** Rule E says ESCO and O*NET are the reference and "we have no Lightcast access". The Lightcast workbooks are now in use, but LABELING_RULES does not mention them. | rule E vs workbook Read-me |

**My recommendations (not policy)**
1. Either approve A–G formally, or state in the report that v8 implements *proposed* rules.
2. Decide R1 (I suggest labelling `HIPAA` and letting the alias table map `HIPAA compliance` to it).
3. Add a "keep full law and standard names" exception to v8 rule 2.
4. Decide the type for languages.
5. Settle R4 with one written example.
6. Add rule 12 and the two spelling fixes to LABELING_RULES if you keep them.

---

## 2. Workbook validation (both workbooks, all populated Library rows, EXAMPLE row excluded)

**Row counts (mechanical)**

| Workbook | Sector | yes | no: certification | depends on context | no: trait | no: industry | blank | total |
|---|---|---|---|---|---|---|---|---|
| IT | IT | 3,687 | 422 | 314 | 0 | 0 | 0 | 4,423 |
| IT | shared (IT + AI/Data) | 1,576 | 59 | 33 | 0 | 0 | 0 | 1,668 |
| AI/Data | AI/Data | 1,536 | 57 | 44 | 1 | 0 | 0 | 1,638 |

**Passed (mechanical)**
- **Summary totals:** all 56 Summary cells match a recount of the rows using Excel's own COUNTIFS rules.
  The ranges (rows 3–20000) cover every data row.
- **Missing values:** no skill names, categories, sub-categories, decisions, dates or collectors are missing.
  Every "depends on context" row has a note.
- **Duplicates:** no exact or normalised duplicates within or across workbooks, also after removing brackets, "&"
  and quotes (7,729 unique names). There is no IT/AI-Data overlap at all: the two files cover different Lightcast
  sub-categories, and the "shared" rows exist only in the IT file. No item has two conflicting decisions.
- **URLs:** all 4,135 filled URLs are well formed. Every URL slug agrees with its skill name, and no Lightcast ID
  is used twice. **No link was opened**, so no URL or classification is claimed as verified.

**Failed or flagged (mechanical)**
- Drop-down validation covers only rows **3–602**. 5,491 IT rows and 1,038 AI/Data rows have no drop-down check.
  The values there are still valid; this is a risk for later edits.
- IT row 1065 "Xsan 2 Administrator": decision is `depends on context`, but the rule is `What does not count`
  (the certification rule). One of the two is wrong.
- AI/Data rows 100, 106, 111 (AI Adoption, AI Failure, AI Innovation) cite rule **F**, which is still proposed.
  The rule drop-down also offers F and G as options.
- `lightcast_type` is blank on 7,191 rows. It was filled only for certifications, by the same Claude pass that
  made the decisions, so it is not independent evidence.
- The URL is blank on 3,553 rows (IT 3,289; AI/Data 264, the "Mathematics" rows). Both cases are documented in
  the Read-me.
- The `rule` column follows a fixed pattern (depends → "A"). For 346 rows the note describes a generic term rather
  than a law, standard or industry. Listed in `workbook_metadata_gaps.csv`.
- **Process status:** the IT Read-me says all IT decisions were "proposed by Claude … pending review by Dhanush".
  The AI/Data non-yes decisions were reviewed by Dhanush.

**Semantic review candidates (AI-reviewed, not applied)** — 165 rows in `workbook_findings.csv`
(5 high, 20 medium, 140 low priority). Key ones:
- **High:** IT "Technical Support", "Technical Assistance", "User Assistance", "Help Desk Support", "Desktop Support"
  are `yes`, which conflicts with human gold v2 (rule B). Needs one team decision (R4).
- **Medium, inconsistent decisions:**
  - device nouns are `yes` (Personal Computers, Tablets, Office Equipment …) while their siblings are
    `depends on context` (Mobile Phones, Apple IPad, Stylus …);
  - ITIL 4, TOGAF, Zachman and Microsoft Operations Framework are `depends`, while related items are `yes`
    (ITIL Security Management, IT Service Management, Enterprise Architecture Framework);
  - "Information Technology Enabled Service (ITES)" and "Telecommunications" are industries marked `yes`;
  - "Digital Transformation" and "Cybersecurity Ethic and Legal Framework" are `yes`;
  - "Database Directive" is probably the EU law, marked `yes`.
- **Low:** 118 "certification (name does not say so)" rows. I read every name and all look like real credentials,
  but each still needs the Lightcast type checked. Plus a few AI/Data items that often describe the company or
  product (Artificial General Intelligence, Responsible AI, "AI in Patient Services" …), and "Customer Centricity"
  (the rule-E check could not be run because the ESCO/O*NET files are not on this machine).
- No "yes" row looks like a real certification, trait or routine task in the mechanical sweep. 93 heuristic hits
  were false positives ("HPE Integrity Servers", "PCI Express", "Boot Sector" …); they are kept with reasons in
  `workbook_heuristic_dismissed.csv`.

---

## 3–4. Extraction test

**Inputs.** 20 postings, each used once:

| | IT | AI/Data |
|---|---|---|
| Real DEV postings | 7 | 3 |
| Synthetic postings | 3 | 7 |

- All real postings come from the DEV split; the test split was never read.
- The 50 dev postings contain only 10 IT or data roles by duties, and the raw Kaggle data is not on this machine.
  That is why synthetic postings fill the gap.
- Postings overlapping both sectors (Data Engineer, Lead Data Analyst = data-engineering duties; Golang = software
  work with telemetry data) were each assigned once, by duties. Reasons are in `test_inputs.jsonl`.
- The required cases are all covered: tool lists, skills stated in duties, required vs preferred, certification vs
  ability, trait vs soft skill, company/product background, laws/standards, items missing from the workbooks, and a
  zero-skill posting (`syn_ai_05`).

**Runs** (prompt `skill_extraction_v8.txt` unchanged, run through the project's runner `src/extract_skills.py`;
only the output paths were redirected; same cache and retry logic):

| | Qwen | Opus |
|---|---|---|
| Provider / model | Groq `qwen/qwen3.8-27b` | Anthropic `claude-opus-5-5` (confirmed in the key's model list) |
| Settings | temp 0, `reasoning_format` hidden, JSON object, typed (skill/knowledge/tool), delay 40 s | structured output (strict schema), max_tokens 16000, no temperature sent, thinking adaptive (always on), effort = default `medium`, delay 1 s |
| Completed | **14 / 20** (stopped on request; 6 synthetic AI/Data never run) | **20 / 20**, 0 failures |
| Tokens in / out | 25,822 / 9,098 | 58,967 / 12,452 |
| Cost | free tier, no USD figure | **$0.48** at $4 / $20 per million tokens (in/out) |

**Output checks (mechanical, all completed postings)**

| Check | Qwen | Opus |
|---|---|---|
| Valid structure, allowed types | 14/14 postings | 20/20 postings |
| Evidence is an exact substring of the posting | **242/246** (4 used "…" to skip text, li_3901614633) | **360/360** |
| Duplicate skills | 0 | 0 |
| Zero-skill posting gives 0 skills | not run | yes |
| Synthetic "must-exclude" items extracted | 0 | 0 |

**Rule-violation candidates (AI-reviewed)**
- Traits turned into skills (Opus only, against rule E / v8 "never turn a personality trait into a skill name"):
  - `adaptability` from "to adapt to changing situations" (li_3900963551);
  - `teamwork` from "self-motivated team player" (syn_ai_03).
- Filler left in names (both models): `analytical skills`; Qwen also `communication skills`.
- Over 4 words (Qwen): "risk-based annual internal audit plan", "ETL / ELT design and development".
- Not violations: "certificates" (SSL/PKI), "license management", "benefit-cost analysis". My heuristics flagged
  these wrongly.

**Scores** (strict / lenient F1; matching = `src/evaluate.py match()`). Real postings vs human gold v2, all
completed postings. **n is very small** (7 IT and 3 AI/Data postings), so treat these as indications only.

| Model | Sector | Postings | P strict | R strict | F1 strict | F1 lenient |
|---|---|---|---|---|---|---|
| Qwen | IT | 7 | .758 | .703 | **.729** | .812 |
| Opus | IT | 7 | .663 | .797 | **.724** | .822 |
| Qwen | AI/Data | 3 | .813 | .803 | **.808** | .834 |
| Opus | AI/Data | 3 | .701 | .803 | **.748** | .773 |

Against gold v1 the results are nearly the same. Against proposed gold v3 (not approved), Opus leads on IT
(.780 vs .727) and Qwen leads on AI/Data (.852 vs .828).

**Synthetic, against AI-reviewed expectations (not human gold), reported separately**

| Model | Sector | Postings | F1 strict | F1 lenient |
|---|---|---|---|---|
| Qwen | IT | 3 | .951 | .984 |
| Opus | IT | 3 | .879 | .939 |
| Qwen | AI/Data | 1 | .963 | .963 |
| Opus | AI/Data | 7 | .910 | .910 |

On the one synthetic AI/Data posting both models completed (syn_ai_01), Opus scores .929 and Qwen .963.

**Opus vs Qwen on the 14 postings both completed**
- The real-posting scores are identical to the table above, because all 10 real postings were completed by both.
- Per posting (strict F1, gold v2 or AI expectation):
  - real IT: Qwen higher 4, Opus higher 3;
  - real AI/Data: Qwen 2, Opus 1;
  - synthetic: Qwen 3, tie 1.
- The two models share 219 skills (strict match). Qwen has 246 items, Opus 302.

**What the differences mean (AI-reviewed reading of the misses and extras)**
- **Opus finds more** (recall .797 vs .703 on IT). Most of its "extras" come from duty sentences: documentation,
  collaboration, requirements gathering, mentoring, user provisioning, technical support. Gold v2 does not label
  these. Some are allowed by rule C ("collaborate with cross-functional teams" → collaboration) and proposed gold v3
  adds several, which is why Opus wins on v3. Others are routine duties (v8 rule 9).
- **Qwen is more precise but misses skills stated in duties and requirements:** observability, containerization,
  systems administration, troubleshooting, AWS IAM, API testing.
- **Both are penalised by gold issues:**
  - li_3906221602 gold v1/v2 uses invented combined labels ("Audit Testing & Scope Development",
    "Team Leadership & Mentoring"), which breaks rule D; v3 fixes this.
  - Gold `Matillion` vs the posting's spelling `Matilion`: both models correctly copied the posting.
  - The Statistician gold has "legislative frameworks" but not the six named laws, while rule A says named laws
    are atomic skills. Both models extract the six laws.

**Reference matches** (both workbooks; never used to reject anything)

| Model | exact | normalised | possible alias | unmatched |
|---|---|---|---|---|
| Qwen | 23 | 17 | 74 | 132 |
| Opus | 30 | 41 | 107 | 182 |

Many valid skills are unmatched: Appium, Cypress, GitHub Actions, Entra ID, Bank Secrecy Act, CDISC SDTM, GDPR,
HIPAA, EU AI Act. The workbooks cover selected Lightcast IT and AI/Analysis sub-categories, and software
development is out of IT scope, so missing from the library ≠ not a skill (rule E). Possible aliases are leads for
a human to check, not confirmed matches.

---

## 5. Limitations
- Small n: 10 real postings in total. No significance testing is meaningful here; the per-posting results are in
  `comparison/`.
- Qwen stopped at 14/20 on request, so the comparison uses the 14 postings both completed. The synthetic AI/Data
  comparison is a single posting.
- The synthetic expectations were written by Claude, and Opus is a Claude model. Possible bias; this is the
  main reason synthetic scores are reported separately and should not decide anything.
- The model inputs differ by provider through the project runner itself: Groq receives a JSON hint and temperature 0;
  Anthropic receives a strict schema, adaptive thinking and default effort `medium`. Neither is tuned.
- The workbook semantic review is heuristic plus Claude reading, not exhaustive over 7,729 names. Lightcast pages
  were not opened.
- The ESCO/O*NET reference files (`data/reference/`) are not on this machine, so rule-E trait checks could not be run.
- The Lightcast workbooks and these outputs contain Lightcast names; the Read-me says to keep the files private.
  `review_inputs/` is not gitignored.

## 6. Next actions
1. Team decision on R1 (HIPAA form) and R4 (technical support); then align the IT workbook and gold.
2. Formally approve or keep "proposed" for A–G; mark v8 and the workbook rule-F citations accordingly.
3. Fix IT row 1065, the device-noun and framework inconsistencies, ITES and Telecommunications (`workbook_findings.csv`).
4. Extend workbook drop-down validation beyond row 602.
5. Dhanush reviews the IT decisions; check the type of the 118 unmarked certifications on Lightcast.
6. Re-audit li_3906221602 and the Statistician gold under rules A and D before using them for model choices.
7. If a model decision is needed, run both models on all 50 dev postings and compare on the same postings
   (the dev-only rule still applies).

## Files
| File | What |
|---|---|
| `workbook_findings.csv` | 165 findings: file, sheet, original row, skill, decision, issue, proposed decision, reason, review status |
| `workbook_metadata_gaps.csv`, `workbook_heuristic_dismissed.csv`, `workbook_rows.csv`, `workbook_audit.json` | bulk gaps, dismissed heuristic hits, parsed rows, counts and Summary check |
| `test_inputs.jsonl`, `inputs/postings_for_runner.csv` | the 20 postings, sector, source, selection reason, hashes, AI expectations |
| `prompt/skill_extraction_v8.txt`, `prompt/system_message_as_sent.txt` | exact prompt (byte copy) and the Groq system message |
| `results_qwen/`, `results_opus/` | `extraction_results.jsonl`, `extraction_items.csv`, scores, `model_run_metadata.json` per model |
| `run/`, `run_opus/` | raw runner outputs, logs, token logs, cache-key manifests (cache: `cache/groq/`, `cache/anthropic/`) |
| `comparison/` | common-postings scores, per-posting F1, quality flags, skill overlap |
| `scripts/` | all audit scripts (re-runnable; API calls hit the cache) |
