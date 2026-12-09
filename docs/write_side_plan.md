# Write-side plan (draft, 2026-12-05)

Status: **MUST items built 2026-12-05** (`app/write.py`, `app/state.py`, `sql/migrations/0001-0004`,
`scripts/migrate_app.py`, `scripts/seed_sample_app.py`, tests `tests/test_app_state.py`, `tests/test_write_api.py`).
Differences from the plan below, all decided while building:
- `requisition_status_log` has `seq` (1, 2, ... per requisition): 1-second timestamps tied and reordered history.
- New table `candidate_labels` (req_id, label, person_ref): keeps "Candidate X" stable per requisition and person.
- `consent` has `consent_id` + nullable `req_id` (name consent is per requisition, Q3) instead of the (person_ref, scope) key.
- Sample engagement (`0004`, `GET /engagement`) was built for the demo at the user's request (2026-12-05).
- Extra demo endpoints: `GET /personas`, `POST/DELETE /session`, `GET /intro-requests/pending`, `POST /consent/withdraw`.
- Open questions use the most restrictive option, marked `TODO(privacy-Qn)` in the code.

Original plan text follows (plan only, no code at the time). Builds on `docs/backend_serving_design.md` sections 5 (app state), 7 (endpoints) and
8 (privacy). Read side (facts, statistics, `/roles`, `/tasks/match`, `/requirements/suggest`, `/skills`) is **unchanged**.

Tags: **[MUST]** = needed for the Workhuman demo on Friday 2026-12-11. **[LATER]** = can wait.

Contents: 1 principles · 2 storage and migrations · 3 users and sessions · 4 drafts · 5 statuses and transitions ·
6 intro requests and consent · 7 sample recognition data · 8 sample engagement data · 9 privacy rules · 10 tests ·
11 demo scope · 12 open questions.

---

## 1. Principles

- The API is the only writer of app state. Facts and statistics stay read-only.
- App state lives in its own store: schema `app` on Postgres, a separate SQLite file for the demo.
  - Reason: `scripts/build_serving_db.py` rebuilds `serving_v1.sqlite` from scratch. App state in that file would be lost.
- Every requisition pins the `taxonomy_version` at create. Its items keep pointing at that version.
- Every row and response with sample data carries `provenance = 'sample'`. Sample and real data never mix in one table.
- No percentages on screens; reasons and sections only (unchanged decision).
- No LLM call and no paid API call on any write path.

## 2. Storage and migrations [MUST]

### 2.1 Postgres-compatible rules (SQLite for the demo)
- IDs: `text` primary keys (UUID v4 strings, made by the API). No `serial`, no SQLite `rowid` reliance.
- Time: `timestamptz` on Postgres; ISO-8601 UTC text (`2026-12-11T15:00:00Z`) on SQLite. The API writes UTC only.
- Booleans: `boolean` on Postgres; 0/1 on SQLite. Read through the existing `truthy()` / `boolish()` helpers.
- Enumerations: `text` + `check (... in (...))`. No Postgres `enum` types (they are hard to change in a migration).
- Lists: child tables. No arrays, no `jsonb` in v1.
- Foreign keys on (`pragma foreign_keys = on` in SQLite).
- References to read-side IDs (`role_id`, `iwa_id`, `skill_id`) are **not** foreign keys: they live in another store.
  The API validates them against the pinned version (section 4.3).

### 2.2 Versioned migrations
- Folder `sql/migrations/`, files `NNNN_name.sql`, applied in order, never edited after merge.
  - `0001_app_core.sql`: `orgs`, `users`, `user_roles`, `schema_migrations`.
  - `0002_requisitions.sql`: `requisitions`, `requisition_items`, `requisition_status_log`.
  - `0003_people_sample.sql`: `people`, `recognition_events`, `consent`, `intro_requests`, `intro_request_log`.
  - `0004_engagement_sample.sql`: `engagement_metrics` [LATER].
- Table `schema_migrations(version text pk, file_sha256 text not null, applied_at timestamp not null)`.
- Runner `scripts/migrate_app.py` (to write): applies missing files in one transaction each; stops when a recorded
  sha256 differs from the file (an edited migration).
- One SQL dialect: write the subset that runs on both. Where they differ (time type only), the runner swaps one token.
- Postgres only, [LATER]: schema `app`, role `app_writer` (DML on `app` only), RLS with `org_id` policies
  (design doc section 10).

