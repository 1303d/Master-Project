# UI v2 plan: Priyanka's redesign on the real API (plan only, nothing built)

For: Dhanush, Priyanka and the team. Branch `ui-integration-v2` (from `ui-integration`). Date 2026-12-07.
Source: `origin/feature/ui` at `7478b25` ("UI redesign: employee side, internal posting, mail, HR workforce"),
its `ui/README.md` (sections 1-12) and `ui/TEST-CASES.md`. API today: 1.2.0 (`docs/frontend_api_guide.md`).
No paid calls, no deployment in this plan.

## 0. Summary

- Her redesign changes 48 files on top of `0e8f2b5` (the commit `ui-integration` started from). New: employee
  feed / openings / profile, in-app mail, HR workforce dashboard, internal posting first, opt-in, applications,
  recognition moments. Removed: `hm-route.html`, `hr-engage.html`. Her logic for "My roles" (`hm.js`) and Step 1
  (`req.js`) is still the old base: only a role guard changed. Nothing in her branch calls the API.
- Split (Dhanush, 2026-12-07): **A** wire to the real API, **B** small additive API change (v1.3.0), **C** browser
  sample data labelled "Sample data", with her privacy rules (her README section 10).
- Effort: A about 27 h, B about 14 h, C about 8 h, deployment about 10 h: **about 59 h** in total.
  Before Dec 11 (4 days) that is not safe in full. Section 6 proposes what fits and what waits.

## 1. Her 12 differences (her README section 9) mapped to A / B / C

| # | Topic | Her UI | API 1.2.0 | Plan |
|---|---|---|---|---|
| 1 | Main use case | internal mobility first | requisition → posting | **Team decision** (framing of the demo story); no code either way |
| 2 | Personas | HM, HR, Employee | HM, HR, TA, admin | **A** for HM and HR (sign-in mapped to API personas). Employee: **C** (browser only). TA and admin: unused by her UI (see 10) |
| 3 | Numbers on screen | share bars, %, counts | no percentages or scores; reasons | **Team decision** (section 4 below) |
| 4 | Requirement grouping | Tasks / Skills, Core / Optional | four sections with reasons | **A** (four sections from the API) + Core / Optional tag (section 5); the tag itself **B** or browser: **team decision** |
| 5 | Demo role | Data Engineer (sample) | 3 stable demo roles | **Team decision**, recommendation in section 3 |
| 6 | Statuses | + Changes requested, Posted internally, Recall | Draft, With HR, Approved, Sent to TA, Posted, Filled internally | **B** |
| 7 | Posting route | Internal / External / Both | none | **B** |
| 8 | Contact | HM messages opted-in employees by name | intro request, admin simulates consent | **C** (her mail and opt-in model, browser only). Replaces the API's candidate / intro flow in the UI: **confirm** (decision D2) |
| 9 | Opt-in, applications, mail, employee match | in the browser | none | **C** |
| 10 | TA | public careers page | TA persona marks Posted | **B** (HR posts, status Posted) + public read of posted roles (**B+**, optional). TA persona stays in the API, unused by the UI |
| 11 | Sign-in | email + password (mock) | persona picker + cookie | **A**: her screen stays; the password check stays in the browser, labelled "Demo sign-in, not security"; the email maps to `POST /session` with an API persona |
| 12 | Experience, education, offer | in the role object | none | **B** (real fields on the requisition) |

## 2. Re-keying her synthetic evidence to real ids

Her set (`ui/js/evidence-data.js`) uses sample ids: tasks `T_S01`-`T_S06`, skills `SK_S01`-`SK_S17`. The real
data-engineer page (API, seniority "all") has **6 displayed task groups** (O\*NET IWA ids, e.g. `4.A.2.b.2.f`) and
**22 distinct "Needed" skills + 8 "Also common"**.

Proposal (her own 3-stage method, README 6.8, stage 3 only):
1. **Keep her messages unchanged** (stages 1-2). Re-do only stage 3, the annotation: for each message, which real
   id its `hit` span matches, at which level.
2. **Skills: a key map**, ids only, in a new `ui/js/evidence-keymap.js`, applied in `store.js` when the data loads
   (her data file stays as written). Checked against the live catalogue (`GET /skills?q=`):
   - on the data-engineer page: Python `SK4235227b51`, SQL `SKdb1dfd45b1`, Spark `SK7187dadeaa` (her "Apache Spark"),
     AWS `SK55357933a7`, Snowflake `SKb0c5516f28`, dbt `SK2a07432b1b`, data pipelines `SK95bf1454de`,
     data modeling `SK2c41d2440c`, data warehousing `SK1d006111f1`, communication `SK60c58ad2ef`, collaboration
     `SKefac6f62c3`.
   - in the catalogue but not on the page (the HM can add them, "Added by you"): Airflow `SKd6e3849969`,
     Kafka `SK16e27402a1`, ETL `SKcd22d001e3`, data quality `SK9bf6bed9f8`.
   - no clean match: streaming data, problem solving (drop, or keep as browser-only labels).
