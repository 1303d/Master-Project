# UI ↔ API integration notes (for Priyanka)

Branch `ui-integration`, made from tag `demo-2026-12-11` (API 1.1.2), with `ui/` from your branch `feature/ui`
(`0e8f2b5`). Nothing is merged, and nothing was pushed to your branches. Run it with
`docker compose up -d`: the API is at <http://localhost:8000>, and the UI is at <http://localhost:3000>.

## 0. UI v2 (branch `ui-integration-v2`, API 1.3.0), 2026-12-07: please check

Your redesign from `feature/ui` (`7478b25`), imported unchanged in commit `9b86a31`, then wired to the API. Plan and
decisions: `docs/ui_v2_plan.md`. Nothing merged; nothing pushed to your branches. Sections 1-8 below describe the
first integration (`ui-integration`); this section lists what changed for v2.

### 0.1 For you to check

1. **Task ids mapped to real task groups by meaning** (`ui/js/evidence-keymap.js`). Your tasks are finer than the
   API's task groups, so each was matched by what its messages' highlighted words describe:
   - `T_S01` build pipelines into the warehouse → `4.A.3.b.2.f` "Develop operational or technical procedures or
     standards." (its example tasks are about developing data pipelines)
   - `T_S02` data models (your task gap) → `4.A.2.b.2.f` "Design databases." (still a gap: nobody shows it)
   - `T_S03` monitor data quality, fix failures → `4.A.3.b.6.h` "Maintain operational records." (its example tasks
     are about the health of data connections and pipelines)
   Skills map one to one (Python, SQL, Spark, ...). Streaming data and problem solving have no clean match (unused).
   Your `evidence-data.js` is unchanged; the map is applied when it loads.
2. **Changed numbers** (real Data Engineer page, demo ticks the 3 groups above):
   - Core requirements: 23 (3 task groups + 18 "Needed" skills + Python and SQL marked Core by the HM), not 7.
   - Python and SQL are "Also common for this role" on the real page, so they start Optional. The demo HM marks
     them Core; without that only one person passes your candidate rule.
   - Candidates: **Marcus Owens is Candidate A** (4 core shown: he also shows data quality, which is "Needed" on the
     real page), then Amara Okafor (3) and Sofia Ramos (3). Hannah Brooks is counted, never named.
   - Built-in gaps: task group "Design databases." and the skill data modeling (your ETL gap is not on the real page).
   - Look inside headline: "6 of 23 core requirements recognised inside"; the 17 others are in a collapsed list
     "Not seen in recognition yet". Each candidate's own "gaps" number is unchanged (core minus shown).
   Checked by `scripts/check_sample_evidence.py` (your README 6.8 checks; also a test).
3. **Screen changes from decision D3** (market data: reason sentences only): step 1 has no share bars, percentages
   or intervals; each skill shows the API's reason line. Task groups come first ("Tasks"), then the four skill
   sections (Needed for your tasks, Also common for this role, Company standard, Added by you). Your Core/Optional
   tag, stats tiles and teaser stay. Recognition counts on Look inside stay.
4. **Employee view**: employees sign in as one read-only API persona (`u-emp`, shared by Amara and Hannah; the browser
   keeps who signed in). It sees posted roles only, and the API gives employees no owner names. The demo workspace has one hiring manager,
   so the employee's sample layer names Maya as the contact (team, "Ask", application mail): `demoHiringManager()`
   in `store.js`. Applications, mail and the opt-in switch stay in the browser (your sample layer), so they show up
   only for people signed in on the same browser (the e2e runs them that way).
6. Saves on step 1 now run one after another (`queued()` in `store.js`): two quick changes used to send the same
   row version, and the API refused the second (409).
5. Small items: "Design databases." keeps the API's full stop inside sentences; step 3 note: the HR offer salary is
   optional (both or neither), as in your form.

### 0.2 Checks run on v2 (local, sqlite, 2026-12-07)

- `scripts/ui_e2e.py` (rewritten for v2: HM, HR and employee windows; your I1-I30 flow): 16 / 16, no page errors.
- Hard-case suite, same yaml (`scripts/hard_cases.py`, sign-in now through your form): API 21/22, 7/8, 10/10,
  14/14, duty 5/11; UI 19/22, 8/8, 10/10, 11/11, no page errors: the same as before v2 (section 8).
- `scripts/check_sample_evidence.py` (your 6.8 checks): all pass.

### 0.3 Files changed since your import (`git diff 9b86a31 -- ui`)

