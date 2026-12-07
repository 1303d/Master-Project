# Rolesmith UI

The frontend for the skill-taxonomy capstone. **Internal mobility first:** a hiring manager defines a role from
job-posting data, then looks inside the company. Recognition evidence shows who already does that work. Employees who
are open to internal moves can be contacted and can apply. HR reviews the role and posts it inside, outside, or both.

Plain HTML, CSS and JavaScript: no build step, no framework, no packages. Every page is a separate HTML file. State
lives in the browser (`localStorage`) until the API is connected.

> **Status:** every screen works end to end on **sample and synthetic data**. Nothing is connected to the API yet.
> This README lists every piece of sample data, the exact shape the UI expects, and what replaces it, so each endpoint
> can be wired in one at a time. **Section 6 is the full specification of the synthetic candidate data.**

Contents: 1 Run · 2 Screens and flows · 3 Design · 4 File map · 5 Sample data and app state ·
**6 Synthetic candidate data (spec)** · 7 Other synthetic data · 8 Connecting the API · 9 Differences from the API
guide · 10 Privacy rules · 11 Testing · 12 Future work

---

## 1. Run it

```bash
cd ui
python3 -m http.server 3000
```

Open **http://localhost:3000**. Use port 3000: the API's CORS default allows `http://localhost:3000` and
`http://localhost:5173` only (`docs/frontend_api_guide.md`, section 2). Opening the HTML files directly (`file://`)
cannot send the API session cookie.

Demo logins (password `demo` for all). This is a **mock sign-in, not security**: the password is checked in the
browser and is never stored.

| Email | Persona | Notes |
|---|---|---|
| `maya@northbeam.io` | Hiring manager (Maya Chen, Data Platform) | owns RS-1033, RS-1036, RS-1039 |
| `ana@northbeam.io` | HR partner (Ana D.) | reviews and posts every role |
| `amara.okafor@northbeam.io` | Employee (Amara Okafor, person `p1`) | **open** to internal moves: named to HMs |
| `hannah.brooks@northbeam.io` | Employee (Hannah Brooks, person `p7`) | **not open**: counted, never named |

Northbeam Systems is a **fictional** company; every person in the demo is fictional.
To reset all demo data: in the browser console run `localStorage.clear()`, then reload.

---

## 2. Screens and flows

| Page | Who | What it does |
|---|---|---|
| `index.html` | public, HM, HR | Front page (animated). HM: type a job title to start a role. HR: "N work to do → Review". Employees are sent to their feed. |
| `signin.html` | everyone | Mock sign-in; each persona lands on their home. |
| `hm.html` | HM | My roles: status tags, "New" for HR updates, Mark read, create a role. |
| `hm-requirements.html` | HM | Step 1: tasks and skills (Core / Optional), experience, education, add / remove. |
| `hm-evidence.html` | HM | Step 2 "Look inside": what recognition shows per requirement, named candidates (opted in only), their moments, Message, then **Post internally** or **Hire externally**. |
| `hm-send.html` | HM | Step 3: summary, note to HR, Send / Recall; HR's note if sent back; applicant count once posted. |
| `hr.html` | HR | Reviews: roles to review or post (with "Post internally / externally"), already reviewed. |
| `hr-review.html` | HR | Review: what was asked for, people inside, offer (location required), Approve / Request changes (note required). |
| `hr-send.html` | HR | Post: **Post internally** or **Post externally**; once internal: **Mark filled** or **Post externally**. |
| `hr-dashboard.html` | HR | Workforce: leavers, attrition, open roles, alerts with "Mail {lead}". |
| `employee.html` | Employee | Feed (default), `?view=openings` (filters, detail, match, Ask, Apply), `?view=profile` (opt-in switch, what HMs see, my applications). |
| `messages.html` | everyone | In-app mail: threads, role card attachment, suggested meeting times the other person picks with one click. |
| `ta.html` | public | Careers list (status `Posted` only); `ta.html?id=RS-…` one job posting. Never shows recognition data. |

### Status flow

```
Draft ──Send──▶ With HR ──Approve──▶ Approved ──Post internally──▶ Posted internally ──Mark filled──▶ Filled internally
  ▲               │                       │                               │
  │               │ Request changes       └──Post externally──▶ Posted ◀──┘ Post externally (postType: Both)
  └── Changes requested ◀┘
HM can Recall: With HR → Draft
```

