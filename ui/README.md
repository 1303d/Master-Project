# Rolesmith UI

The frontend for the skill-taxonomy capstone (Northeastern × Workhuman). A hiring manager defines a role from
job-posting data. Recognition evidence shows who inside the company already does that work. HR reviews the role and
sends it out.

Plain HTML, CSS and JavaScript: no build step, no framework, no packages. Every page is a separate HTML file. State
lives in the browser (`localStorage`) until the API is connected.

> **Status (branch `ui-integration`):** connected to the API v1.1.2. Start both with `docker compose up -d` and open
> <http://localhost:3000>. What changed, the call map and the remaining browser-only fields:
> `docs/ui_integration_notes.md`. Sections 1, 4 and 5 below describe the earlier sample-data version.

---

## 1. Run it

```bash
cd ui
python3 -m http.server 3000
```

Open **http://localhost:3000**. Use port 3000: the API's CORS default allows `http://localhost:3000` and
`http://localhost:5173` only (`docs/frontend_api_guide.md`, section 2). Opening the HTML file directly (`file://`) works
for the sample-data version, but cannot send the API session cookie.

Demo logins (mock sign-in, any machine; **not real security**, the password is checked in the browser):

| Email | Password | Persona |
|---|---|---|
| `maya@nwh.com` | `demo` | Hiring manager (HM) |
| `ana@nwh.com` | `demo` | HR partner |

To reset all demo data: in the browser console, run `localStorage.clear()` and reload.

---

## 2. Screens and flow

| Page | Who | What it does |
|---|---|---|
| `index.html` | everyone | Front page: type a job title (HM) or "N work to do" (HR). News feed is a fixed Nov 2026 snapshot. |
| `signin.html` | everyone | Mock sign-in. |
| `hm.html` | HM | My roles: list with status chips, New badge for HR updates, Mark as read, create a role. |
| `hm-requirements.html` | HM | Step 1: tasks and skills, Core / Optional, experience, education, add / remove items. |
| `hm-evidence.html` | HM | Step 2 "Look inside": recognition evidence per requirement; Candidate A–C; ask HR for an intro. |
| `hm-route.html` | HM | Step 3: hiring route Internal / External / Both; intro request status. |
| `hm-send.html` | HM | Step 4: summary, note to HR, Send / Recall / Send again; HR's note when sent back. |
| `hr.html` | HR | My reviews: roles to review or send, intro requests, already reviewed (with applicant count). |
| `hr-review.html` | HR | Step 1: what was asked for; candidates and intros (They agreed / declined); offer; Approve / Request changes. |
| `hr-send.html` | HR | Step 2 "Send it": Internal / External / Both; for Both, filled inside or post externally. |
| `hr-engage.html` | HR | Content engagement: search a posted role by ID or title; charts (external roles only). |
| `ta.html` | public | Careers list of live roles; `ta.html?id=RS-…` shows one job posting. No recognition data ever. |

Status flow used by the UI:

```
Draft -> With HR -> Approved -> Posted internally -> Posted
                 \-> Changes requested -> (HM edits) -> With HR
                                         Posted internally -> Filled internally
HM can Recall: With HR -> Draft
```

---

## 3. File map

```
ui/
  *.html                 one file per screen (section 2)
  css/style.css          all styles; theme variables at the top (--navy, --amber, --orange, fonts)
  js/data.js             SAMPLE market data, demo users, sample roles, news snapshot          -> replaced by the API
  js/evidence-data.js    SYNTHETIC recognition data: 10 fictional employees + messages        -> replaced by API sample
  js/engagement-data.js  SYNTHETIC engagement numbers for posted roles                       -> stays sample (no source)
  js/store.js            ALL reads and writes of roles + shared helpers                      -> the main swap point
  js/session.js          page guard: no signed-in user -> signin.html
  js/usermenu.js         avatar menu, notification count, sign out
  js/stepper.js          sidebar step links, status chip, marks HR updates as read
  js/app.js              front page          js/auth.js     sign-in
  js/hm.js               My roles            js/req.js      HM step 1
  js/evidence.js         HM step 2           js/route.js    HM step 3        js/send.js     HM step 4
  js/hr.js               HR home             js/review.js   HR step 1        js/hrsend.js   HR step 2
  js/engage.js           Content engagement  js/ta.js       careers + posting
```

Script order matters (no modules): every page loads `data.js` → `evidence-data.js` → `store.js` → `session.js` →
`usermenu.js` → (`stepper.js`) → its own page script. Page scripts only call functions from `store.js`; they never read
`data.js` arrays directly, except where noted in section 4.

---

## 4. Every piece of sample data: where it is used and what replaces it