3. **Tasks: re-annotate, not map.** Her 6 tasks are finer than the API's task groups (O\*NET activities), and several
   have no clean group: e.g. her pipeline-building task fits "design databases" or "design systems" only loosely.
   A 1:1 map would merge her tasks or invent links. So Priyanka (or Dhanush) re-annotates the task part of each
   message against the 6 real group ids. This also decides the new task gap.
4. **Her section 6.8 checks, as a script** (`scripts/check_sample_evidence.py`, free, reads the API): every id in
   `ev` is a displayed group or a skill on the page (or explicitly "added by you"); `ev[id][1]` equals the number of
   messages for opted-in people; opted-out people (`p7`) have `ev` but no messages; at least one core requirement has
   no evidence (her gap `SK_S10` ETL is not on the real page, so a new skill gap is chosen, e.g. data warehousing if
   nobody shows it); at least 3 people pass her candidate rule under the new Core definition (section 5).
5. Committed files keep ids only: no task wording from postings, no Lightcast names (repo rule). Her messages are
   invented text, so they stay as they are.

## 3. Demo role: Data Engineer next to the three demo roles

Live API (1.2.0, seniority "all"; displayed = the role page's "common" rule) and the stability report
`reports/integration/map_followups.json` (median Jaccard over resamples; bar 0.70 on the full set):

| Role | Postings | Displayed task groups | Groups with an empty "Needed" | Distinct "Needed" skills | Displayed-groups stability | All-groups stability | Title match |
|---|---|---|---|---|---|---|---|
| systems / network admin | 181 | 9 | 3 | 22 | **0.82** (rank 1 of 13) | 0.83 | "Systems Administrator": covered, picker shows 2 |
| paralegal / legal assistant | 207 | 9 | 2 | 35 | **0.78** (2) | 0.70 | "Paralegal": covered, 2 |
| data scientist | 127 | 4 | 1 | 11 | **0.73** (3) | 0.73 | "Data Scientist": covered, 2 |
| **data engineer** | 209 | 6 | 1 | 22 | **0.68** (7) | 0.74 | "Data Engineer": covered, picker shows 3 (data engineer, data analyst, data scientist) |

Recommendation: **keep Data Engineer for her recognition sample, and say its limit.** Her messages are written
for data-engineering work; moving them to systems admin means writing a new set (stages 1-3), about 6-8 h more.
Data Engineer has the 3rd most postings, only 1 empty "Needed" group, and passes the full-set stability bar (0.74).
Its displayed groups are less stable (0.68, below 0.70, rank 7): the runbook's "Say this honestly" gets one line.
The three stable roles stay the click path for the API part of the story. **Team decision (D4).**

## 4. Numbers on screen (needs a team decision)

| Where | What she shows | Proposed replacement in her style |
|---|---|---|
| Step 1 (`req.js` `sig()`) | share bar + "64%" + "95% interval 52–71%" per skill | the API's reason sentence under each item (no bar) |
| Step 1 detail (`req.js` line 32) | "Asked for in 141 of 210 postings (67%; 95% interval …)" | the reason sentence; optional real count "in 141 postings" only if the team allows counts (D3) |
| Step 1 header (`req.js` line 137) | "From 210 data engineer postings." | keep as a count of real postings (a count of real events, not a share) |
| Default Core / Optional (`store.js` `defaultItems`) | task score ≥ 0.70, skill share ≥ 0.25 / 0.50 | the section decides the default (section 5), no score |
| HR review (`review.js` `share()`) | "In postings" column with % | column removed; reason sentence on hover / below |
| Employee openings (`employee.js` 271-272) | "3 of 7 core requirements" + a fill bar | keep "3 of 7 shown in recognition" (her softer wording, README 12), drop the bar |
| HR dashboard (`dashboard.js`) | attrition rate %, stacked bars, open-days meters | sample HR data, not taxonomy output: keep with "Sample data", or show counts only (people who left). D3 |
| Look inside / review / send | "5 of 7 core requirements recognised inside", moment counts | stay (counts of recognition events; allowed) |
| Front page (`index.html`) | scroll progress bar | decoration, stays |

## 5. Core / Optional on top of the four sections

The four API sections stay visible as sections, each item with its reason sentence. Core / Optional becomes a small
tag the HM can flip on each item (her design), with a default from the section:

| API section | Default tag | Why |
|---|---|---|
| Task groups the HM ticked | Core | the HM chose them |
| Needed for your tasks | Core | linked to a ticked task group |
| Also common for this role | Optional | common, not linked to the chosen tasks |
| Company standard | Optional, locked (cannot be removed) | her rule: generic skills are always Optional |
| Added by you | Core | the HM asked for it |

The reason sentence stays under every item, whatever the tag. Her candidate rule ("3 core, at least 1 task and
1 skill") then runs on these Core items. Where the tag is stored: **B** (an `importance` field on requisition items,
so HR sees it) or browser only (D5).

## 6. Effort and risk (hours of build + test, both backends)

| Part | Work | Hours | Risk |
|---|---|---|---|
| A1 | Merge her HTML/CSS with our hooks (3-way per file against `0e8f2b5`: 32 files, 0-6 conflicts each) | 4 | low |
| A2 | Sign-in mapped to personas; header names with "(sample)" | 2 | low |
| A3 | Title search: picker + "not covered" in her My roles and front page | 2 | low (logic unchanged on her side) |
| A4 | Step 1: four sections + reasons + Core / Optional tag in her layout | 5 | medium (her pages are synchronous; ours await the API) |
| A5 | Requisitions and statuses through the API on her HM, HR and careers pages (`store.js` async) | 8 | **high**: every page that reads roles must wait for data |
| A6 | Tests: e2e for her screens, hard-case UI selectors, 3-browser check, both backends, full suite | 6 | medium |
| B1 | v1.3.0 statuses and moves (Changes requested, Posted internally, Recall, HR posts, Both) | 5 | **medium-high**: `0002` has a CHECK on status, so migration `0006` rebuilds the table on SQLite and swaps the constraint on Postgres |
| B2 | Route, experience, education, offer fields (+ item `importance` if D5 = B) | 3 | low |
| B3 | Tests, spec, contract, transcript, guide ("Changed in 1.3.0"), both backends | 4 | low |
| B+ | Public read of posted roles (careers page, employee openings) | 2 | low (optional) |
| C1 | Re-key: key map, re-annotation helper, the 6.8 check script | 4 (+ Priyanka's annotation time) | medium (depends on D4) |
| C2 | Her employee, mail, dashboard pages kept on browser data, labelled; roles read from the API | 4 | medium |
| Deploy | Render + Cloudflare Pages, access code, banner, health, nightly reset, live tests (earlier proposal) | 10 | medium |

Realistic before Dec 11 (about 4 working days, with reviews):
- **Do:** A1-A6, B1, B3 (statuses only), C1-C2 with Data Engineer kept. About 44 h. Freeze on **Dec 10, 12:00**:
  if the v2 e2e and the 3-browser check do not pass by then, the demo runs on today's tested `ui-integration`.
- **Wait until after the demo:** B2 (route, experience, education, offer as real fields: until then browser only,
  hidden when hosted), B+ (public careers read), the HR dashboard numbers decision, moving the sample to another role,
  and **deployment** (unless the freeze passes early: deployment adds about 10 h and needs your accounts).

Effects on tests: the 17-step e2e keeps its story (sign in, title search, picker, Step 1 checks, send, HR, posting),
but steps 9-13 (recognition, candidates, intro, simulated consent) change to her flow (Look inside with opted-in
names, Message, Apply) if D2 is confirmed. The hard-case UI part keeps the same yaml; only the selectors move. The
3-browser check becomes HM, HR and Employee (TA is no longer in her UI) unless D6 keeps TA.

## 7. Decisions needed

- **D1** Main use case: lead the demo with internal mobility (her framing) or with the requisition (today's)?
- **D2** Her opt-in model replaces "no names before consent" and the admin-simulated consent in the UI (C). Confirm,
  and say whether the API's candidate / intro endpoints stay unused in the demo.
- **D3** Numbers (section 4): reasons only, or reasons + real counts; HR dashboard percentages yes / no.
- **D4** Demo role for her sample: keep Data Engineer (recommended) or move to systems / network admin.
- **D5** Core / Optional tag stored in the API (B) or in the browser.
- **D6** TA persona: drop from the UI (her design: HR posts) or keep for the 3-browser check.
- **D7** Scope before Dec 11 (section 6) and the Dec 10 freeze rule; deployment before or after the demo.