### The three people and how they connect

1. **Internal:** Maya creates a role → Look inside → **Post internally** → Send to HR → Ana approves with an offer →
   **Post internally** → Amara sees it under Openings (tagged "Employees only"), applies → Maya gets an application
   mail with the role card and sees "1 employee has applied" → Ana **Mark filled** → it leaves Openings; Amara's
   application shows "Closed".
2. **External:** same, but **Hire externally** → Ana **Post externally** → on the public careers page; employees see
   it too, tagged "Also public".
3. **Both:** posted internally first; if no one inside fits, Ana **Post externally** (`postType: 'Both'`).
4. **Contact:** from Look inside, Maya clicks **Message** on a candidate → mail with the role card and up to 4
   suggested times → Amara clicks a time → both see "Time agreed".
5. **Opt-out:** if Amara turns off "Open to internal moves", she disappears from Look inside and from the mail
   recipient list and is only counted ("N more would fit but are not open to internal moves").

---

## 3. Design

| File | What it holds |
|---|---|
| `css/style.css` | Base layout and components (original styles). |
| `css/light.css` | Light work area for app pages (`<body class="light">`). |
| `css/theme.css` | **Loaded last on every page.** The current design: tokens, frame, buttons, status tags, labels. Change colours here. |
| `css/front.css` | Front page only (hero, pinned Strike · Shape · Send, moving news, closing call). |
| `js/network-bg.js` | Animated network background (front page and sign-in). Pauses off screen; one still frame for reduced motion. |
| `js/front.js` | Front page motion (headline reveal, scroll effects). |

Design rules: one font (**Geist**; Geist Mono only for the step tag and the front page taglines); warm black frame
`#121110` (header, sidebar), warm off-white work area `#FAFAF7`, white cards, one accent **coral `#FF6B4A`**
(`#C2410C` when used as text, for contrast). No background gradients in the app. Animation only on the front page and
sign-in; work pages stay calm. Everything respects `prefers-reduced-motion`.

---

## 4. File map

```
ui/
  *.html                 one file per screen (section 2)
  css/                   style.css · light.css · theme.css · front.css (section 3)
  js/data.js             SAMPLE market data, demo users, sample roles, news snapshot        -> API
  js/evidence-data.js    SYNTHETIC recognition: 10 people + their messages (section 6)      -> API
  js/workforce-data.js   SYNTHETIC HR dashboard numbers (section 7)                         -> HRIS
  js/feed-data.js        SAMPLE company posts for the employee feed (section 7)            -> CMS / API
  js/store.js            ALL reads and writes + shared rules (candidates, opt-in, mail)     -> the main swap point
  js/session.js          page guard: no user -> signin.html; requireRole() sends others home
  js/usermenu.js         avatar menu, counts, sign out, demo footer
  js/stepper.js          HM / HR step sidebar      js/hmnav.js  HM sidebar     js/hrnav.js  HR sidebar
  js/app.js  front page  js/auth.js  sign-in       js/hm.js     My roles
  js/req.js  HM step 1   js/evidence.js  HM step 2 js/send.js   HM step 3
  js/hr.js   HR home     js/review.js  HR review   js/hrsend.js HR post    js/dashboard.js  HR workforce
  js/employee.js  employee feed / openings / profile    js/messages.js  mail    js/ta.js  careers
```

Script order matters (no modules): `data.js` → `evidence-data.js` → `store.js` → `session.js` → `usermenu.js` →
(sidebar script) → `workforce-data.js` / `feed-data.js` where needed → the page script.

---

## 5. Sample data and app state

### 5.1 Market data (`js/data.js`): replace with the API