| File | Change |
|---|---|
| all pages (`*.html`) | script tags → `js/api.js` + `boot([...])` (loads the API data, then your scripts); `evidence-keymap.js` after `evidence-data.js` |
| `signin.html`, `js/auth.js` | sign-in also opens the API session of the persona (`apiUser`); line "Demo sign-in, not security" |
| `js/data.js` | `apiUser` on Maya (`u-hm`), Ana (`u-hr`), Amara and Hannah (`u-emp`) |
| `js/api.js` | `boot()`, API base, errors, persona → your user; employees skip the status history (closed to them) |
| `js/store.js` | same function names; roles, items, statuses, details from the API; your mail / opt-in / applications part unchanged |
| `js/usermenu.js` | sign-out also ends the API session |
| `hm.html`, `js/hm.js` | role family picker and "not covered yet" box (API `/roles/match`) |
| `hm-requirements.html`, `js/req.js` | task groups + four sections with reasons; your tag, stats and teaser; experience and education saved to the API |
| `js/evidence.js` | route saved to the API; core coverage headline and collapsed gap list |
| `js/send.js`, `js/review.js`, `js/hrsend.js` | send / recall / request changes / approve (+ offer) / post / filled are API status moves |
| `js/evidence-keymap.js` (new) | your ids → real ids (0.1) |
| `css/theme.css` | a block at the end for the new elements, in your tokens |

## 1. Why the changes

Before, every screen ran on sample data in `localStorage`, and nothing called the API (your README, section 5).
For the Dec 11 demo, the screens now read and write through the API. I kept your page design, CSS, page names and
`store.js` function names. Where the API has no field yet, the value stays in the browser and is listed in section 4.

The API display rules (`docs/frontend_api_guide.md` section 4) changed these parts of your design:
- **Step 1:** there are no percentages, 95% intervals or share bars. The HM ticks **task groups**. Skills then show in
  four sections (Needed for your tasks · Also common for this role · Company standard · Added by you), each with
  its reason sentence.
- **Core / Optional:** removed from step 1, because the API does not store it. Every saved item counts.
- **Sign-in:** a persona picker (`GET /personas`, `POST /session`) replaces the email and password.
- **Intro consent:** the employee answers (simulated by the Demo Admin persona), not HR. HR's "They agreed /
  They declined" buttons are gone.

## 2. Call map (screen → endpoint, before → now)

| screen | file | before | now |
|---|---|---|---|
| every page | `js/api.js` (new) | – | `boot()`: `GET /users/me`, `GET /requisitions`, `GET /requisitions/{id}/history` per row, `GET /requisitions/{id}` for `?id=`; then loads the page scripts |
| sign-in | `signin.html`, `js/auth.js` | `USERS` email/password (mock) | `GET /personas`, `POST /session`, `GET /users/me` |
| sign out | `js/usermenu.js` | clear localStorage | `DELETE /session` |
| front page | `js/app.js` | `rs_roles` count | `hrQueue()` from the API list |
| My roles (HM) | `hm.html`, `js/hm.js` | `createRole()` in localStorage | `GET /roles` (role family list), `POST /roles/match` (candidates to pick from, API 1.2.0), `POST /requisitions` |
| Step 1 requirements | `hm-requirements.html`, `js/req.js` | `ROLE_TASKS`, `ROLE_SKILLS`, `SKILL_EVIDENCE`, share %, Wilson interval | `GET /roles/{id}/tasks`, `POST /requirements/suggest`, `PUT /requisitions/{id}/items`, `GET /skills?q=`, `GET /skills/{id}/why` |
| Step 2 evidence | `js/evidence.js` | `PEOPLE`, `CAND_MSGS`, `EXTRA_REC` (fictional) | `GET /recognition/summary`, `GET /candidates`, `GET /intro-requests`, `POST /intro-requests` |
| Step 3 route | `js/route.js` | route + intros in localStorage | route stays local; candidate count and intros from the API |
| Step 4 send | `js/send.js` | status in localStorage | `POST /requisitions/{id}/transitions` (Draft → With HR, note optional) |
| HR home | `js/hr.js` | localStorage queue, HR answers intros | API list; the intro section says who answers |
| HR review | `js/review.js` | share %, people by name | items by section with reasons; `GET /candidates` (names only for opted-in people); transitions With HR → Draft (note required) / → Approved |
| HR send | `js/hrsend.js` | Posted internally / Posted | transition Approved → Sent to TA, or → Filled internally (with a note) |
| TA | `ta.html`, `js/ta.js` | public careers page from localStorage | TA persona: `GET /requisitions`, history (no names or notes), transition Sent to TA → Posted |
| Demo admin | `consent.html`, `js/consent.js` (was admin.html; auth-approval: admin.html is the Access page) | – | `GET /intro-requests/pending`, `POST /intro-requests/{id}/respond`; the screen says "simulated" |
| Engagement | `js/engage.js`, `js/engagement-data.js` | synthetic | **still synthetic**, labelled "Sample data" (only the seed works with API IDs now) |