**Legend:** *Sample* = placeholder for real pipeline data. *Synthetic* = invented, no real source exists yet
(backend design doc gap **G9**: recognition, candidates, pay bands, engagement).

### 4.1 Market data (`js/data.js`): replace with the API

| Constant | Kind | Shape | Used by | Replace with |
|---|---|---|---|---|
| `TITLE_TO_ROLE` | Sample | `{title_norm, sector, role_group, n_postings}` (one row: data engineer) | `matchRole()` in store.js → req.js header, `getItems()` | `POST /roles/match` or `GET /roles` |
| `ROLE_TASKS` | Sample | `{task_id, task_text, score}` | `defaultItems()` → step 1 Tasks | `GET /roles/{id}/tasks` (task groups, `iwa_id`, `iwa`) |
| `ROLE_SKILLS` | Sample | `{canonical_skill_id, display_label, kind, n_postings, n_role_postings, share}` (mirrors `v_role_skill_frequency`) | `defaultItems()` → step 1 Skills, share bar + 95% interval | `POST /requirements/suggest` |
| `GENERIC_SKILLS` | Sample | list of labels | `defaultItems()`: these are tagged `soft` ("general") | `company_standard` section |
| `SKILL_EVIDENCE` | Sample (written for the demo) | `{canonical_skill_id, snippet}` (mirrors `v_skill_evidence`; company as `[company]`) | req.js "Details" under a skill | `GET /skills/{id}/why?role=` |
| `USERS` | Sample | `{email, password, name, role 'HM'|'HR', title, home}` | auth.js, usermenu.js | `GET /personas`, `POST /session`, `GET /users/me` |
| `SAMPLE_ROLES` | Sample | role objects (4.4) | `loadRoles()` when nothing is saved | `GET /requisitions` |
| `NEWS`, `NEWS_SNAPSHOT_AT` | Fixed snapshot | `{tag, title, note, url}` | front page feed only | stays (not data) |

Default Core / Optional rule (`defaultItems()` in store.js): task Core if `score >= 0.70`; skill shown if
`share >= 0.25`, Core if `share >= 0.50`; generic skills always Optional.

### 4.2 Recognition evidence (`js/evidence-data.js`): synthetic

Ten **fictional** employees for **one demo role** (Data Engineer). Requirement ids match `ROLE_TASKS` / `ROLE_SKILLS`.
Two core requirements (`T_S02` data models, `SK_S10` ETL) have **no** evidence on purpose, so the page shows gaps.

| Constant | Shape | Used by | Replace with |
|---|---|---|---|
| `PEOPLE` | `{id, name, team, optIn, ev: {reqId: [level, moments]}}` | `evidenceFor()`, `candidatesFor()`, HR names | `GET /recognition/summary?req=`, `GET /candidates?req=` |
| `CAND_MSGS` | `{personId: {reqId: [{award, value, from, when, congrats, level, task, pre, hit, post}]}}` | `messagesFor()` → step 2 Evidence, "Read their moments" | API sample messages (if added) |
| `EXTRA_REC` | `{text, rec, ppl, why}` | step 2 "Recognised here, but not core" | none yet |
| `MIN_CORE_FOR_CANDIDATE` = 3, `EVIDENCE_MONTHS` = 12 | constants | candidate rule, labels | API thresholds |

Rules built into this data (keep them when the API version arrives):
- A **moment** counts only if its written text matched the requirement. For opted-in people, `moments` equals the
  number of messages in `CAND_MSGS`.
- `optIn: false` people (p7) are **counted** in totals but never named, listed or quoted.
- The HM sees only the highlighted words (`hit`), never the whole message, and the sender only as "a teammate in {team}".
- **Candidate rule** (`candidatesFor()`): opted in, shows ≥ 3 core requirements including ≥ 1 task and ≥ 1 skill.
  Ranked by number of core requirements, then moments. Labelled Candidate A, B, C. A name reaches the HM only after
  HR records that the person agreed.

### 4.3 Engagement (`js/engagement-data.js`): synthetic, stays sample

`engagementFor(role)` returns the same numbers for the same role every time (seeded from the role number):
views, applicants, applicants per day (14 days), funnel, gender (self-reported; hidden below `GENDER_MIN` = 10
answers), withdrawals with reasons, sources, and how often applicants mention each core skill (`SKILL_MENTIONS`).
Charts are shown for **externally posted** roles only; internal postings get a summary without charts or gender.
Replace with `GET /engagement?req=` where it returns metrics; otherwise keep the sample label visible.

### 4.4 App state (`localStorage`): replace with requisition endpoints

| Key | Holds | Set by | Replace with |
|---|---|---|---|
| `rs_user` | `{name, role, title}` of the signed-in user | auth.js | session cookie + `GET /users/me` |
| `rs_roles` | array of role objects (below) | `saveRoles()` in store.js only | `/requisitions` endpoints |
| `rs_title` | a title typed on the front page before signing in | app.js, consumed by hm.js | stays (UI-only) |