| Constant | Kind | Shape | Replace with |
|---|---|---|---|
| `TITLE_TO_ROLE` | Sample | `{title_norm, sector, role_group, n_postings}` (one row: data engineer, 210 postings) | `POST /roles/match` |
| `ROLE_TASKS` | Sample | `{task_id, task_text, score}` | `GET /roles/{id}/tasks` |
| `ROLE_SKILLS` | Sample | `{canonical_skill_id, display_label, kind, n_postings, n_role_postings}` (mirrors `v_role_skill_frequency`) | `POST /requirements/suggest` |
| `GENERIC_SKILLS` | Sample | labels tagged `soft` | `company_standard` section |
| `SKILL_EVIDENCE` | Sample | `{canonical_skill_id, snippet}` (company as `[company]`) | `GET /skills/{id}/why?role=` |
| `USERS` | Sample | `{email, password, name, role: 'HM'\|'HR'\|'EMP', title, home, personId?}` | `GET /personas`, `POST /session`, `GET /users/me` |
| `SAMPLE_ROLES` | Sample | role objects (5.3): RS-1039, RS-1036, RS-1033 (Maya) + RS-1028, RS-1030, RS-1031, RS-1034 (other teams) | `GET /requisitions` |
| `NEWS` | Fixed snapshot | `{tag, title, note, url}` (Nov 2026) | stays (front page only) |

Default Core / Optional (`defaultItems()` in store.js): task Core if `score >= 0.70`; a skill is listed if
`share >= 0.25` and Core if `share >= 0.50` (`share = n_postings / n_role_postings`); generic skills always Optional.
For the demo role this gives **7 core requirements**: `T_S01`, `T_S02`, `T_S03`, `SK_S01` Python, `SK_S02` SQL,
`SK_S09` Data pipelines, `SK_S10` ETL.

### 5.2 Browser storage (`localStorage`): replace with endpoints

| Key | Holds | Replace with |
|---|---|---|
| `rs_user` | signed-in user `{email, name, role, title, home, personId?}` (never the password) | session cookie + `GET /users/me` |
| `rs_roles` | array of role objects (5.3) | `/requisitions` |
| `rs_seeded` | sample role ids already added (demo bookkeeping) | drop |
| `rs_title` | title typed on the front page before sign-in | stays (UI only) |
| `rs_msgs` | mail messages (5.4) | `/messages` (proposed, 6.6) |
| `rs_optin` | `{personId: true\|false}` employee's own choice, applied over `PEOPLE[].optIn` | `PUT /me/opt-in` (proposed) |
| `rs_apps` | applications `[{roleId, personId, on}]` | `/applications` (proposed) |

### 5.3 Role object (one requisition)

```js
{
  id: 'RS-1041', title: 'Data Engineer', owner: 'Maya Chen', dept: 'Data Platform',
  status: 'Draft' | 'With HR' | 'Changes requested' | 'Approved' | 'Posted internally' | 'Posted' | 'Filled internally',
  updated: '4 Dec', sent: '4 Dec', reviewed: '4 Dec', postedOn: '4 Dec',
  reqs: { experience: '3–5 years', education: "Bachelor's or equivalent experience",
          items: [{ id: 'T_S01' | 'SK_S01' | …, kind: 'task'|'tool'|'concept'|'skill'|'soft', label,
                    tag: 'Core'|'Optional', source: 'market'|'manual', score?, n?, N? }] },
  route: 'Internal' | 'External',            // what the HM asked for (Look inside)
  postType: 'Internal' | 'External' | 'Both',// what HR did
  hmNote, hrNote,                            // notes between HM and HR
  offer: { loc, type: 'On-site'|'Hybrid'|'Remote', min, max },
  seen                                       // last status the HM has seen ("New" tag)
}
```

### 5.4 Mail message

```js
{ thread: 's3', from: 'maya@northbeam.io', to: 'amara.okafor@northbeam.io', subject, body,
  when: '5 Dec', at: 1733400000000, read: false,          // read = by the receiver
  roleCard: 'RS-1033' | '',                               // attached role
  slots: ['Mon 8 Dec · 10:00', …], chosen: 'Mon 8 Dec · 10:00' | undefined }
```

---

## 6. Synthetic candidate data: full specification

This is the data behind **Look inside** (HM), the **match** on employee Openings, the **recognition cards** on the
employee feed, and **What hiring managers see** on the employee profile. It lives in `js/evidence-data.js` and is
read only through functions in `js/store.js`. **It is invented** (no real recognition data exists yet: backend
design gap G9). Any replacement, whether a bigger synthetic set or real data, must keep these shapes and rules.

### 6.1 What the set is

- **10 fictional employees** (`p1`–`p10`) at Northbeam Systems, for **one demo role: Data Engineer** (RS-1033 and any
  new "Data Engineer" role). Two of them can sign in: Amara (`p1`, open) and Hannah (`p7`, not open).