## 3. Users, roles and sessions

| table | key | columns | tag |
|---|---|---|---|
| `orgs` | org_id | name, created_at | MUST |
| `users` | user_id | org_id → orgs, display_name, email (nullable in demo), created_at | MUST |
| `user_roles` | (user_id, role) | role in `hiring_manager`, `hr`, `ta`, `admin` | MUST |

- Demo: one org, four seeded **fictional** users (one per role). Login = pick a persona; the server sets a signed
  session cookie. No passwords. [MUST]
- Real auth (SSO / Supabase Auth): [LATER].
- Endpoint `GET /users/me` → user, org, roles. [MUST]
- Validation: every write reads the user from the session, never from the request body.

## 4. Drafts (requisitions and their items)

### 4.1 Tables [MUST]

`requisitions`

| column | type | rule |
|---|---|---|
| req_id | text pk | UUID, made by the API |
| org_id | text not null → orgs | from the session |
| owner_user_id | text not null → users | the hiring manager who created it |
| title | text not null | 1–200 chars, trimmed |
| role_id | text not null | must exist in the pinned version |
| seniority | text not null | `all` or a seniority cell of that role |
| taxonomy_version | text not null | copied from the active version at create; never changes |
| status | text not null | check in the 6 statuses (section 5) |
| row_version | int not null default 1 | optimistic lock; +1 on every update |
| created_at, updated_at | time not null | |

`requisition_items`

| column | type | rule |
|---|---|---|
| item_id | text pk | |
| req_id | text not null → requisitions on delete cascade | |
| kind | text not null | `task` or `skill` |
| ref_id | text not null | `iwa_id` when kind = task, `skill_id` when kind = skill |
| source | text not null | `posting_data`, `company_standard`, `added_by_user` |
| section | text | for skills: `needed_for_tasks`, `common_for_role`, `company_standard`, `added_by_user` |
| reason | text | the reason shown on screen, copied at save time (max 300 chars) |
| position | int not null | order on screen |
| unique | (req_id, kind, ref_id) | no duplicates |

`requisition_item_links` [LATER]: (item_id, iwa_id): which task groups a skill was suggested for.
Demo: keep it in `reason` text only.

### 4.2 Endpoints

| endpoint | who | does | tag |
|---|---|---|---|
| `POST /requisitions` | HM | create a Draft: `{title, role_id, seniority}` | MUST |
| `GET /requisitions` | HM: own; HR: org; TA: `Sent to TA` and later | list | MUST |
| `GET /requisitions/{id}` | same | requisition + items | MUST |
| `PATCH /requisitions/{id}` | owner, Draft only | `{title?, seniority?, row_version}` | MUST |
| `PUT /requisitions/{id}/items` | owner, Draft only | replace all items: `{items[], row_version}` | MUST |
| `DELETE /requisitions/{id}` | owner, Draft only, never sent | hard delete | LATER |

Saving items as one `PUT` (replace all) keeps the demo simple: no per-item endpoints.

### 4.3 Validation rules
- `role_id`, `iwa_id`, `skill_id`, `seniority` exist in the requisition's pinned `taxonomy_version`. Otherwise 422.
- `role_id` and `seniority` can change only while no items exist, or the client sends the items again in one call.
- Max 50 items per kind. Text fields trimmed; control characters rejected.
- `source` must match how the item came in: the API recomputes the sections for the saved tasks and checks that a
  `posting_data` item is really in a computed section. A user cannot label their own addition as posting data.
- `row_version` must equal the stored value. Otherwise 409 (someone else saved first).
- Items can change only in `Draft`. Otherwise 409.

## 5. Statuses and transitions [MUST]

Statuses: `Draft`, `With HR`, `Approved`, `Sent to TA`, `Posted`, `Filled internally` (design doc section 5).

| from | to | who | note required |
|---|---|---|---|
| Draft | With HR | owner HM | no |
| With HR | Draft | HR | **yes** (why it was sent back) |
| With HR | Approved | HR | no |
| Approved | Sent to TA | HR | no |
| Sent to TA | Posted | TA | no |
| Draft / With HR / Approved | Filled internally | HR | yes |

Any other move → 409. `Posted` and `Filled internally` are final.

`requisition_status_log`