**Before the change:** every call was mocked, and none called an endpoint that does not exist. These display rules
were not followed: share %, intervals and bars on steps 1–2 and HR review; no reason sentences; no empty-state
sentence; Core/Optional re-sorting. "(sample)" names and the "simulated" consent did not exist.

## 3. Files changed

New:
- `ui/js/api.js`, `ui/consent.html`, `ui/js/consent.js`
- `scripts/ui_e2e.py` (browser test)
- this file

Rewritten:
- `ui/js/store.js` (same function names; async writes added: `matchRole`, `createRole`, `moveRole`, `saveItems`,
  `loadEvidence`)
- `ui/js/req.js`, `ui/js/evidence.js`, `ui/js/auth.js`, `ui/js/ta.js`

Edited:
- `ui/js/hm.js`, `route.js`, `send.js`, `hr.js`, `review.js`, `hrsend.js`, `usermenu.js`, `app.js`, `engagement-data.js`
  (the seed)
- every page script guard (each persona goes to its home page)
- `ui/css/style.css` (rules added at the end)

HTML:
- each page loads `api.js`, then `boot([...])` with its old scripts, in the same order. `evidence-data.js` is no longer
  loaded (the file stays).
- `signin.html` (persona list), `hm.html` (role family select), `hm-requirements.html` (the four section boxes),
  `hm-evidence.html` (Sample data chip moved next to the data)

Outside `ui/`:
- `docker-compose.yml` (`ui` service, CORS), `tests/test_docker_setup.py` (1 test), `docs/demo_runbook.md` (start
  line), `.gitignore` (screenshots)

No backend code changed.

## 4. Still in the browser only (gaps; each needs an API field or a decision)

| UI field | where | API |
|---|---|---|
| Hiring route (Internal / External / Both), HR's send choice | steps 3, HR send | none |
| Offer (location, type, salary) | HR review, job posting | none |
| Experience, education | step 1 | none |
| Skills the HM removed from a suggestion | step 1 | none (the PUT just leaves them out) |
| "Seen" marks (New chip, counts) | My roles, menu | none |
| HM Recall (With HR → Draft) | step 4 | not allowed for the HM: only HR sends back |
| "Posted internally" | HR send | no such status; all choices go to Sent to TA |
| Engagement charts | HR engagement | `GET /engagement` has 3 sample metrics, for the seeded requisition only |

These are per browser, so the HM and HR see the same route and offer only on one machine.

## 5. Things to know

- `ui/js/api.js` sets the API address: `http://localhost:8000`. To change it, run
  `localStorage.setItem('rs_api', 'http://localhost:8001')` in the browser console.
- Open the UI on `localhost`, not `127.0.0.1`. The API allows `http://localhost:3000` and `http://localhost:5173`.
- **Candidate labels:** the API fixes a person's label (Candidate A, B, …) the first time `GET /candidates` sees them.
  So the UI calls it only from step 2 on, after step 1 is saved. Otherwise the list can start at "Candidate D".
- Requisition IDs are UUIDs. The screen shows `RS-` plus the first 4 characters (`shortId()` in `store.js`); links
  keep the full ID.
- The owner's name is not in the requisition. The UI takes it from the first "→ With HR" history entry.

## 6. Browser check

`python scripts/ui_e2e.py` (needs `pip install playwright` and `playwright install chromium`; the API and UI running;
a reset store) drives the runbook story through the UI:
- all three demo roles;
- the empty-state preview;
- HR send-back and approve;
- TA;
- the simulated consent.

It also checks these display rules:
- no percentages;
- a reason under every skill;
- task groups in the API's order;
- no names before consent;
- "simulated" on the consent screen.

Results: `reports/integration/ui_e2e_results.json`. Screenshots: `reports/integration/ui_e2e/` (local only, not in git:
role pages show real task wordings).

## 7. Hard-case suite (2026-12-06)

