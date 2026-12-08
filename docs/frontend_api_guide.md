# Frontend API guide (demo, Friday 2026-12-11)

For: the React frontend. API contract **v1.4.0** (`docs/api/openapi_v1.json`; live docs at `/docs`).

> **Changed in 1.4.0** (branch `auth-approval`; additive; nothing changes in the default `AUTH_MODE=personas`):
> - `GET /health` (liveness), `GET /auth/config` (sign-in settings for the browser), `GET /auth/me` (who am I).
> - `AUTH_MODE=supabase`: send `Authorization: Bearer <Supabase access token>` on every call. Without an approved
>   account every endpoint except those three answers `401` `{"detail": {"code": "not_signed_in" | "bad_token"}}` or
>   `403` `{"detail": {"code": "access_pending" | "access_revoked"}}` (market endpoints included). `/session` and
>   `/personas` answer 403. Role rules are unchanged.
> - Admin only: `GET /admin/users`, `POST /admin/users/{id}/approve` and `/role` (`{role: hiring_manager | hr |
>   employee, person_id}`; employees need `person_id`), `POST /admin/users/{id}/revoke`, `DELETE /admin/users/{id}`.

> **Changed in 1.3.0** (for Priyanka's UI v2, `docs/ui_v2_plan.md` part B; additive, 1.2.x requests still work):
> - **Statuses:** two new ones, `Changes requested` and `Posted internally`. New moves (`POST …/transitions`):
>   HR `With HR → Changes requested` (note required); HM `Changes requested → With HR`; HM **Recall**
>   `With HR → Draft` (no note; HR's old send-back to Draft with a note still works); HR `Approved → Posted internally`,
>   `Approved → Posted` (post externally), `Posted internally → Posted` (both), `Posted internally → Filled internally`
>   (no note). The old TA path (`Approved → Sent to TA → Posted`) still works. Items and HM details change in `Draft`
>   or `Changes requested`.
> - **Details:** every requisition has `details` (`{}` when empty): `experience` (≤ 100 chars), `education`
>   (≤ 200), `route` (`Internal` | `External` | `Both`), `offer` (`{loc, type: On-site|Hybrid|Remote, min, max}`,
>   min and max are optional whole numbers: both or neither, `max ≥ min`). Set them with `PATCH /requisitions/{id}/details` `{row_version, …}`: the owning HM
>   sets experience, education and route (Draft or Changes requested); HR sets the offer (With HR, Approved or
>   Posted internally). A field left out stays; `null` clears it. Unknown fields → 422.
> - **Core / Optional:** each item has `tag` (`Core` | `Optional`). Send it in `PUT …/items`; left out, the API uses the
>   section's default: task groups, "Needed for your tasks" and "Added by you" → Core; "Also common" and company
>   standard → Optional. The `reason` sentence stays on every item, whatever the tag.
>
> **Changed in 1.2.0** (for Priyanka; additive, 1.1.x requests still work):
> - `POST /roles/match` has two new top-level fields: **`covered`** (true/false) and **`reason`** (null when covered).
>   `covered` is false when the title is far from every known job title (a fixed cut-off, chosen on existing data).
>   Then `reason` is a fixed sentence with no numbers: "This title isn't covered yet. Choose the closest role from the
>   full list." The candidates in `data` (up to 3) are still returned.
> - Show the candidates for the HM to pick from; never pick the first one silently. When `covered` is false, show
>   `reason` and the full role list (`GET /roles`). Always offer "None of these, choose from all roles" (section 4,
>   rule 11).
> - The demo story has two new steps: `2a-match` and `2a-not-covered` (section 5).
>
> **Changed in 1.1.2** (for Priyanka; additive, 1.1.1 requests still work):
> - `POST /requirements/suggest` has a new list **`needed_for_tasks_empty`**: one entry per chosen task group with no
>   skill in "Needed for your tasks" (`iwa_id`, `iwa`, `reason`). Show its `reason` in place of the skill list, with
>   no "0 skills" count (section 4, rule 9).
> - The role page shows **all** displayed task groups in the API's order. Do not re-sort them or cut them to a top N
>   (section 4, rule 10).
> - The demo story ticks only task groups with linked skills; one empty group is previewed once (section 5).
>
> **Changed in 1.1.1:** draft item input takes **`user_note`**; `reason` on input is a deprecated alias of it (marked
> `deprecated` in the spec). Reason sentences have no section-name prefix (the screen shows the heading) and put task
> group names in typographic quotes (“ ”).
>
> **Changed in 1.1.0** (additive; 1.0.0 requests still work):
> - Breaking for draft items: reason is now the API's sentence; your text is in user_note.
> - Every role-page task group, every suggested skill and every draft item has a **`reason`** sentence, built by the
>   API from fixed templates (no numbers). Show it as is (section 4, rule 3).
> - Draft items: `reason` is now the API's sentence. Send your own text as **`user_note`** (1.1.1; the old input
>   field `reason` still works as a deprecated alias), and it comes back as `user_note`.
> - **Company standard** works: a per-org list (`GET /org/standards`, admin-only `PUT`). Every new draft gets these
>   items; the HM cannot remove them. `company_standard` is a list, never `"Pending"`. Precedence: section 4, rule 8.
> - Sessions survive an API restart when started with `scripts/run_demo.ps1` (section 2).
> - Section labels now match the reason sentences ("Needed for your tasks", "Also common for this role").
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
  5. Any **401** means "not signed in". Go back to the persona picker.
  6. An API restart keeps sessions (1.1.0) when it is started with `scripts/run_demo.ps1`: the script creates a secret
     once in the untracked file `data/app_state/session_secret.txt` and reuses it (env `APP_SESSION_SECRET`). Started
     any other way without that env, a restart signs everyone out (401).
  - `GET /org/standards` needs a session; `PUT /org/standards` needs the admin persona.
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
   | `needed_for_tasks` | Needed for your tasks |
   | `common_for_role` | Also common for this role |
   | `company_standard` | Company standard |
   | `added_by_user` | Added by you |
   | `link_scope: "all_roles"` | add the tag "across roles" |
   | task group `common: true` | tag "common" |
   | `borderline: true` | tag "borderline" |
   | the string `"Pending"` | show "Pending" (not measured or not set yet) |
2. **No percentages and no raw scores on screen.** Section 6 lists every numeric field. Counts may appear only in the
   ready `summary` sentence of `GET /skills/{id}/why` (for example "found in 56 of 181 postings"), on demand.
3. **Reasons, not numbers.** Show the `reason` field as is, under the item. The API builds it from fixed templates
   (`app/reasons.py`): same input, same sentence; no numbers or percentages (a task group or skill name may contain
   digits). One real example per section (from the demo transcript):

   | where | example `reason` |
   |---|---|
   | task group (role page, task items) | "A common task group in systems / network admin job postings." (not common: "A task group seen in ... job postings.") |
   | `needed_for_tasks` | "Linked to your task group “Set up computer systems, networks, or other information systems”." (names every chosen task group the skill is linked to; with two or more: "Linked to your task groups “A” and “B”.") |
   | `common_for_role` | "Often asked for in systems / network admin job postings." |
   | `company_standard` | "Your company asks for this skill in every requisition." |
   | `added_by_user` | "Added by you." |

   Per skill on demand: `GET /skills/{id}/why?role={role_id}` (unchanged) gives a `summary` and a quote. On a saved
   item, `user_note` is the client's own text (may be null); show it apart from `reason`, labelled as the user's note.
   The sentences have no section-name prefix: show them under the section heading.
4. **Sample labels stay visible.** Never strip "(sample)" from a name. Show `data.label` ("sample data: fictional
   people and numbers, not measured") on every recognition, candidate and engagement panel. Show a "sample" badge when
   `provenance` is `sample`.
5. **"simulated" stays visible.** The consent screen (admin persona) must say it simulates the employee.
   Responses carry `"simulated": true`.
6. **Names of internal people.** Show `name` only when the API sends it. Otherwise show `candidate_label`
   ("Candidate A"). Never cache a name: after a withdrawal the next response no longer has it.
7. **Status names exactly:** `Draft`, `With HR`, `Approved`, `Sent to TA`, `Posted`, `Filled internally`.
8. **Company standard and precedence (1.1.0).** The org has one standard list (`GET /org/standards`; the seed has 5
   communication skills from `config/company_standards.yaml`, each mapped to ESCO). Rules:
   - **Company standard wins.** A skill on the list is shown only under "Company standard". It is left out of
     "Needed for your tasks", "Also common for this role" and "Added by you", so it never appears twice.
     Example: "communication" is common for systems / network admin, so it shows only as a company standard.
   - A new draft gets the list as items (`source` and `section` `company_standard`) when it is created.
   - The HM cannot remove them: a `PUT .../items` that leaves them out keeps them (at the end of the list). Show
     them without a remove button. If the HM sends such a skill with another source, it is stored once, as a
     company standard.
   - Only the admin changes the list (`PUT /org/standards`). Changes apply to **new drafts only**; a draft keeps the
     list it got when it was created (also when it is saved again).
9. **Empty "Needed for your tasks" (1.1.2).** Some task groups have no skill that stands out for them. For each
   chosen group without one, `needed_for_tasks_empty` has an entry with a fixed `reason` (no numbers):
   "No skill stands out for this task group specifically. The skills under “Also common for this role” cover it."
   - Show that sentence in the "Needed for your tasks" section, under the group name (`iwa`), in place of the skill
     list. Do not show a "0 skills" count or an empty list.
   - When some chosen groups have skills and some do not, show the skills, then one sentence per empty group.
   - The list is `[]` when every chosen group has skills (or no group is chosen).
10. **All displayed task groups, in the API's order (1.1.2).** The role page shows every displayed group: each group
    with `common: true`. If `common` is `"Pending"` (a role with too few postings; only contracts), display the groups
    whose `share` is at least `data.common_share`, tagged "Pending" (do not show the number). Keep the API's order. Do
    not re-sort and do not cut to a top N. Call `GET /roles/{id}/tasks` without `limit` (default 25; no role has more
    than 10 displayed groups). Groups with `common: false` may follow, after the displayed ones.

11. **Title search (1.2.0).** `POST /roles/match` returns up to 3 candidate role families. Show them all for the HM to pick
    from, with no score (scores are shares, not confidence). Never create a draft from the first one silently.
    - `covered: false`: show `reason` as is, then the full list from `GET /roles` (13 role families).
    - Both screens offer "None of these, choose from all roles".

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
- Title search (1.2.0): `POST /roles/match` body `{"title": "Senior Systems Administrator"}` →
  ```json
  {"provenance": "real_pipeline", "data": [
    {"role_id": "systems-network-admin", "role_group": "systems / network admin", "score": 0.9235, "n_postings": 181},
    {"role_id": "it-management-dba", "role_group": "IT management / DBA", "score": 0.0765, "n_postings": 50}],
   "covered": true, "reason": null}
  ```
  The HM picks one (rule 11). A title far from every known one (`{"title": "Pastry Chef"}`) →
  `"covered": false, "reason": "This title isn't covered yet. Choose the closest role from the full list."`, with 3
  candidates in `data`. Show the sentence and the full role list.
- `GET /roles/systems-network-admin/tasks?seniority=all` → task groups (O*NET IWAs), 9 displayed:
  ```json
  {"provenance": "real_pipeline", "data": {"role_id": "systems-network-admin", "seniority": "all", "common_share": 0.25,
   "groups": [{"iwa_id": "4.A.3.b.1.c", "iwa": "Set up computer systems, networks, or other information systems.",
     "gwa": "Working with Computers",
     "share": 0.7238, "n_found": 131, "n_postings": 181, "common": true, "borderline": false, "level": "role",
     "reason": "A common task group in systems / network admin job postings.",
     "representative_tasks": [{"wording": "<task wording>", "mentions": 14, "postings": 12}, "..."]}, "..."]}}
  ```
  Show `iwa` as the group name. Show up to 3 `representative_tasks[].wording` under it. Add the "common" tag and the
  `reason`. Do not show `share` or the counts.
- The HM ticks task groups 1, 3 and 4 of the page (all have linked skills). Then `POST /requirements/suggest`
  body `{"role_id": "systems-network-admin", "seniority": "all", "iwa_ids": ["4.A.3.b.1.c", "4.A.3.b.1.d", "4.A.3.b.5.c"]}` →
  ```json
  {"provenance": "real_pipeline", "data": {"role_id": "systems-network-admin", "seniority": "all", "level": "role",
   "needed_for_tasks": [{"skill_id": "SKe037d2f03d", "name": "network design", "topic_membership": "core",
       "iwa_id": "4.A.3.b.1.c", "support": 17, "lift": 4.06, "link_scope": "all_roles",
       "reason": "Linked to your task group “Set up computer systems, networks, or other information systems”."}, "..."],
   "common_for_role": [{"skill_id": "SKefac6f62c3", "name": "collaboration", "share": 0.3094, "n_found": 56,
       "n_postings": 181, "borderline": false,
       "reason": "Often asked for in systems / network admin job postings."}, "..."],
   "company_standard": [{"skill_id": "SK60c58ad2ef", "name": "communication", "topic_membership": "edge",
       "reason": "Your company asks for this skill in every requisition."}, "..."],
   "added_by_user": [],
   "needed_for_tasks_empty": [],
   "thresholds": {"common_share": 0.25, "min_postings_cell": 30, "link_min_support": 5, "cross_role_min_role_postings": 3}}}
  ```
  Show the four sections in this order, with the labels from section 4, and each item's `reason`.
  `company_standard` is the org's list (section 4, rule 8). Without a session the API uses the sample org's list.
  `added_by_user` in the body (skill IDs) previews them with the reason "Added by you.".
- Empty-state preview (transcript step "2c-empty"): group 2, "Advise others on the design or use of technologies."
  (`4.A.4.b.6.d`), has no linked skill. It stays unticked; the demo opens it once alone to show the sentence:
  ```json
  {"data": {"needed_for_tasks": [], "common_for_role": ["... troubleshooting, collaboration, firewalls ..."],
   "needed_for_tasks_empty": [{"iwa_id": "4.A.4.b.6.d", "iwa": "Advise others on the design or use of technologies.",
     "reason": "No skill stands out for this task group specifically. The skills under “Also common for this role” cover it."}]}}
  ```
- The other two demo roles (transcript steps 2d and 2e), for a second and third role page:
  - `paralegal-legal-assistant` (207 postings), its top 2 groups "Prepare legal or regulatory documents." and "Discuss
    legal matters with clients, disputants, or legal professionals or staff.": needed "legal research", "legal document
    drafting", "contract drafting" (a normal paralegal skill; the demo avoids the contracts *role*, not the skill),
    all "across roles"; common "organization", "Microsoft Office".
  - `data-scientist` (127 postings), groups 1 and 3, "Analyze data to improve operations." and "Analyze scientific or
    applied data using mathematical principles.": needed "model evaluation", "machine learning", "data analysis";
    common "Python", "SQL".
- Errors: 404 `unknown role_id`, 404 `no statistics for seniority '...'`.

### Step 3: create the draft [HM]
- `POST /requisitions` body `{"title": "Senior Systems Administrator", "role_id": "systems-network-admin", "seniority": "all"}` → **201**
  ```json
  {"provenance": "app_state", "data": {"req_id": "<uuid>", "title": "Senior Systems Administrator", "role_id": "systems-network-admin",
   "seniority": "all", "taxonomy_version": "v1", "status": "Draft", "row_version": 1, "owned_by_me": true,
   "provenance": "user", "created_at": "<time>", "updated_at": "<time>",
   "items": [{"kind": "skill", "ref_id": "SK60c58ad2ef", "name": "communication", "source": "company_standard",
     "section": "company_standard", "reason": "Your company asks for this skill in every requisition.",
     "user_note": null, "position": 0}, "... (5 company standard items)"]}}
  ```
  The new draft already has the company standard items (section 4, rule 8).
- Save the ticked items: `PUT /requisitions/{req_id}/items` with body
  `{"row_version": 1, "items": [{"kind": "task", "ref_id": "4.A.3.b.1.c", "source": "posting_data", "user_note": "common task group for the role"}, {"kind": "skill", "ref_id": "SKe037d2f03d", "source": "posting_data", "user_note": "linked to: Set up computer systems, networks, or other information systems."}, "..."]}`
  → the requisition with `row_version: 2` and `items[]`. Each item has `kind`, `ref_id`, `name`, `source`, `section`,
  `reason`, `user_note` and `position`. The API sets `section` and `reason`; the client's `user_note` comes back
  unchanged. Example item:
  `{"kind": "skill", "ref_id": "SKe037d2f03d", "name": "network design", "source": "posting_data", "section": "needed_for_tasks", "reason": "Linked to your task group “Set up computer systems, networks, or other information systems”.", "user_note": "linked to: Set up computer systems, networks, or other information systems.", "position": 3}`
  The company standard items stay, after the client's items, even when the PUT leaves them out.
- Rules: `source: "posting_data"` only for items the API suggested (step 2). Anything else uses `"added_by_user"`.
  `"company_standard"` is accepted only for skills on this draft's company standard list. There are at most 50 items per
  kind, no duplicates, and `user_note` has at most 300 characters. The deprecated input `reason` is stored as
  `user_note`; sending both with different texts gives 422. The PUT replaces
  the whole list, except the company standard items, which always stay.
- Errors: 403 (not the owner, or not an HM); 409 (not in Draft, or stale `row_version`); 422 for these cases:
  - unknown task or skill;
  - "not in a posting-data section for these tasks; use source added_by_user";
  - duplicate item;
  - too many items;
  - "not on this draft's company standard list" (`source: "company_standard"` for another skill).

### Step 4: HM edits the items [HM]
- Search: `GET /skills?q=ansible&limit=3` →
  `{"data": [{"skill_id": "SKbef45157a4", "name": "Ansible", "esco_id": "http://data.europa.eu/esco/skill/<uuid>", "topic_id": null, "topic_membership": "noise"}, {"skill_id": "SK5e2a42b0e3", "name": "Ansible Tower", "...": "..."}]}`
- `PUT /requisitions/{req_id}/items` with `row_version: 2` and the new full list. The example drops one skill and adds
  `{"kind": "skill", "ref_id": "SKbef45157a4", "source": "added_by_user", "user_note": "team uses it"}`.
  → `row_version: 3`. The new item has `"section": "added_by_user"`, `"reason": "Added by you."` and
  `"user_note": "team uses it"`.
- Title or seniority: `PATCH /requisitions/{req_id}` `{"row_version": n, "title": "...", "seniority": "..."}`. Seniority
  changes only while the requisition has no items other than the company standard ones (422 otherwise).

### Company standard list [any persona reads; admin changes]
- `GET /org/standards` →
  `{"provenance": "app_state", "data": {"org_id": "org-sample", "skills": [{"skill_id": "SK60c58ad2ef", "name": "communication", "esco_id": "http://data.europa.eu/esco/skill/<uuid>", "position": 0}, "..."], "updated_at": "<time>", "applies_to": "new drafts only; existing drafts keep the list they got when created"}}`
- Admin: `PUT /org/standards` `{"skill_ids": ["SK60c58ad2ef", "..."]}` → the new list (same shape). The order is the
  `position`. At most 50, no duplicates, known skills only (422 otherwise). Other personas get 403.
- The seeded list comes from `config/company_standards.yaml` (edit it, then reset the demo).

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
| `POST /requirements/suggest` | `common_for_role[].share`, `needed_for_tasks[].lift`, `needed_for_tasks[].support`, all of `data.thresholds.*` |
| `POST /roles/match` | `data[].score` |
| `POST /tasks/match` | `data[].score`, `data[].nearest_tasks[].similarity` |
| all requisition responses | `row_version` (send it back, never show it), `items[].position` (use it for order only) |
| `GET` / `PUT /org/standards` | `skills[].position` (order only) |

**Counts: not needed on screen** (the `reason` sentences carry no numbers). If one is shown, only inside a sentence, never as
a percentage or a bar:
`n_found`, `n_postings` (roles, task groups, common skills), `representative_tasks[].mentions` / `.postings`,
`GET /skills/{id}/why` `found_in` / `of_postings` (use its `summary` text), `recognition/summary` `recognitions` / `people`.

**Sample metrics:** `GET /engagement` `metrics.*[].value` may be shown as numbers, always with the sample label.

The list was generated from the demo transcript (`scripts/demo_flow.py`, `numeric_fields`), plus the two match
endpoints, which the story does not call.

## 7. What the API cannot do yet (known gaps for the demo)

1. **Employee consent is simulated** by the admin persona. There is no employee-facing endpoint, and no endpoint for an
   employee to opt in to HR visibility: the seed opts in every third person.
2. **No intro request after `Posted`**: the story must do the intro while the requisition is `Sent to TA` or earlier.
3. **TA history is minimal:** only moves from `Sent to TA` on, without names or notes (privacy default; open question Q10).
4. **Sessions survive a restart only with a fixed secret** (`run_demo.ps1` sets it; section 2). Without it, the frontend
   gets 401 after a restart and must show the persona picker.
5. Open privacy questions Q1–Q10 (`docs/write_side_plan.md`, section 12) may change rules 4–6 above. The code marks
   each default `TODO(privacy-Qn)`.