| column | type | rule |
|---|---|---|
| log_id | text pk | |
| req_id | text not null → requisitions | |
| from_status, to_status | text not null | check in the 6 statuses |
| by_user_id | text not null → users | from the session |
| note | text | max 500 chars; see privacy rule P6 |
| at | time not null | |

- Endpoint `POST /requisitions/{id}/transitions` `{to, note?, row_version}` → new status + log row, in one transaction.
- Endpoint `GET /requisitions/{id}/history` → the log (HM own, HR org; TA only from `Sent to TA` on).
- Validation: the matrix above, the role check, `row_version`, and a note where it is required.
- The log is append-only: no update or delete endpoint.

## 6. Intro requests and consent

### 6.1 Tables

`people` [MUST] (sample internal employees; **fictional** in the demo)

| column | type | rule |
|---|---|---|
| person_ref | text pk | opaque ID, e.g. `P-0001`; never a real employee ID |
| org_id | text not null | |
| display_name | text not null | fictional name |
| current_role_id | text | read-side role |
| provenance | text not null | `sample` (check: only `sample` until a real source is approved) |

`consent` [MUST]

| column | type | rule |
|---|---|---|
| (person_ref, scope) | pk | scope in `recognition_visible_to_hr`, `name_visible_to_hm` |
| given_at | time not null | |
| withdrawn_at | time | null = active |
| source | text not null | `sample_seed` or `person` (the person acted) |

`intro_requests` [MUST]

| column | type | rule |
|---|---|---|
| intro_id | text pk | |
| req_id | text not null → requisitions | |
| person_ref | text not null → people | |
| requested_by | text not null → users | an HM (owner) |
| status | text not null | `requested`, `consented`, `declined`, `withdrawn`, `expired` |
| created_at, decided_at, expires_at | time | `expires_at` = created + N days (open question Q6) |
| unique | (req_id, person_ref) while status = `requested` | one open request per person per req |

`intro_request_log` [LATER]: same pattern as `requisition_status_log`. Demo: status + timestamps are enough.

### 6.2 Flow
`requested → consented | declined | expired`; `requested → withdrawn` (by the HM).
- On `consented`, the API writes `consent(name_visible_to_hm)` for that person, **scoped to this req only** (open question Q3).
- Before consent the HM sees "Candidate A/B/C"; after consent the name.

### 6.3 Endpoints

| endpoint | who | tag |
|---|---|---|
| `POST /intro-requests` `{req_id, candidate_label}` | owner HM; req not final | MUST |
| `GET /intro-requests?req=` | owner HM, HR | MUST |
| `POST /intro-requests/{id}/respond` `{decision: consent\|decline}` | the person (demo: the `admin` persona acting as the person, clearly labelled) | MUST |
| `POST /intro-requests/{id}/withdraw` | owner HM | LATER |
| expiry job | system | LATER (demo: compute "expired" on read) |

### 6.4 Validation rules
- The HM sends `candidate_label` ("Candidate B"), not `person_ref`. The server maps labels to people per req and per
  session. The client never sees `person_ref` before consent.
- No intro request for TA, ever. No intro request on a final requisition.
- Rate limit: max 10 open requests per req (abuse guard; value open, Q7).

## 7. Sample recognition data [MUST]

Purpose: show what `/recognition/summary` and `/candidates` would look like. **All rows are fictional and labelled sample.**

`recognition_events`

| column | type | rule |
|---|---|---|
| event_id | text pk | |
| person_ref | text not null → people | |
| skill_id | text | read-side skill (nullable) |
| iwa_id | text | read-side task group (nullable); at least one of skill_id / iwa_id |
| awarded_at | date not null | |
| provenance | text not null | check = `sample` |

- No free-text message column: real recognition messages are personal data (open question Q1).
- Seeder `scripts/seed_sample_app.py` (to write): fixed seed, ~30 fictional people, ~300 events, drawn from the demo
  roles' real skills and IWA groups. Re-running gives the same rows.
- Endpoints (read, but over app-state tables):
  - `GET /recognition/summary?req=`: counts per skill / task group of the req, no names. HM, HR. [MUST]
  - `GET /candidates?req=`: up to 3 people, ranked by overlap with the req's items; labels A–C; reasons
    ("recognised for SQL, 4 times"), no scores on screen. HM (labels), HR (names only with `recognition_visible_to_hr`). [MUST]
- Validation: `req` must be visible to the caller; TA → 403 (not an empty list, so a UI bug is visible in tests).