Cases and pass rules: `tests/e2e/hard_cases.yaml` (65 inputs, committed before the first run). Run it against any
deployment with one command:

    python scripts/hard_cases.py --api http://localhost:8000 --ui http://localhost:3000 --load-users 20 --load-seconds 300 --restart-cmd "docker compose restart api"

Then reset the store: every run creates drafts.

| category | API | UI |
|---|---|---|
| in-scope niche titles (right role in top 3) | 21 / 22 | 18 / 22 (the UI takes only the top match) |
| ambiguous titles (candidates, not one confident match) | 7 / 8 | 0 / 8 (the UI makes a draft without asking) |
| out-of-scope titles ("not covered") | 0 / 10 | 0 / 10 (always a forced role) |
| messy input (no 5xx, sensible answer) | 14 / 14 (after the blank-input fix) | 11 / 11 |
| duty paraphrases (right task group in top 3) | 5 / 11 | n/a (no duty input in the UI) |

- **Latency:** p95 over all suite calls was 153 ms.
- **Load:** 20 simulated users ran the demo story for 5 minutes. 741 stories completed and 20,774 requests were sent,
  with 1 client timeout (0.005%) and p95 941 ms.
- **Session:** the session survives `docker compose restart api`.

**Fixed (with tests):**
- A title or duty of only spaces now gets 422 (it used to match the empty string).
- Concurrent writes failed with "database is locked" (9 errors of type 500 in the first load run). The app-state store
  now uses WAL and a 30 s busy timeout (`app/state.py`).

**Decided and shipped 2026-12-06 (API 1.2.0, section 8):**
- **Out-of-scope matching:** the proposed fix is a fixed cut-off on the raw best title similarity (τ = 0.795,
  `scripts/title_scope_threshold.py`, chosen on existing data, not on this suite).
- **UI:** show the top 3 role families to choose from, in place of taking the first one silently.
- **`GET /requisitions`:** it did one lookup per row (p95 9.4 s at about 740 drafts). Fixed: one query (see below).

## 8. Role family picker (API 1.2.0, 2026-12-06)

The UI no longer picks the role family by itself. Files: `ui/js/hm.js`, `ui/hm.html` (one `#pick` box, the list's
first option now reads "Role family: suggest from title"), `ui/js/store.js` (`matchRole` returns the whole response),
`ui/css/style.css` (3 rules at the end).
- **Title search:** "Create" with "suggest from title" calls `POST /roles/match` and shows its candidates (up to 3)
  as buttons, plus "None of these, choose from all roles" (shows all 13). The draft is made only when the HM clicks a
  role. No scores are shown.
- **Not covered** (`covered: false`): the box shows the API's sentence as is, and all 13 roles to choose from. The
  "None of these" link is left out on this screen, because the list is already the full list.
- **Explicit choice:** a family picked in the list before "Create" still makes the draft directly.
- A title typed on the front page (`rs_title`) now opens the same picker; it used to make a draft at once.
- Tests: `scripts/ui_e2e.py` step 1 checks the not-covered screen (sentence, 13 roles, no draft); steps 2, 16 and 17
  click the role in the picker. `scripts/hard_cases.py` (UI part) clicks an expected role only when the picker offers
  it, and reads the picker's message for the not-covered check.

### Hard-case suite after API 1.2.0, the picker and the one-query list (sqlite, 2026-12-06)

Same yaml, same pass rules. UI runner: see section 8.

| category | API before → after | UI before → after |
|---|---|---|
| in-scope niche titles | 21 / 22 → 21 / 22 | 18 / 22 → 19 / 22 (I03, I04, I08 are now "not covered": no candidate to click) |
| ambiguous titles | 7 / 8 → 7 / 8 | 0 / 8 → 8 / 8 |
| out-of-scope titles | 0 / 10 → 10 / 10 | 0 / 10 → 10 / 10 |
| messy input | 14 / 14 → 14 / 14 | 11 / 11 → 11 / 11 |
| duty paraphrases | 5 / 11 → 5 / 11 | n/a |

- Suite p95: `/roles/match` 164 ms, `/tasks/match` 140 ms, `GET /requisitions` 10 ms.
- Load (20 users, 5 min): 942 stories, 26,376 requests, 0 errors, p50 105 ms, p95 860 ms (before: 1 timeout, p95
  941 ms). `GET /requisitions` p95 under load: 878 ms (before: 9,381 ms).
- Session across `docker compose restart api`: OK.
