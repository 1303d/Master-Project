# Frontend API guide (demo, Friday 2026-12-11)

For: the React frontend. API contract **v1.0.0** (`docs/api/openapi_v1.json`; live docs at `/docs`).
All examples below come from `docs/api/demo_transcript.json`. That file is the demo story run against a fresh sample
seed (`scripts/demo_flow.py`). IDs and times appear there as `<uuid>` and `<time>`. Task wordings appear as
`<task wording>` (they are real in the API, but redacted in git). Lists are cut to 2 items here.

Contents: 1 start and reset · 2 base URL and session · 3 response and error shapes · 4 display rules ·
5 the demo story, step by step · 6 numeric fields · 7 what the API cannot do yet.

---

## 1. Start and reset (Windows)

1. Start everything (build the read DB if missing, migrate, seed, start the API):
   `powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1` (optional `-Port 8001`). Stop: Ctrl+C.
2. Reset the demo data between rehearsals (the API can keep running):
   `powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1`.
   It deletes and re-seeds only the app state (`data\app_state\`). The read-side DB is not touched.
3. If Python is not at `%LOCALAPPDATA%\Programs\Python\Python311\python.exe`, set `TAXONOMY_PYTHON` to its path first.

No step calls a paid service. The API never calls an LLM.

## 2. Base URL and session

- Base URL: `http://localhost:8000`. Interactive docs: `http://localhost:8000/docs`.
- **Recommended:** a Vite proxy. The browser then talks to one origin: no CORS, and the cookie just works.

  ```js
  // vite.config.js
  server: { proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true,
                               rewrite: p => p.replace(/^\/api/, '') } } }
  ```
  Use `127.0.0.1` as the target: Node may resolve `localhost` to IPv6, and the API listens on IPv4.
- Without a proxy, CORS allows `http://localhost:5173` and `http://localhost:3000`. These come from env `CORS_ORIGINS`
  (comma-separated; `run_demo.ps1` sets this default). Send every request with `credentials: 'include'`. Open the
  frontend on `localhost`, not `127.0.0.1`, so the cookie stays same-site.
- **Session flow:**
  1. `GET /personas` (no session needed) → show the persona picker.
  2. `POST /session {"user_id": "u-hm"}` → sets an HttpOnly cookie `session`. JavaScript cannot read it. That is intended.
  3. `GET /users/me` → who is signed in, and their roles.
  4. To switch persona, call `POST /session` again. To sign out, call `DELETE /session`.
  5. Any **401** means "not signed in". Go back to the persona picker. A restart of the API signs everyone out.
- The read-side endpoints (`/roles`, `/roles/{id}/tasks`, `/requirements/suggest`, `/skills`, `/skills/{id}/why`,
  `/roles/match`, `/tasks/match`) need no session.

## 3. Response and error shapes

Success: always `{"taxonomy_version": "v1", "provenance": ..., "data": ...}`.
`provenance` is one of these values:
- `real_pipeline`: from the job-posting data.
- `app_state`: what users made.
- `sample`: fictional demo data.

Errors:

| status | meaning | body |
|---|---|---|
| 401 | not signed in | `{"detail": "not signed in: POST /session with a demo persona"}` |
| 403 | this persona may not do this | `{"detail": "not allowed for this role"}` or a more specific text |
| 404 | unknown, or not visible to this persona | `{"detail": "unknown requisition does-not-exist"}` |
| 409 | conflict: move not allowed, stale `row_version`, wrong status, duplicate | `{"detail": "move 'Sent to TA' -> 'Approved' is not allowed"}` |
| 422 | business validation | `{"detail": "unknown role_id nope"}` |
| 422 | request shape (FastAPI) | `{"detail": [{"type": "string_too_short", "loc": ["body", "title"], "msg": "String should have at least 1 character", "input": "", "ctx": {"min_length": 1}}]}` |
| 503 | app state not set up | `{"detail": "app state not set up: ..."}`: run `run_demo.ps1` |

Rule for the UI: if `detail` is an array, show field errors from `loc` + `msg`. Otherwise show `detail` as one message.
On a 409 about `row_version`, reload the requisition and let the user retry.

**Optimistic locking:** every change to a requisition sends the `row_version` you last read. Each change adds 1.
Keep the `row_version` from the latest response.

## 4. Display rules (must keep)

1. **Section names.** Use these keys and these labels, nothing else:

   | API key | label on screen |
   |---|---|
   | `needed_for_tasks` | Needed for these tasks |
   | `common_for_role` | Common for this role |
   | `company_standard` | Company standard |
   | `added_by_user` | Added by you |
   | `link_scope: "all_roles"` | add the tag "across roles" |
   | task group `common: true` | tag "common" |
   | `borderline: true` | tag "borderline" |
   | the string `"Pending"` | show "Pending" (not measured or not set yet) |
2. **No percentages and no raw scores on screen.** Section 6 lists every numeric field. Counts may appear only inside a
   reason sentence, for example "found in 131 of 181 postings".
3. **Reasons, not numbers.** Item reasons come from the `reason` field (saved items) or from these templates (read side):
   - task group: "found in {n_found} of {n_postings} postings"
   - common skill: "found in {n_found} of {n_postings} postings for this role"
   - needed skill: "seen with {task group name} in {support} postings"
   - per skill on demand: `GET /skills/{id}/why?role={role_id}` gives a ready `summary`
4. **Sample labels stay visible.** Never strip "(sample)" from a name. Show `data.label` ("sample data: fictional
   people and numbers, not measured") on every recognition, candidate and engagement panel. Show a "sample" badge when
   `provenance` is `sample`.
5. **"simulated" stays visible.** The consent screen (admin persona) must say it simulates the employee.
   Responses carry `"simulated": true`.
6. **Names of internal people.** Show `name` only when the API sends it. Otherwise show `candidate_label`
   ("Candidate A"). Never cache a name: after a withdrawal the next response no longer has it.
7. **Status names exactly:** `Draft`, `With HR`, `Approved`, `Sent to TA`, `Posted`, `Filled internally`.

## 5. The demo story, step by step

Personas: `u-hm` Hiring Manager (sample), `u-hr` HR Partner (sample), `u-ta` Talent Acquisition (sample),
`u-admin` Demo Admin (sample). The admin only simulates the employee.

### Step 1: HM picks a persona
- `GET /personas` (no session) →
  ```json
  {"taxonomy_version": "v1", "provenance": "sample", "data": [
    {"user_id": "u-admin", "display_name": "Demo Admin (sample)", "role": "admin"},
    {"user_id": "u-hm", "display_name": "Hiring Manager (sample)", "role": "hiring_manager"}, "..."]}
  ```
- `POST /session` body `{"user_id": "u-hm"}` → `{"...": "...", "data": {"user_id": "u-hm"}}` and the cookie.
- `GET /users/me` → `{"data": {"user_id": "u-hm", "org_id": "org-sample", "display_name": "Hiring Manager (sample)", "roles": ["hiring_manager"]}}`
- Errors: 422 `{"detail": "unknown persona"}`.

### Step 2: role page (task groups and skills in their sections) [HM; no session needed]
- `GET /roles` → roles with `role_id`, `role_group`, `sector`, `n_postings` and seniority cells. Use `role_id` from here.
  It lists all 13 roles. The demo uses three: `systems-network-admin` (the main story), `paralegal-legal-assistant`
  and `data-scientist`. Keep contracts, compliance and security out of demo examples (thin or unstable pages; checklist E18).
- `GET /roles/systems-network-admin/tasks?seniority=all&limit=5` → task groups (O*NET IWAs):
  ```json
  {"provenance": "real_pipeline", "data": {"role_id": "systems-network-admin", "seniority": "all", "common_share": 0.25,
   "groups": [{"iwa_id": "4.A.3.b.1.c", "iwa": "Set up computer systems, networks, or other information systems.",
     "gwa": "Working with Computers",
     "share": 0.7238, "n_found": 131, "n_postings": 181, "common": true, "borderline": false, "level": "role",
     "representative_tasks": [{"wording": "<task wording>", "mentions": 14, "postings": 12}, "..."]}, "..."]}}
  ```
  Show `iwa` as the group name. Show up to 3 `representative_tasks[].wording` under it. Add the "common" tag and a
  reason ("found in 131 of 181 postings"). Do not show `share`.
- The HM ticks task groups. Then `POST /requirements/suggest`
  body `{"role_id": "systems-network-admin", "seniority": "all", "iwa_ids": ["4.A.3.b.1.c", "4.A.4.b.6.d", "4.A.3.b.1.d"]}` →
  ```json
  {"provenance": "real_pipeline", "data": {"role_id": "systems-network-admin", "seniority": "all", "level": "role",
   "needed_for_tasks": [{"skill_id": "SKe037d2f03d", "name": "network design", "topic_membership": "core",
       "iwa_id": "4.A.3.b.1.c", "support": 17, "lift": 4.06, "link_scope": "all_roles"}, "..."],
   "common_for_role": [{"skill_id": "SKefac6f62c3", "name": "collaboration", "share": 0.3094, "n_found": 56,
       "n_postings": 181, "borderline": false}, "..."],
   "company_standard": "Pending", "added_by_user": [],
   "thresholds": {"common_share": 0.25, "min_postings_cell": 30, "link_min_support": 5, "cross_role_min_role_postings": 3}}}
  ```
  Show the four sections in this order, with the labels from section 4. `company_standard` is `"Pending"` in the demo.
- The other two demo roles (transcript steps 2d and 2e), for a second and third role page:
  - `paralegal-legal-assistant` (207 postings), groups "Discuss legal matters with clients, ..." and "Research laws,
    precedents, or other legal data.": needed "trial preparation" (seen in 23 postings, `link_scope: "role"`, no
    "across roles" tag); common "organization" (found in 117 of 207 postings).
  - `data-scientist` (127 postings), groups "Analyze data to improve operations." and "Develop operational or technical
    procedures or standards.": needed "data analysis" (36 postings, "across roles"); common "Python" (105 of 127).
- Errors: 404 `unknown role_id`, 404 `no statistics for seniority '...'`.

### Step 3: create the draft [HM]
- `POST /requisitions` body `{"title": "Senior Systems Administrator", "role_id": "systems-network-admin", "seniority": "all"}` → **201**
  ```json
  {"provenance": "app_state", "data": {"req_id": "<uuid>", "title": "Senior Systems Administrator", "role_id": "systems-network-admin",
   "seniority": "all", "taxonomy_version": "v1", "status": "Draft", "row_version": 1, "owned_by_me": true,
   "provenance": "user", "created_at": "<time>", "updated_at": "<time>", "items": []}}
  ```
- Save the ticked items: `PUT /requisitions/{req_id}/items` with body
  `{"row_version": 1, "items": [{"kind": "task", "ref_id": "4.A.3.b.1.c", "source": "posting_data", "reason": "common task group for the role"}, {"kind": "skill", "ref_id": "SKe037d2f03d", "source": "posting_data", "reason": "linked to: Set up computer systems, networks, or other information systems."}, "..."]}`
  → the requisition with `row_version: 2` and `items[]`. Each item has `kind`, `ref_id`, `name`, `source`, `section`,
  `reason` and `position`. The API sets `section`.
- Rules: `source: "posting_data"` only for items the API suggested (step 2). Anything else uses `"added_by_user"`.
  `"company_standard"` is refused (no list yet). There are at most 50 items per kind, no duplicates, and `reason` has
  at most 300 characters. The PUT replaces the whole list.
- Errors: 403 (not the owner, or not an HM); 409 (not in Draft, or stale `row_version`); 422 for these cases:
  - unknown task or skill;
  - "not in a posting-data section for these tasks; use source added_by_user";
  - duplicate item;
  - too many items;
  - "no company standard list is set for this org (Pending)".

### Step 4: HM edits the items [HM]
- Search: `GET /skills?q=ansible&limit=3` →
  `{"data": [{"skill_id": "SKbef45157a4", "name": "Ansible", "esco_id": "http://data.europa.eu/esco/skill/<uuid>", "topic_id": null, "topic_membership": "noise"}, {"skill_id": "SK5e2a42b0e3", "name": "Ansible Tower", "...": "..."}]}`
- `PUT /requisitions/{req_id}/items` with `row_version: 2` and the new full list. The example drops one skill and adds
  `{"kind": "skill", "ref_id": "SKbef45157a4", "source": "added_by_user", "reason": "team uses it"}`.
  → `row_version: 3`. The new item has `"section": "added_by_user"`.
- Title or seniority: `PATCH /requisitions/{req_id}` `{"row_version": n, "title": "...", "seniority": "..."}`. Seniority
  changes only while the requisition has no items (422 otherwise).

### Step 5: submit; HR sends back with a note or approves [HM, HR]
- All moves: `POST /requisitions/{req_id}/transitions` `{"to": "<status>", "row_version": n, "note": "..."?}` → the
  requisition without items (call `GET /requisitions/{req_id}` for items).

  | from → to | persona | note |
  |---|---|---|
  | Draft → With HR | owner HM | no |
  | With HR → Draft (send back) | HR | **required** |
  | With HR → Approved | HR | no |
  | Approved → Sent to TA | HR | no |
  | Sent to TA → Posted | TA | no |
  | Draft / With HR / Approved → Filled internally | HR | **required** |
- The example order is: HM submits (`row_version 3→4`). HR opens it (`GET /requisitions/{id}`, `owned_by_me: false`).
  HR sends it back with `"note": "Please confirm the network skills."`. HM resubmits. HR approves, then sends it to TA.
- HR's full history: `GET /requisitions/{req_id}/history` →
  `{"data": [{"from": "Draft", "to": "With HR", "at": "<time>", "by": "Hiring Manager (sample)", "note": null}, {"from": "With HR", "to": "Draft", "at": "<time>", "by": "HR Partner (sample)", "note": "Please confirm the network skills."}, "..."]}`
- Errors: 409 `move 'X' -> 'Y' is not allowed`; 403 `move 'X' -> 'Y' is for hr` (wrong persona); 422 `... needs a
  note`; 409 stale `row_version`; 422 `to` is not one of the 6 statuses.
- Items can change only in `Draft`. After a send-back, the HM can edit again.

### Step 6: TA sees the status history [TA]
- TA sees only requisitions in `Sent to TA` or `Posted`. `GET /requisitions` lists them. Others give 404.
- `GET /requisitions/{req_id}/history` →
  `{"provenance": "app_state", "data": [{"from": "Approved", "to": "Sent to TA", "at": "<time>"}]}`.
  TA gets no names and no notes, and only the moves from `Sent to TA` on.
- TA never gets recognition, candidate, intro or engagement data. Those endpoints give **403** to TA.

### Step 7: HM views the internal candidates [HM; HR may also view]
- `GET /recognition/summary?req={req_id}` → per requisition item: `{"kind", "ref_id", "name", "recognitions", "people"}`
  and `data.label` (sample). Show it as sentences ("recognised 9 times across 8 people"), with the sample label.
- `GET /candidates?req={req_id}` →
  ```json
  {"provenance": "sample", "data": {"label": "sample data: fictional people and numbers, not measured",
   "candidates": [{"candidate_label": "Candidate A",
                   "reasons": ["recognised for Advise others on the design or use of technologies., 2 times", "recognised for Set up computer systems, networks, or other information systems., 1 time", "recognised for Resolve computer problems., 1 time"]},
                  {"candidate_label": "Candidate B", "reasons": ["..."]}, "..."]}}
  ```
  There are up to 3 candidates. A label stays fixed per requisition and person. There is no `name` before consent.
  HR sees a `name` only for people who opted in to HR visibility.
- Errors: 403 for TA and admin; 404 if the requisition is not visible.

### Step 8: intro request → simulated employee consent → name shown [HM, admin]
- HM: `POST /intro-requests` `{"req_id": "<uuid>", "candidate_label": "Candidate A"}` → **201**
  `{"data": {"intro_id": "<uuid>", "req_id": "<uuid>", "candidate_label": "Candidate A", "status": "requested", "created_at": "<time>", "expires_at": "<time>"}}`
  (it expires after 7 days).
- Admin (simulates the employee): `GET /intro-requests/pending` →
  `{"data": [{"intro_id": "<uuid>", "person_ref": "P-0029", "req_title": "Senior Systems Administrator", "role_id": "systems-network-admin", "expires_at": "<time>", "simulated": true}]}`
- Admin: `POST /intro-requests/{intro_id}/respond` `{"decision": "consent"}` (or `"decline"`) →
  `{"data": {"intro_id": "<uuid>", "status": "consented", "simulated": true}}`
- HM: `GET /candidates?req=...` → Candidate A now has `"name": "Casey Everly (sample)"`. The others still have no name.
- HM: `GET /intro-requests?req=...` → `[{"candidate_label": "Candidate A", "status": "consented", "name": "Casey Everly (sample)", "...": "..."}]`
- Optional, to show a withdrawal: admin `POST /consent/withdraw`
  `{"person_ref": "P-0029", "scope": "name_visible_to_hm", "req_id": "<uuid>"}`. The name disappears from the next
  response. The HM may then send a new intro request.
- Rules: consent covers **this requisition only**. Only the owning HM sends and sees intro requests (not HR, not TA).
  At most 3 open requests per requisition, and one open request per person. Requests are refused once the requisition
  is `Posted` or `Filled internally`. So do the intro **before** TA marks it Posted.
- Errors: 403 for HR, TA or a non-owner; 409 for these cases:
  - "already open";
  - "already consented";
  - the limit of 3;
  - a final status;
  - a respond on a request that is not `requested`.

  422 for an unknown `candidate_label`: open `/candidates` first. That call assigns the labels.

### Extra: engagement panel (sample) [HM, HR]
- `GET /engagement?req=S-REQ-1` (the seeded Posted requisition, "Systems Administrator (sample)") →
  `{"provenance": "sample", "data": {"label": "...", "metrics": {"posting_views": [{"period": "2026-11-02", "value": 56}, "..."], "applications_started": [...], "applications_submitted": [...]}}}`
- For any other requisition, each metric is `"Pending"`. TA gets 403.

## 6. Numeric fields: what may be shown

**Do not display** (scores, shares, thresholds, internal values):

| endpoint | field |
|---|---|
| `GET /roles/{id}/tasks` | `data.common_share`, `groups[].share` |
| `POST /requirements/suggest` | `common_for_role[].share`, `needed_for_tasks[].lift`, `needed_for_tasks[].support` (only inside a reason sentence), all of `data.thresholds.*` |
| `POST /roles/match` | `data[].score` |
| `POST /tasks/match` | `data[].score`, `data[].nearest_tasks[].similarity` |
| all requisition responses | `row_version` (send it back, never show it), `items[].position` (use it for order only) |

**Counts, only inside a reason sentence** (never as a percentage or a bar):
`n_found`, `n_postings` (roles, task groups, common skills), `representative_tasks[].mentions` / `.postings`,
`GET /skills/{id}/why` `found_in` / `of_postings` (use its `summary` text), `recognition/summary` `recognitions` / `people`.

**Sample metrics:** `GET /engagement` `metrics.*[].value` may be shown as numbers, always with the sample label.

The list was generated from the demo transcript (`scripts/demo_flow.py`, `numeric_fields`), plus the two match
endpoints, which the story does not call.

## 7. What the API cannot do yet (known gaps for the demo)

1. **No ready-made reason text on read-side items.** `/roles/{id}/tasks` and `/requirements/suggest` return counts.
   The frontend builds the reason from the templates in section 4, or calls `/skills/{id}/why` per skill.
2. **Company standard skills** are always `"Pending"`. Items with `source: "company_standard"` are refused (no org list yet).
3. **Employee consent is simulated** by the admin persona. There is no employee-facing endpoint, and no endpoint for an
   employee to opt in to HR visibility: the seed opts in every third person.
4. **No intro request after `Posted`**: the story must do the intro while the requisition is `Sent to TA` or earlier.
5. **TA history is minimal:** only moves from `Sent to TA` on, without names or notes (privacy default; open question Q10).
6. **Not built (can wait):** delete a draft, withdraw an intro request, pay bands, real login, consent audit log, retention.
7. **Sessions do not survive an API restart** unless env `APP_SESSION_SECRET` is set. After a restart, the frontend
   gets 401 and must show the persona picker.
8. Open privacy questions Q1–Q10 (`docs/write_side_plan.md`, section 12) may change rules 4–6 above. The code marks
   each default `TODO(privacy-Qn)`.