Role object (one requisition):

```js
{
  id: 'RS-1041', title: 'Data Engineer', owner: 'Maya Chen',
  status: 'Draft' | 'With HR' | 'Changes requested' | 'Approved' | 'Posted internally' | 'Posted' | 'Filled internally',
  updated: '4 Dec', sent: '4 Dec', reviewed: '4 Dec', postedOn: '4 Dec',
  reqs: { experience: '3–5 years', education: "Bachelor's degree",
          items: [{ id, kind: 'task'|'tool'|'concept'|'skill'|'soft', label, tag: 'Core'|'Optional',
                    source: 'market'|'manual', score?, n?, N? }] },
  route: 'Internal' | 'External' | 'Both',          // HM's request (step 3)
  postType: 'Internal' | 'External' | 'Both',       // HR's decision (HR step 2)
  intros: [{ personId, label: 'Candidate A', status: 'Requested'|'Agreed'|'Declined', when, answered?, seen? }],
  hmNote, hrNote,                                    // notes between HM and HR
  offer: { loc, type: 'On-site'|'Hybrid'|'Remote', min, max },
  seen                                               // last status the HM has seen (notifications)
}
```

---

## 5. How to connect the API

All role reads and writes go through **`js/store.js`**. Replace function bodies there; keep the names, and the pages
keep working.

| store.js function | Today | With the API |
|---|---|---|
| `loadRoles()` / `getRole(id)` | read `rs_roles` | `GET /requisitions`, `GET /requisitions/{id}` |
| `createRole(title, owner)` | new `RS-…` id, status Draft | `POST /requisitions` |
| `updateRole(id, changes)` | merge + save | `PUT …/items`, `PATCH …`, `POST …/transitions` (send `row_version`) |
| `matchRole(title)` | `TITLE_TO_ROLE` lookup | `POST /roles/match` |
| `defaultItems()` / `getItems(role)` | from `ROLE_TASKS` + `ROLE_SKILLS` | `GET /roles/{id}/tasks` + `POST /requirements/suggest` |
| `evidenceFor()` / `messagesFor()` / `candidatesFor()` | from `PEOPLE` + `CAND_MSGS` | `GET /recognition/summary`, `GET /candidates` |
| intro handling (`role.intros`, `introText()`) | in the role object | `/intro-requests` |
| `engagementFor(role)` | engagement-data.js | `GET /engagement?req=` |

Things to know:
1. Today every store function is **synchronous**. API calls are `async`; each page's `init()` / `render()` then awaits
   the data first. Do one page at a time and test after each.
2. Send every request with `credentials: 'include'` (session cookie).
3. Keep the "Sample data" labels on recognition, candidate and engagement panels while the API returns
   `provenance: "sample"`.

**Suggested order:** sign-in/personas → My roles list → step 1 requirements → status moves (send, approve, send back) →
recognition and candidates → intros → engagement.

---

## 6. Differences from `docs/frontend_api_guide.md` (v1.1.1)

The team agreed to keep this UI design. These points differ from the API guide as written, so each needs a decision
when connecting (change the UI, or extend the API):

| Topic | This UI | API guide |
|---|---|---|
| Numbers on screen | posting share %, 95% interval, % bars, engagement % | no percentages or scores; show `reason` sentences |
| Requirement grouping | Tasks / Skills, tagged Core or Optional | Needed for your tasks · Also common for this role · Company standard · Added by you |
| Task input | tasks listed directly | HM ticks task groups first, then skills are suggested |
| Demo role | Data Engineer (sample) | systems-network-admin, paralegal-legal-assistant, data-scientist |
| Statuses | adds Changes requested, Posted internally | Draft, With HR, Approved, Sent to TA, Posted, Filled internally |
| Hiring route | Internal / External / Both | not in the API |
| Intros | HR records agreed / declined | HM requests; admin persona simulates the employee's consent |
| TA | public static careers page | TA persona marks Posted |
| Sign-in | email + password (mock) | persona picker + cookie session |
| Experience, education, offer | in the role object | not in the API |

---

## 7. Privacy rules the UI follows

- No posting ID or company name is shown; evidence snippets use `[company]`.
- The HM never sees a name before the person agrees. Opted-out people are counted, never named or quoted.
- The HM sees only the matched words of a recognition message; the sender is shown only by team.
- Gender is self-reported, aggregate only, hidden below 10 answers; internal postings show no charts or gender.
- The careers page and job posting never show recognition or candidate data.
- Every invented number is labelled "Sample data" on screen.
- No secrets in this folder. The mock sign-in is **not** security: the real check belongs on the server.