- Recognition window: last **12 months** (`EVIDENCE_MONTHS = 12`).
- Requirement ids are the same ids as the market data: tasks `T_S…` (`ROLE_TASKS.task_id`), skills `SK_S…`
  (`ROLE_SKILLS.canonical_skill_id`). **When real data arrives, these become the pipeline's `task_id` /
  `canonical_skill_id`, and the evidence must use the same ids.**
- Built to show every case on screen: 3 named candidates, people who fit only partly, 1 opted-out person who is only
  counted, and **2 core requirements with no evidence on purpose** (`T_S02` data models, `SK_S10` ETL), so the page
  shows gaps ("5 of 7 core requirements recognised inside").

### 6.2 `PEOPLE`: one row per employee

```js
{ id: 'p1', name: 'Amara Okafor', email: 'amara.okafor@northbeam.io', team: 'Data Platform', optIn: true,
  ev: { T_S01: ['Independently', 2], SK_S09: ['Advanced', 2], SK_S01: ['Advanced', 1], SK_S05: ['Intermediate', 1] } }
```

| Field | Type | Meaning | Rules |
|---|---|---|---|
| `id` | string | stable person id | unique; links to `USERS[].personId`, `CAND_MSGS`, `rs_optin`, `rs_apps` |
| `name` | string | full name | shown **only if `optIn` is true** |
| `email` | string | work email | used for mail; never offered as a recipient if not opted in |
| `team` | string | department | shown with the name |
| `optIn` | boolean | "Open to internal moves", the employee's consent | default from data; the employee's switch (`rs_optin`) overrides it |
| `ev` | object | requirement id → `[level, moments]` | only requirements with at least 1 moment are present |
| `ev[id][0]` level | string | highest level the recognition shows | tasks: `'With support'` \| `'Independently'`; skills: `'Basic'` \| `'Intermediate'` \| `'Advanced'` |
| `ev[id][1]` moments | integer ≥ 1 | recognition moments whose **written text** matched this requirement | for opted-in people it **must equal** the number of messages in `CAND_MSGS[id][req]` |

### 6.3 `CAND_MSGS`: the recognition messages behind the moments

`CAND_MSGS[personId][requirementId]` is a list of messages. **Only opted-in people have messages here**; opted-out
people (`p7`) have none, so their words can never be shown.

```js
{ award: 'Gold', value: 'Own it', from: 'Finance Systems', when: 'Oct', congrats: 18, level: 'Independently',
  task: 'move billing data into the warehouse',
  pre: 'When finance needed daily revenue numbers, you ',
  hit: 'built the feed that pulls billing data into the warehouse every night',
  post: '. Month-end close went from four days to one.' }
```

| Field | Type | Meaning | Rules |
|---|---|---|---|
| `award` | `'Gold'`\|`'Silver'`\|`'Bronze'`\|`'Thanks'` | recognition tier | sorts moments (Gold first) |
| `value` | string | company value tagged on the award | e.g. `Own it`, `Better together`, `Customer first` |
| `from` | string | **team** of the sender | the sender's name is never stored or shown |
| `when` | string | month (`'Oct'`) | must fall inside the 12-month window |
| `congrats` | integer | number of congratulations | display only |
| `level` | string | level this message shows | same scale as 6.2; the highest one becomes `ev[id][0]` |
| `task` | string | short plain-English summary of the work | annotation, not shown verbatim |
| `pre`, `hit`, `post` | string | the message split around the matched words | `hit` is the **evidence span** that matched the requirement and is highlighted. `pre` / `post` are optional: if they are omitted the UI shows `…hit…` |

### 6.4 `EXTRA_REC` and constants

| Name | Shape | Used for |
|---|---|---|
| `EXTRA_REC` | `{text, rec, ppl, why}` | work recognised often that the taxonomy has no slot for (e.g. "Incident postmortems") |
| `MIN_CORE_FOR_CANDIDATE` | `3` | candidate rule |
| `EVIDENCE_MONTHS` | `12` | window label |
| `SMALL_GROUP` (evidence.js) | `3` | counts below 3 read "fewer than 3" |

### 6.5 The 10 people and why each exists

Core requirements of a new Data Engineer role (defaults, 5.1): `T_S01`, `T_S02`, `T_S03`, `SK_S01`, `SK_S02`, `SK_S09`, `SK_S10`.