## 8. Sample engagement data [LATER, unless Q2 says the demo shows it]

`engagement_metrics`: (req_id, metric, period) pk; metric in an approved list (Q2); value numeric; provenance = `sample`.
- Endpoint `GET /engagement?req=` → sample values, or `Pending` for every metric not seeded.
- Demo default: the panel shows **`Pending`** with the label "sample / not measured". No numbers are invented.

## 9. Privacy rules (enforced in the API, tested)

| # | rule | tag |
|---|---|---|
| P1 | TA never receives recognition, candidate, consent or intro data. The API strips these fields; the endpoints return 403 to TA. | MUST |
| P2 | HM sees "Candidate A/B/C" until `name_visible_to_hm` consent exists for that person (and req, Q3). | MUST |
| P3 | HR sees names only of people with active `recognition_visible_to_hr` consent; others as labels. | MUST |
| P4 | Withdrawn consent applies at once: the next response hides the name again. | MUST |
| P5 | Demo people and recognition rows are fictional and `provenance = 'sample'`; no real employee data is loaded before Q1 is answered. | MUST |
| P6 | Free-text fields (`note`, `reason`, `title`) are not logged in request logs. Screens tell users not to write personal data there. | MUST |
| P7 | No posting ID, company, raw posting text or Lightcast name in any response (read-side rule, unchanged). | MUST |
| P8 | `/tasks/match` input text is not stored (unchanged). | MUST |
| P9 | Org isolation: every app-state query filters on the session's `org_id`; Postgres RLS later. | MUST (API filter) / LATER (RLS) |
| P10 | Retention and deletion of requisitions, consent and intro data. | LATER, open (Q4) |
| P11 | Audit: every consent change and status move is in an append-only log with user and time. | MUST (status) / LATER (consent log) |

## 10. Tests to write with the code
1. Transition matrix: every allowed move passes; every other move and every wrong role gets 409/403.
2. Items locked outside `Draft`; `row_version` conflict gives 409.
3. Pinned version: items validate against the req's version, not the active one.
4. Privacy: TA gets 403 on recognition/candidates/intro endpoints and no such fields anywhere (P1); HM names hidden
   before consent and shown after (P2); withdrawn consent hides again (P4); HR without consent sees labels (P3).
5. Sample data: every recognition and people row has `provenance = 'sample'`; the seeder is deterministic.
6. Migrations: a fresh SQLite applies 0001–0003; an edited migration file stops the runner.
7. Read side unchanged: the existing 340 tests and `scripts/serving_checks.py` still pass.

## 11. Demo scope (Friday 2026-12-11)

MUST: migrations 0001–0003 + runner; persona login; drafts with items; the status flow with log; sample people and
recognition with the seeder; candidates A–C; intro request with simulated consent; privacy rules P1–P9 with tests.

LATER: real auth/SSO; Supabase load and RLS policies; `requisition_item_links`; delete; intro withdraw and expiry job;
consent audit log; engagement data; pay bands; retention.

## 12. Open questions (not guessed; need an answer from the team, Workhuman or the professor)

- **Q1 Real recognition data.** Will Workhuman share any real recognition data, even anonymised? If yes: what fields,
  what legal basis, what retention, and may it leave their systems? Until answered: sample only (P5).
- **Q2 "Engagement" meaning.** Engagement of employees (survey-style) or of the job posting (views, applies)? Which
  metrics, and should the demo show them at all?
- **Q3 Consent scope.** Does "name visible to HM" consent cover one requisition, one HM, or the whole org? Plan
  assumes one req until told otherwise.
- **Q4 Retention.** How long are requisitions, status logs, intro requests and consent records kept? Who can delete?
- **Q5 Who gives consent.** In a real system the employee consents in their own app. Is a simulated "acting as the
  employee" button acceptable in the demo if it is labelled?
- **Q6 Intro expiry.** How many days before an open intro request expires?
- **Q7 Limits.** Max open intro requests per req, and should HR see intro requests the HM made?
- **Q8 HR visibility of recognition.** Is `recognition_visible_to_hr` opt-in (plan) or opt-out? Is it per person or
  per org policy?
- **Q9 Notes.** May the "sent back" note mention people? If not, should the API reject names (hard to detect) or
  just warn?
- **Q10 TA view.** Does TA see who approved the requisition (HR names), or only the status?
