# Demo runbook (Friday 2026-12-11)

**Demo with the UI: check out the branch `ui-integration`** (step 0.1). The tag `demo-2026-12-11` holds the tested
API without the UI; use it only for the API-only fallback (section 3), on SQLite only (section 2c).

**`ui-integration` (today's demo): use one browser on one laptop.** Hiring route, offer, experience and education are
stored in the browser only there. **`ui-integration-v2`:** they are in the API (1.3.0); only applications, mail and
the employee's opt-in switch stay in the browser (section 2).

**`auth-approval` (API 1.4.0):** real accounts with admin approval, `AUTH_MODE=supabase` (section 2b). Personas stay
the default; use it in the demo only if all checks are green by Dec 10, 12:00.

**Backend: the demo runs on Supabase** (`DB_BACKEND=supabase`, the default): the shared team data, so it needs
internet. **If the internet is down, switch to SQLite** (section 1b): the same demo, local data, no network.
Only the demo runner resets the shared Supabase data, with `--confirm-shared`. Teammates test on SQLite (README).

**Build the Docker image on the demo laptop before Dec 11.** The first build takes about 15 minutes and needs
internet.

For: teammates who run the demo without Dhanush. Windows, PowerShell, from the repo folder. Free: no paid calls (the
API never calls an LLM, and no LLM key reaches Docker). API details: `docs/frontend_api_guide.md`. Each step below
matches a step of `docs/api/demo_transcript.json` (step IDs in brackets).

## 0. One-time setup on a new machine

1. Get the code: `git clone https://github.com/1303d/Master-Project.git taxonomy-demo`, then `cd taxonomy-demo`,
   then `git checkout ui-integration` (API-only fallback: `git checkout demo-2026-12-11`).
2. Get the data file. It is **not in git**, because it holds masked quotes from job postings.
   - File: `serving_v1.sqlite` (80 MB), in the team's private Google Drive folder `taxonomy-share/demo-2026-12-11/`.
   - Put it here: `data\serving\serving_v1.sqlite` in the repo folder. Create the `data\serving` folder first:
     `mkdir data\serving`.
   - Check it: `(Get-FileHash data\serving\serving_v1.sqlite).Hash` must be
     `AFE3D09BE5E28EACC1F8C1039D48E29820745476B14AEBA7EF5E35B384FD34FB`.
3. Install Docker Desktop and start it (whale icon in the taskbar says "running").
4. Build once, **with internet**: `docker compose build` (about 15 min; it downloads Python packages and the small
   embedding model into the image).
5. **Demo laptop only (Supabase):** the secrets file `%USERPROFILE%\secrets\taxonomy.env` must hold `SUPABASE_DB_URL`.
   Then run once: `python scripts/make_app_env.py`. It writes `%USERPROFILE%\secrets\taxonomy_app.env` with only
   `SUPABASE_DB_URL`, the one value Docker gets. Teammates skip this step and use SQLite.

## 1. Start, check, reset, stop (Docker)

Warning: run these commands in the repo folder (the one with `docker-compose.yml`).

1. Start: `docker compose up -d`. Wait about 35 s (Supabase: the API loads the serving data from Oregon at start, about
   11 s). This one command starts the API and the UI. Check the backend: `docker compose logs api` shows
   `backend: supabase` (or `backend: sqlite` in the fallback). Wait for the line `warm-up title match done in ...`
   (about 10 s): the language model is then loaded, so the first title search is fast.
   Backup if that line is missing: before the audience arrives, sign in as Maya and search any title once (the
   first search loads the model, about 10 s).
2. Check the API: open <http://localhost:8000/docs>. The page must list the endpoints and show version 1.3.0
   (`ui-integration-v2`; 1.2.0 on `ui-integration`).
   If not, read the log: `docker compose logs api`.
3. **Before each rehearsal and before the real demo, reset the sample data** (the API can keep running).
   Warning: on Supabase the data is shared by the whole team. **Only the demo runner resets it**:
   `docker compose exec api python scripts/reset_demo.py --confirm-shared`. Without the flag it refuses.
   On SQLite (your own copy): `docker compose exec api python scripts/reset_demo.py`.
   Without a reset, old drafts stay, and the candidate labels do not start at Candidate A (a person keeps the label
   they got the first time).
4. Open the UI: <http://localhost:3000>, on `localhost`, not `127.0.0.1`. In this browser, also clear the old browser
   data once after a reset: press F12, open Console, run `localStorage.clear()`, and reload.
5. Stop: `docker compose down`. The sample data stays on the Docker volume. (`docker compose down -v` deletes it;
   the next start seeds it again.)

Settings (optional): `DB_BACKEND` (`supabase` default, or `sqlite`), `CORS_ORIGINS`, `APP_SESSION_SECRET` and
`API_PORT` are read from your shell (never put keys in a file inside the repo folder). Without them: CORS allows `http://localhost:5173` and
`http://localhost:3000`, port 8000, and a session secret is created once on the volume, so sign-ins survive a restart.

**Fallback if Docker fails:** use Python 3.11 on Windows instead. Steps 0.1 and 0.2 still apply.
1. `py -3.11 -m pip install -r requirements.txt`.
2. Download the model once, with internet:
   `py -3.11 -c "from sentence_transformers import SentenceTransformer as S; S('BAAI/bge-small-en-v1.5', revision='5c38ec7c405ec4b44b94cc5a9bb96e735b38267a')"`.
3. Start: `powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1` (first `$env:DB_BACKEND = "sqlite"` unless this
   laptop has the Supabase secrets file; set `$env:TAXONOMY_PYTHON` to your
   `python.exe` if it says "Python 3.11 not found"). Leave this window open.
4. Reset: `powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1` (on Supabase add `--confirm-shared`; demo
   runner only). Stop: Ctrl+C.
5. UI: in a second window, `py -3.11 -m http.server 3000 --directory ui`, then open <http://localhost:3000>.

## 1b. Internet down → switch to SQLite (about 2 minutes)

The same demo on local data. It needs `data\serving\serving_v1.sqlite` on the laptop (step 0.2): check it now, before
Dec 11. Drafts made on Supabase are not in the local copy; the reset gives the same sample start.
1. Stop: `docker compose down`.
2. Switch: `$env:DB_BACKEND = "sqlite"` (this PowerShell window only).
3. Start: `docker compose up -d`. Wait about 15 s. `docker compose logs api` must show `backend: sqlite`.
4. Reset: `docker compose exec api python scripts/reset_demo.py`.
5. In the browser: F12 → Console → `localStorage.clear()`, reload, and sign in again (old sessions do not carry
   over).
6. Back to Supabase later: `docker compose down`, `Remove-Item Env:DB_BACKEND`, `docker compose up -d`.

## 2. Click path through the UI (UI v2, Data Engineer; three browsers)

Draft for branch `ui-integration-v2` (Priyanka's redesign on API 1.3.0). Until the freeze (Dec 10, 12:00) passes,
the demo uses `ui-integration` and its own runbook. `python scripts/ui_e2e.py` will run this path (being updated).
Use three browser windows (or profiles), one per person: requirements, status, route, offer and the employee's view
come from the API, so every window sees them. Applications, mail and the employee's "Open to internal moves" switch
stay in each browser (sample layer, labelled "Sample data").

Honest line about the role (decision D4): Data Engineer has 209 postings; the task groups shown on its page are less
stable than our bar (shown-group stability 0.68 against 0.70), while the full set of its groups passes (0.74).

**HM window: Maya Chen** (`maya@northbeam.io`, password `demo`)

1. On "My roles", type "Data Engineer" and click Create. The box lists the closest role families. Click
   "data engineer". Step 1 opens with 6 task groups, in the API's order.
2. Tick 3 task groups: "Develop operational or technical procedures or standards.", "Design databases." and
   "Maintain operational records.". The skills appear in four sections, each with its reason line. "Maintain
   operational records." has no skill of its own: the box says so in a sentence. No percentages anywhere.
3. **Mark Python and SQL as Core.** Both are under "Also common for this role", so they start as Optional. Set the
   Core/Optional tag of each to Core. Say why: Core or Optional is the hiring manager's choice, and only Core
   requirements count when the next screen looks for people inside (her rule: at least 3 core requirements shown,
   including a task and a skill). Without this step only one person qualifies.
4. Pick Experience "3–5 years". The stats tiles show tasks and skills with their core / optional split.
5. Click Continue (step 2, Look inside). Three candidates are named: **Marcus Owens is Candidate A** (4 core
   requirements: he also shows data quality), then Amara Okafor and Sofia Ramos. The headline reads "6 of 23 core
   requirements recognised inside"; the rest are in the collapsed list "Not seen in recognition yet". Hannah Brooks is
   counted but never named (she is not open to internal moves).
6. Click "Post internally". Step 3: click Send to HR.

**HR window: Ana D.** (`ana@northbeam.io`, `demo`)

7. Open the role from "My reviews". Type the note "Please add the cloud tasks." Click Request changes.

**HM window**

8. "My roles" shows "Changes requested". Open the role: step 1 shows HR's note. Go to step 3 and click Send again.

**HR window**

9. Open Review. Offer: location "Boston, MA", salary optional. Click Approve. On the next screen click "Post internally".

**Employee window: Amara Okafor** (`amara.okafor@northbeam.io`, `demo`)

10. The feed and Openings list "Data Engineer", Employees only, with her match ("3/23 core"). The employee login can
    only read posted roles: no drafts, no candidates, no recognition of others, no history.

**HR window**

11. Open the role's Post page and click "Mark filled" at the end of the demo (status Filled internally; Amara's
    openings no longer list it).

**Same browser (applications, mail, opt-in are browser-only: do these in one window)**

12. Sign out, sign in as Amara: Openings → Data Engineer → Apply ("Applied"). Sign out, sign in as Maya: Mail has
    Amara's application; Look inside tags Amara "Applied"; Send to HR says "1 employee has applied".
13. Her opt-in: sign in as Amara → My profile → switch "Open to internal moves" off. Sign in as Maya → Look inside:
    only Marcus and Sofia are named, and the page says "fewer than 3 more would fit but are not open to internal
    moves". Switch it back on as Amara.

`python scripts/ui_e2e.py` runs steps 1-13 (16 checks) in three browser windows; steps 12-13 run in the HM window.


## 2b. Real sign-in with access approval (branch `auth-approval`, `AUTH_MODE=supabase`)

**Freeze rule:** this goes into the demo only if every check is green by **Dec 10, 12:00**. Otherwise the demo runs
personas (section 2), which stays the default. API 1.4.0; its own Supabase schema `app_state_auth` (never the shared
`app_state`).

**What changes.** People sign in with a real account (Supabase Auth, e-mail confirmed). New accounts wait for an
admin. A pending or revoked account sees one page: "Your account is waiting for access. Contact your admin to use
Rolesmith." Every API endpoint except `/health`, `/auth/me` and `/auth/config` needs an approved account, the market
endpoints too. Role rules stay (the employee sees posted roles only).

**One-time setup (demo laptop).**

1. Supabase dashboard → Authentication → URL Configuration: Site URL `http://localhost:3000`; Redirect URLs
   `http://localhost:3000/auth-confirmed.html` and `http://localhost:3000/reset-password.html`. (Netlify later: add
   its URLs there, and set `AUTH_SITE_URL`.)
2. Authentication → Providers → Email: keep it on, with "Confirm email" on.
3. Secrets file (`%USERPROFILE%\secrets\taxonomy.env`, never in the repo): `SUPABASE_URL`, `SUPABASE_ANON_KEY`,
   `SUPABASE_SERVICE_ROLE_KEY` (scripts only; the API never gets it) and `DEMO_ACCOUNT_PASSWORD`.
4. Back up first (only with the team's OK: it costs egress, section 2c): `python scripts/backup_supabase.py --allow-supabase-egress --schemas app_state app_state_v2 --out data\supabase_backup_<date>`
   (it must end with "all_match: True").
5. Make the schema with the migration runner only: `$env:APP_STATE_SCHEMA = "app_state_auth"; python scripts/reset_demo.py --confirm-shared`
   (drops and rebuilds `app_state_auth` only: migrations 0001-0008, then the sample data).
6. `python scripts/make_app_env.py` (adds the Auth URL and the anon key to the API's own file; never the service key).
7. Demo accounts: `python scripts/create_demo_accounts.py`. It makes `maya@example.com` (hiring manager),
   `ana@example.com` (HR), `amara@example.com` (employee, p1), `hannah@example.com` (employee, p7) and
   `admin@example.com` (admin), confirmed and approved. No e-mail is sent. The password is `DEMO_ACCOUNT_PASSWORD`;
   it is never printed. Run it again after step 5 (a reset empties the access table, not the Auth accounts).
8. Optional, live forgot-password demo: `python scripts/create_demo_accounts.py --extra-email <your real address>`
   (hiring manager by default). Only this account ever gets e-mail, and only when you ask for a reset link.

**First admin (outside the demo accounts).** Sign up on `signup.html`, confirm the e-mail, then run
`python scripts/create_first_admin.py --email <address>` once. It refuses when an admin exists. There is no other way
to make an admin; the admin page never grants the admin role.

**Start.** `$env:AUTH_MODE = "supabase"; docker compose up -d` (Python fallback: set the same variable before
`run_demo.ps1`). `docker compose logs api` shows the warm-up line. Open <http://localhost:3000/signin.html>: it shows
"Forgot password?" and "Create an account".

**Approving users.** Sign in as `admin@example.com`: the Access page opens. "Waiting for approval" lists new
accounts with their e-mail (read from Supabase Auth, not stored by us). Choose a role; an employee also needs their
sample person (p1-p10). Click Approve. Under "Accounts": change a role (Save role), Revoke, or Delete (removes the
access row and the sign-in account). Pending accounts not approved within 14 days are deleted by the nightly job.

**3-browser demo with real logins.** Same click path as section 2, but sign in with `maya@example.com` (window 1),
`ana@example.com` (window 2) and `amara@example.com` (window 3), password `DEMO_ACCOUNT_PASSWORD`. Then show the
access story: a new sign-up in a private window lands on the waiting page; approve it on the Access page; reload.
`python scripts/ui_auth_e2e.py` runs all of this locally against a fake Auth server (12 access steps, the 16-step
story, the hard-case UI part); `--backend supabase --allow-supabase-egress` uses `app_state_auth` (team's OK
   and a backup first; section 2c).

**Live forgot-password.** On `forgot.html`, enter the extra account's address. Open the mail, click the link, set a
new password on `reset-password.html`, sign in. Supabase's built-in mailer sends only a few mails per hour.

**Nightly cleanup.** `python scripts/cleanup_pending.py` (try `--dry-run` first). Windows Task Scheduler, daily:
`schtasks /Create /SC DAILY /ST 02:00 /TN RolesmithCleanup /TR "<python.exe> C:\master-integration\scripts\cleanup_pending.py"`
(the task needs `DB_BACKEND=supabase` and `APP_STATE_SCHEMA=app_state_auth` in the user's environment).

**Switch back to personas.** `$env:AUTH_MODE = "personas"; docker compose up -d` (or close the window that set it:
personas is the default). Nothing else changes: the persona sign-in and section 2 work as before. The accounts stay
in Supabase Auth, unused.

| symptom (`AUTH_MODE=supabase`) | fix |
|---|---|
| Sign-in says "Confirm your email first" | Open the confirmation link in the mail. Demo accounts are confirmed already: run step 7 again. |
| Everyone lands on the waiting page after a reset | The reset emptied the access table: run `create_demo_accounts.py` again. |
| "Sign in again (…)" / 401 bad_token | The session expired or belongs to another project: sign out and in. |
| No confirmation or reset mail | The built-in mailer's hourly limit: wait, or use the demo accounts (no mail needed). |

## 2c. Supabase egress (free tier: 5 GB a month; over quota until Dec 20, 2026)

**Why.** Egress is data sent out of Supabase. Before the fix, every API start on `DB_BACKEND=supabase` downloaded all
15 serving tables (about 372,000 rows, ~97 MB). A full test suite on Supabase starts the API about 6 times
(~0.6 GB), a load test sends thousands of app-state requests (~0.15 GB), and a full backup reads everything twice.
Deleting data does not reduce egress.

**Now.**
- The API serves from the local release file `data/serving/serving_v1.sqlite` on both backends. On Supabase it reads
  only the one-row `serving.release` (a few KB) and checks the file's checksum. On a mismatch or a missing file it
  stops with the reason. `SERVING_FULL_LOAD=1` forces the old full download (~97 MB): only when a new release is
  loaded and the local file cannot be updated. The app state stays live in Supabase.
- Test, check and load scripts refuse to run against Supabase without `--allow-supabase-egress`: `pytest` (when
  `DB_BACKEND=supabase`), `scripts/ui_e2e.py`, `hard_cases.py` (also the load test), `demo_flow.py`,
  `check_sample_evidence.py`, `backup_supabase.py`, `load_supabase.py`, `load_supabase_v2.py`,
  `check_serving_release.py` (and `ui_auth_e2e.py --backend supabase` on `auth-approval`). Scripts that drive a
  running API ask it first: every answer has the header `X-Data-Backend`.
- **The tag `demo-2026-12-11` is SQLite-only.** It predates this fix: on `DB_BACKEND=supabase` it downloads all
  serving tables (~97 MB) at every start, and its scripts have no guard. Never run it with
  `DB_BACKEND=supabase`: set `$env:DB_BACKEND = "sqlite"` before starting it (section 1b), every time.
- SQLite test runs make zero Supabase connections (the database URL is not loaded; a test checks it).
- Use `DB_BACKEND=sqlite` for all development and testing. Supabase only for: the release check, the demo
  rehearsal and the demo, each with the team's OK.


## 5. Freeze checklist (decision Dec 10, 12:00)

Three options. Pick the first one whose list is all green at 12:00. Everything here except the last two commands of
each day runs on SQLite (no Supabase egress). The two Supabase steps need the team's OK (section 2c).

| option | branch | sign-in | Supabase store |
|---|---|---|---|
| A `v2-auth` | `auth-approval` | real accounts, admin approval (`AUTH_MODE=supabase`) | `app_state_auth` |
| B `v2` | `ui-integration-v2` | personas (her demo form) | `app_state_v2` |
| C `v1` | `ui-integration` (the fallback) | personas | `app_state` (shared) |

**Must be green.**
- All options: `python scripts/rehearse.py --option <A/B/C>` on SQLite ends "REHEARSAL GREEN" (4 of 4 steps) on the
  demo laptop; `python -m pytest -q` passes on SQLite; `python scripts/check_serving_release.py
  --allow-supabase-egress` says "match" (done Dec 7: match).
- A also: `$env:AUTH_MODE = "supabase"; python -m pytest -q` passes; `python scripts/ui_auth_e2e.py` 28 of 28;
  Supabase dashboard settings done and `SUPABASE_SERVICE_ROLE_KEY` + `DEMO_ACCOUNT_PASSWORD` in the secrets file
  (section 2b); Priyanka reviewed PR #5 and Dhanush merged it into `ui-integration-v2` (or the demo runs from
  `auth-approval`).
- A and B: Priyanka reviewed PR #4 (`ui-integration-v2`); the Core rule is confirmed (or the current one is kept).
- C: nothing more (it is the tested fallback).

**Dec 10, after the decision (option X = v2-auth, v2 or v1; Python 3.11, PowerShell, from the repo folder):**
1. `git checkout <branch of X>`, then `git pull`.
2. Start the UI only: `docker compose up -d ui` (or `python -m http.server 3000 --directory ui` in its own window).
3. Rehearsal on SQLite: `python scripts/rehearse.py --option X` → "REHEARSAL GREEN".
4. With the team's OK, the rehearsal on Supabase (~15-20 MB of egress):
   `python scripts/rehearse.py --option X --backend supabase --allow-supabase-egress` → "REHEARSAL GREEN". It ends
   with a reset, so the Supabase store is clean for the demo (A: the demo accounts are approved again).
5. `docker compose down` (stops the UI).

**Dec 11, the demo (with the team's OK; ~15 MB of egress):**
1. `git checkout <branch of X>`.
2. `$env:DB_BACKEND = "supabase"` (A also: `$env:AUTH_MODE = "supabase"`), then `docker compose up -d`.
3. `docker compose logs api` must show "serving data loaded from local cache serving_v1.sqlite, matches Supabase
   release v1" (and, on A and B, the warm-up line). A "STOP: checksum mismatch" means the local file is not the
   release: do not set `SERVING_FULL_LOAD`; switch to SQLite (step 6).
4. Open <http://localhost:3000>. Click path: section 2 (B), section 2b with the demo accounts (A), or one browser (C).
5. After the demo: `docker compose down`.
6. If Supabase fails (no internet, 402 over quota, errors): section 1b, `$env:DB_BACKEND = "sqlite"`, then
   `docker compose up -d` and `docker compose exec api python scripts/reset_demo.py`. Same click path, local data.
   (A on SQLite needs Supabase Auth for sign-in: use B or C on SQLite instead.)

## 3. If something fails

| symptom | fix |
|---|---|
| Start fails: port 8000 in use ("port is already allocated") | Another API is running. Stop it (`docker compose down`, or Ctrl+C in a `run_demo.ps1` window), or find it with `netstat -ano \| findstr :8000` and stop it with `Stop-Process -Id <PID>`. Or use another port: `$env:API_PORT = "8001"; docker compose up -d` (fallback: `run_demo.ps1 -Port 8001`), and point the frontend proxy to 8001. |
| Log says "STOP: ... serving_v1.sqlite not found" | Step 0.2 is missing: put the file in `data\serving\`, then `docker compose up -d` again. |
| Log says "STOP: DB_BACKEND=supabase needs SUPABASE_DB_URL" | Demo laptop: step 0.5 (`python scripts/make_app_env.py`), then `docker compose up -d`. Anyone else: `$env:DB_BACKEND = "sqlite"`, then `docker compose up -d`. |
| Internet is down, or Supabase errors (500s, "connection failed" in `docker compose logs api`) | Switch to SQLite: section 1b. |
| Reset says "STOP: ... shared by the whole team" | You are on Supabase. Only the demo runner resets it, with `--confirm-shared`. For your own copy use SQLite (section 1b). |
| `docker compose` says it cannot connect / "error during connect" | Docker Desktop is not running: start it, wait for "running", try again. |
| The UI says "Cannot reach the API" | `docker compose ps` must show `api` and `ui` running; open <http://localhost:8000/docs>. |
| UI shows old route, offer or roles after a reset | Clear the browser data: F12 → Console → `localStorage.clear()`, reload. |
| A screen shows 401 / "not signed in" | `AUTH_MODE=supabase`: see section 2b. Personas: pick the persona again. Sessions survive `docker compose restart` and a `run_demo.ps1` restart. |
| Old drafts, no company standard list, or odd data | The demo store is stale: `docker compose exec api python scripts/reset_demo.py` (Supabase: add `--confirm-shared`, demo runner only; fallback: `reset_demo.ps1`), then sign in again. |
| Browser console shows a CORS error | Open the frontend on `localhost`, not `127.0.0.1`. If its port is not 5173 or 3000: `$env:CORS_ORIGINS = "http://localhost:<port>"; docker compose up -d` (it recreates the container; the data stays). A Vite proxy avoids CORS. |
| `/docs` does not open | `docker compose logs api` shows the error. Fallback: "Python 3.11 not found": set `$env:TAXONOMY_PYTHON` to `python.exe`. |

**Fallback if the UI fails:** run the same story from <http://localhost:8000/docs>. For each step, open the
endpoint, click "Try it out", paste the body from the matching step of `docs/api/demo_transcript.json`, and click
"Execute". Start with `POST /session`
`{"user_id": "u-hm"}`; the browser keeps the cookie. Switch persona with `POST /session` again (`u-hr`, `u-ta`,
`u-admin`). The IDs come from the previous answers (for example `req_id` from "create draft").

## 4. Say this honestly

- **Consent is simulated.** The admin persona clicks "consent" for the employee, and the screen labels it
  "simulated". In the real product, the employee consents in their own app.
- **All people and recognition are sample data.** Names end in "(sample)". Recognition, candidates and engagement
  numbers are made up and labelled "sample data: fictional people and numbers, not measured".
- **Stability varies by role.** The skill lists come from real postings. Some roles give more stable lists than
  others. The three demo roles are among the most stable (role pages: systems / network admin 0.82, paralegal 0.78,
  data scientist 0.73; all displayed groups 0.68). Contracts, compliance and security are not shown for that reason.
- **Speed on Supabase:** role, task and skill pages answer at once (the serving data is in the API's memory). Saving
  and loading drafts, approvals and candidates takes about 0.3-1.2 s per click: each database step goes from Boston
  to the Supabase server in Oregon and back (about 0.1 s each, 2-11 steps per click). That is fine for one presenter.
  Under 20 users at once the slowest 5% of requests take up to 2.9 s (bar: 1 s); on SQLite 0.9 s. Faster: fewer
  steps per click, or a database region closer to Boston (open item).
- Task groups are O\*NET work activities. A few task groups can be mapped wrongly; none of them is shown on these
  role pages.
- **Known limits from the hard-case suite** (`tests/e2e/hard_cases.yaml`, results
  `reports/integration/hard_cases_results.json`; say them if asked, and stay on the click path):
  - **Titles outside the 13 roles** ("Chef", "Truck Driver") get "This title isn't covered yet. Choose the closest
    role from the full list." and all 13 roles (API 1.2.0; 10 of 10 test titles). The cut-off was chosen on existing
    data, not on the test titles: about 5 in 100 real in-scope titles also get "not covered". Examples:
    "e-Discovery Specialist", "Legal Operations Analyst", "Penetration Tester". The HM then picks from the full list.
    The other way round, a few one-word titles outside the 13 roles slip through: "Nurse" alone shows candidates
    (help desk first) instead of "not covered" ("Registered Nurse" is not covered). Nothing is made until the HM
    picks; found in the README test on 2026-12-07, not tuned.
  - **Vague titles** ("Analyst", "Consultant") show 2-3 candidates. The HM picks one; the UI never picks by itself.
  - **Niche titles:** the right role family is among the candidates for 21 of 22 niche titles (the miss is
    "e-Discovery Specialist", shown as not covered). The HM picks it from the box.
  - **Duty text → task group** finds the right group in the top 3 for 5 of 11 written duties (known open bar, E10).
    The UI does not use duty search.
  - Messy input (typos, capitals, emojis, other languages, very long text, SQL or prompt-injection text) gives a
    normal answer or a clear 422 error. There is no LLM in the request path, so prompt injection does nothing.