| Id | Name | Team | Open | Core shown | Moments | Shows on screen as | Why it is in the set |
|---|---|---|---|---|---|---|---|
| p1 | Amara Okafor | Data Platform | yes | T_S01, SK_S09, SK_S01 | 5 | **Candidate A** | strong fit; also an employee login |
| p2 | Marcus Owens | Analytics Eng | yes | SK_S02, T_S03, SK_S09 | 4 | **Candidate B** | fit from a neighbouring team |
| p5 | Sofia Ramos | Data Platform | yes | T_S01, SK_S09, SK_S02 | 3 | **Candidate C** | fit at a lower level ("With support") |
| p3 | Lena Weber | Cloud Ops | yes | T_S03, SK_S01 | 2 | totals only | partial fit (2 core) |
| p10 | Diego Morales | Platform | yes | T_S01, SK_S01 | 2 | totals only | partial fit; optional Airflow |
| p4 | Arjun Shah | BI | yes | SK_S02 | 1 | totals only | single skill, Basic |
| p6 | Kenji Tanaka | ML Engineering | yes | SK_S01 | 1 | totals only | strong in non-core Spark |
| p8 | Omar Farouk | Support | yes | T_S03 | 1 | totals only | task only, no skill |
| p9 | Grace Liu | Finance Systems | yes | SK_S02 | 1 | totals only | strong in non-core data quality |
| p7 | Hannah Brooks | Data Platform | **no** | T_S01, SK_S09 | 6 | **counted, never named** | opt-out case; also an employee login |

Check: the "N more would fit" line appears when an opted-in candidate (e.g. Amara) switches opt-in off.

Nobody shows `T_S02` or `SK_S10`: these are the built-in gaps.

### 6.6 Rules the UI applies (keep them, ideally on the server)

1. **Moment:** counts only if the message's **written text** matched the requirement. An award with no text cannot be
   linked to a requirement and is not counted.
2. **Per requirement totals** (`evidenceFor`): number of people with any moment, and the sum of their moments.
   Includes opted-out people (counted, not named). People counts below 3 read **"fewer than 3"**.
3. **Candidate** (`candidatesFor`): `optIn === true` **and** at least **3 core** requirements shown **including at
   least 1 task and at least 1 skill**. Ranked by number of core requirements shown, then by total moments. Labelled
   Candidate A, B, C… in that order (tabs show names).
4. **Hidden fit:** opted-out people who would pass rule 3 are reported as a count only ("N more would fit but are not
   open to internal moves").
5. **What the HM sees for a candidate:** name, team, email, core requirements shown with level and moment count, and
   up to 5 moments (`MAX_MOMENTS`; totals still count all). Each moment shows award, value, the **sender's team only**,
   month, and the message with `hit` highlighted.
6. **Employee match** (`match()` in employee.js): for each live role, how many of its core requirements the signed-in
   employee's `ev` shows ("3 of 7"). "Good match" filter = 3 or more. Only the employee sees their own match.
7. **Employee feed recognition cards:** Gold messages with text, from opted-in people only.
8. **Opt-in is the employee's choice:** switching it off removes them at once from Look inside, candidate lists and
   mail recipients.

### 6.7 Endpoints to replace it (proposed: not yet in `frontend_api_guide.md`)

> **These endpoints are a proposal from the UI side, not an agreed contract.** `frontend_api_guide.md` v1.1.1 has no
> endpoints for opt-in, applications, mail or the employee match, and its recognition / candidate endpoints return
> a different shape. Paths and field names below are suggestions for the backend team to accept, rename or replace.
> Whatever is agreed, only `js/store.js` needs to change; the pages stay the same.

Function → endpoint, in the order to connect them.

| store.js / page function | Proposed endpoint |
|---|---|
| `evidenceFor(reqId)` | `GET /requisitions/{id}/recognition` |
| `candidatesFor(items)` | `GET /requisitions/{id}/candidates` |
| `messagesFor(reqId)` + candidate moments | `GET /requisitions/{id}/candidates/{person_id}/moments` |
| `match(r)` (employee) | `GET /me/matches` or `GET /requisitions/{id}/match` (for the signed-in employee only) |
| `setOptIn` / `loadOptIns` | `GET /me/opt-in`, `PUT /me/opt-in` `{ "open": true }` |
| `addApp` / `hasApplied` / `loadApps` | `POST /requisitions/{id}/applications`, `GET /me/applications`, `GET /requisitions/{id}/applications/count` |
| `loadMsgs` / `send` | `GET /messages`, `POST /messages`, `PATCH /messages/{id}` (read, chosen slot) |

```jsonc
// GET /requisitions/RS-1033/recognition
{ "window_months": 12, "provenance": "sample",
  "requirements": [
    { "requirement_id": "T_S01", "people": 4,    "people_band": null,           "moments": 7 },
    { "requirement_id": "SK_S05", "people": null, "people_band": "fewer_than_3", "moments": 2 },
    { "requirement_id": "T_S02", "people": 0,    "people_band": null,           "moments": 0 } ],
  "extra": [ { "text": "Incident postmortems", "recognitions": 8, "people": 4, "why": "No standard match yet." } ] }

// GET /requisitions/RS-1033/candidates   (opted-in people only; rule 6.6.3 applied on the server)
{ "provenance": "sample", "hidden_fit": 0,   // opted-out people who would pass the rule (count only)
  "candidates": [
    { "label": "Candidate A", "person_id": "p1", "name": "Amara Okafor", "team": "Data Platform",
      "email": "amara.okafor@northbeam.io", "applied": false, "moments_total": 5,
      "core_shown": [ { "requirement_id": "T_S01", "level": "Independently", "moments": 2 },
                      { "requirement_id": "SK_S09", "level": "Advanced", "moments": 2 },
                      { "requirement_id": "SK_S01", "level": "Advanced", "moments": 1 } ] } ] }

// GET /requisitions/RS-1033/candidates/p1/moments?requirement=T_S01&limit=5
[ { "requirement_id": "T_S01", "award": "Gold", "value": "Own it", "from_team": "Finance Systems",
    "month": "2026-10", "congrats": 18, "level": "Independently",
    "pre": "When finance needed daily revenue numbers, you ",
    "hit": "built the feed that pulls billing data into the warehouse every night",
    "post": ". Month-end close went from four days to one." } ]
```

Server-side checks the endpoints should guarantee (the UI does them today, but the browser is not a safe place):
never return a name, email or message of anyone with `open = false`; return `people_band` instead of exact counts below
3; never return the sender's name; return candidates only to the HM who owns the requisition (and HR); return an
employee's match only to that employee.

### 6.8 Making a bigger synthetic set (if needed)

Keep the same shapes. Method used for this set, in three stages: (1) write work **incidents** per person (what they
did, for which team, when); (2) write the recognition **message** a teammate would send, in natural words; (3)
**annotate** separately: which requirement id the text matches, the `hit` span, and the level. Then check:

- every `ev[req][1]` equals the number of messages for that requirement (opted-in people);
- opted-out people have `ev` but **no** messages;
- every id in `ev` exists in the role's requirements;
- at least one core requirement has no evidence (so gaps can be demoed);
- at least 3 people pass the candidate rule, and at least one person is opted out (counted-only case);
- names are fictional and varied; no real colleague, student or company names.

---

## 7. Other synthetic data

| File | What | Shape | Replace with |
|---|---|---|---|
| `js/workforce-data.js` | HR dashboard: 8 departments, headcount, lead, leavers per month `[resigned, laid off]` for 12 months, open roles in other teams, `LONG_OPEN_DAYS = 45` | `DEPARTMENTS[{dept, headcount, lead{name,email,title}, months}]`, `OPEN_ROLES[{title, dept, days}]` | HRIS feed (keep the "Sample data" label until then) |
| `js/feed-data.js` | Employee feed announcements | `FEED_POSTS[{by, role, daysAgo, pinned?, tag, title, text}]` | internal comms / CMS |
| `js/store.js` `SAMPLE_MAIL` | 4 starter mail threads | 5.4 | `GET /messages` |

New openings and recognition in the feed come from live roles and section 6, not from `feed-data.js`.

---

## 8. Connecting the API

All reads and writes go through **`js/store.js`**. Replace function bodies there; keep the names, and the pages keep
working.

| store.js function | Today | With the API |
|---|---|---|
| `loadRoles()` / `getRole(id)` | `rs_roles` | `GET /requisitions`, `GET /requisitions/{id}` |
| `createRole(title, owner)` | new `RS-…` id, Draft | `POST /requisitions` |
| `updateRole(id, changes)` | merge + save | `PUT …/items`, `PATCH …`, `POST …/transitions` (send `row_version`) |
| `matchRole(title)` | `TITLE_TO_ROLE` | `POST /roles/match` |
| `defaultItems()` / `getItems(role)` | `ROLE_TASKS` + `ROLE_SKILLS` | `GET /roles/{id}/tasks` + `POST /requirements/suggest` |
| `evidenceFor` / `candidatesFor` / `messagesFor` | `PEOPLE` + `CAND_MSGS` | section 6.7 |
| `loadOptIns` / `setOptIn` | `rs_optin` | `GET` / `PUT /me/opt-in` |
| `loadApps` / `addApp` / `hasApplied` | `rs_apps` | `/applications` |
| `loadMsgs` / `saveMsgs` / `unreadMail` | `rs_msgs` | `/messages` |
| `hrQueue()` | filter of roles | `GET /requisitions?status=With HR,Approved` |

Things to know:
1. Every store function is **synchronous** today. API calls are `async`, so each page must await its data before
   rendering. Do one page at a time and test after each (section 11).
2. Send every request with `credentials: 'include'` (session cookie).
3. Keep the **"Sample data"** labels while the API returns `provenance: "sample"`.

**Suggested order:** sign-in / personas → My roles → requirements → status moves (send, approve, post, send back,
mark filled) → recognition and candidates (6.7) → employee opt-in, openings, apply → mail → HR dashboard.

---

## 9. Differences from `docs/frontend_api_guide.md` (v1.1.1)

The team agreed to keep this UI design. Each point needs a decision when connecting (change the UI or extend the API):

| Topic | This UI | API guide |
|---|---|---|
| Main use case | internal mobility first, external second | requisition → posting |
| Personas | HM, HR, **Employee** | HM, HR, TA, admin |
| Numbers on screen | posting share bars, counts | no percentages or scores; `reason` sentences |
| Requirement grouping | Tasks / Skills, Core or Optional | Needed for your tasks · Also common · Company standard · Added by you |
| Demo role | Data Engineer (sample) | systems-network-admin, paralegal-legal-assistant, data-scientist |
| Statuses | adds Changes requested, Posted internally | Draft, With HR, Approved, Sent to TA, Posted, Filled internally |
| Posting route | Internal / External / Both | not in the API |
| Contact | HM messages opted-in employees directly; employees apply | intro request; admin simulates consent |
| Opt-in, applications, mail, employee match | in the UI (section 6.7) | not in the API |
| TA | public careers page | TA persona marks Posted |
| Sign-in | email + password (mock) | persona picker + cookie session |
| Experience, education, offer | in the role object | not in the API |

---

## 10. Privacy rules the UI follows

- Only employees who turned on **Open to internal moves** are named, listed, quoted or mailable. Everyone else is
  counted in totals only, and counts below 3 read "fewer than 3".
- A recognition sender is shown only by team, never by name.
- An employee's match is shown only to that employee.
- No posting ID or company name from the source data is shown; evidence snippets use `[company]`.
- The careers page and job postings never show recognition or candidate data.
- Every invented number is labelled "Sample data" on screen. Company and people are fictional and labelled so.
- No secrets in this folder (never put `SUPABASE_DB_URL` or keys here). The mock sign-in is **not** security:
  real checks belong on the server.

---

## 11. Testing

`TEST-CASES.md` lists the use cases (sign-in, internal, external, employee, guards). Latest run (7 Dec 2026, after
the redesign, clean browser): **64 of 64** end-to-end checks across all three personas (internal, external, both,
changes requested, mail with time picking, opt-out, access guards) and **16 of 16** design checks (every page: theme,
font, no sideways scrolling). No page errors.

---

## 12. Future work (agreed, not built)

- HM **Applicants** tab per role.
- Employee "I've told my manager" tick on Apply (the candidate informs their manager; Rolesmith never notifies).
- Softer match wording ("3 of 7 shown in recognition").
- Synthetic market data for more titles (section 5.1 has one role).
- Backend connection and real authentication (sections 6.7 and 8).
- Separation of duties for HR hiring for their own team (a second HR approves).
