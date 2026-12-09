# Demo runbook (Friday 2026-12-11)

**The demo runs from `main` on Azure:** <https://rolesmith-app.netlify.app> (UI on Netlify, API on Azure Container
Apps, Azure Database for PostgreSQL). Setup, live checks, credits and the Dec 12 steps: section 6. Click path: section 2,
in three browser windows (hiring manager, HR, employee).

**Fallback: local Docker on SQLite** (`DB_BACKEND=sqlite`, sections 0, 1 and 1b; teammates: docs/RUNNING.md). The same
demo on local data, with no network. If the hosted demo is not green by Dec 10, 12:00, the demo runs this way. Stay on
`main`. The tag `demo-2026-12-11` holds the tested API without the UI; use it only for the API-only fallback (section 3).

**Supabase is not on the demo path** (free-tier egress limit, section 2c). It is kept as it is for sign-in later. Where
sections 0 and 1 still mention Supabase or `--confirm-shared`, skip that: on the fallback, set
`$env:DB_BACKEND = "sqlite"` before `docker compose up -d`.

**Build the Docker image on the demo laptop before Dec 11.** The first build takes about 15 minutes and needs
internet.

For: teammates who run the demo without Dhanush. Windows, PowerShell, from the repo folder. Free: no paid calls (the
API never calls an LLM, and no LLM key reaches Docker). API details: `docs/frontend_api_guide.md`. Each step below
matches a step of `docs/api/demo_transcript.json` (step IDs in brackets).

## 0. One-time setup on a new machine

1. Get the code: `git clone https://github.com/1303d/Master-Project.git taxonomy-demo`, then `cd taxonomy-demo`,
   and stay on `main` (API-only fallback: `git checkout demo-2026-12-11`).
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
2. Check the API: open <http://localhost:8000/docs>. The page must list the endpoints and show version 1.3.2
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

The click path on `main` (Priyanka's UI v2, API 1.3.2): the same on the hosted demo and on the local SQLite fallback.
`python scripts/ui_e2e.py` runs this path (16/16 live through rolesmith-app.netlify.app on 2026-12-08).
Use three browser windows (or profiles), one per person: requirements, status, route, offer and the employee's view
come from the API, so every window sees them. Applications, mail and the employee's "Open to internal moves" switch
stay in each browser (sample layer, labelled "Sample data").

Honest line about the role (decision D4): Data Engineer has 209 postings (`roles.n_postings` in `serving_v1.sqlite`; the UI sample list in `ui/js/data.js` says 210); the task groups shown on its page are less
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

## 6. Hosted demo (Azure; branch `main`)

**Source of truth: `main`** (since 2026-12-08, PR #7). Netlify and the API image build from `main`; the branch and
tag map is in docs/REPO_MAP.md.

**What and why.** The hosted demo uses **Azure Database for PostgreSQL** (Flexible Server, B1MS, 32 GB, Canada
Central), not Supabase: Supabase's free tier allows 5 GB of egress a month and went over it in December (section 2c).
Supabase is kept as it is (nothing deleted or copied out of it); it will host sign-in (Supabase Auth) later.
The API runs on **Azure Container Apps** (Canada Central, 1 vCPU / 2 GiB, `DB_BACKEND=postgres`, `AUTH_MODE=personas`),
the UI on **Netlify** (the production deploy of `main`; Netlify forwards `/api/*` to the API, so the browser sees
one site). Region: West US 2, East US and East US 2 refuse Postgres for this subscription, and its policy allows only
Canada Central, North Central US, Belgium Central, Germany West Central and Sweden Central; Canada Central is the
closest to Boston and fine for Ireland. Subscription: **Azure for Students only** (never SPS Shared Services; never
upgrade). Every resource is in `taxonomy-demo-rg` with the tag `project=taxonomy-demo`.

**Live URLs** (no codes here; the access code is `ACCESS_CODE` in the secrets file, shared with visitors privately):
- UI: <https://rolesmith-app.netlify.app> (Netlify, builds `main`).
- **Share the access link** (privately; the code is never written in a file or report):
  `https://rolesmith-app.netlify.app/#access=<ACCESS_CODE>`. The page saves the code in the browser and removes
  it from the address bar at once. Use `#access=`, not `?access=` (also accepted): the part after `#` never reaches a
  server, so it is in no server log. Without a saved code the page asks once (pop-up); a code the API refuses is
  cleared and asked once.
- API: <https://taxonomy-demo-api.proudstone-7c663bff.canadacentral.azurecontainerapps.io> (`/health` is open; every
  other path, `/docs` included, needs the access code).
- **Until after the demo the access code is off** (2026-12-08: `ACCESS_CODE_REQUIRED=false`; the `ACCESS_CODE` secret
  is unchanged). The API answers without a code, so the UI never asks; the plain URL and the `#access=` link both
  work. `/docs`, `/redoc` and `/openapi.json` still need the code. The posting quotes of `GET /skills/{id}/why`
  (`quote`), `GET /roles/{id}/tasks` (`representative_tasks[].wording`) and `POST /tasks/match`
  (`nearest_tasks[].wording`) are publicly readable meanwhile.
- **Rate limit per browser** (the API is open, and a demo room shares one IP): `RATE_LIMIT_PER_MIN=600` and
  `RATE_LIMIT_WRITE_PER_MIN=60` (calls that change data) per browser, keyed on a random `rate_id` cookie (not the
  sign-in cookie: that one is the same for everyone signed in as the same persona); ceilings
  `RATE_LIMIT_IP_PER_MIN=5000` per visitor IP (also catches a client that drops cookies) and
  `RATE_LIMIT_HOP_PER_MIN=10000` per connecting address (a forged `X-Forwarded-For`); else 429 with `Retry-After`.
  Tested on SQLite from one IP: 3 e2e browsers + the hard cases + 3 windows returning to view every 5.5 s = 2,816
  requests, 0 refused. A load test from one address needs them off:
  `--remove-env-vars RATE_LIMIT_PER_MIN RATE_LIMIT_IP_PER_MIN RATE_LIMIT_HOP_PER_MIN`.
- **After the demo: set ACCESS_CODE_REQUIRED=true and restart, then share the #access= link again:**
  `az containerapp update -n taxonomy-demo-api -g taxonomy-demo-rg --set-env-vars ACCESS_CODE_REQUIRED=true`
  (a new revision = a restart); check `/roles` without the code gives 401.

**Shared workspace (tell demo visitors).** Everyone who opens the hosted demo uses the same fictional company and the
same demo people (Maya, Ana, Amara, Hannah; password `demo`). A draft one visitor creates is visible to the others.
Do not type real personal data. The data resets every night at 08:00 UTC (03:00 Boston, 08:00 Ireland).

**Secrets** (only as Container Apps secrets, values in `%USERPROFILE%\secrets\taxonomy.env`, never printed):
`DATABASE_URL` (the API's own database user `taxapi`), `APP_SESSION_SECRET`, `ACCESS_CODE`, `RESET_TOKEN`. Never
`ANTHROPIC_API_KEY` or any Supabase key. The registry pull uses a token (`aca-pull`) that can only read the `taxonomy-api`
repository (express environments do not support a managed identity for the registry). **Its password has no expiry**
(checked 2026-12-08: `az acr token show -n aca-pull -r taxonomydemo53a156 --query credentials.passwords`). To rotate it:
`az acr token credential generate -n aca-pull -r taxonomydemo53a156 --password1`, then
`az containerapp registry set -n taxonomy-demo-api -g taxonomy-demo-rg --server taxonomydemo53a156.azurecr.io
--username aca-pull --password <new>` (never print it; keep it as `ACR_PULL_TOKEN` in the secrets file).

**Database rights.** The admin (`taxadmin`) runs migrations and loads. The API's user `taxapi` has: CONNECT; serving
SELECT; `app_state_v2` SELECT, INSERT, UPDATE, DELETE, TRUNCATE (the nightly reset) and sequences; no CREATE, no DROP,
owner of nothing (`scripts/azure_pg_setup.py`). Network: public access only from Azure services and the admin's IP;
TLS required.

**Load or reload the database (from local files only, never from Supabase; PowerShell, repo folder):**
```
$env:DB_BACKEND = "postgres"            # DATABASE_URL (the admin) comes from the secrets file
python scripts/load_supabase.py --serving --replace          # serving from data/serving/serving_v1.sqlite + release row
python scripts/load_supabase.py --app-state --confirm-shared # app_state_v2: migrations (FROZEN.json check) + sample seed
python scripts/azure_pg_setup.py                             # the API user's rights (again after --replace)
```
The loader prints "counts and checksums all match: True" and writes `reports/integration/postgres_load.json`.
Your IP changed? Add it: `az postgres flexible-server firewall-rule create -g taxonomy-demo-rg -s taxonomy-demo-pg
-n admin-ip --start-ip-address <ip> --end-ip-address <ip>`.

**New API version (build, push, roll out):**
```
az account show --query name -o tsv     # must say: Azure for Students
docker build --target demo -t taxonomydemo53a156.azurecr.io/taxonomy-api:<tag> .
az acr login -n taxonomydemo53a156; docker push taxonomydemo53a156.azurecr.io/taxonomy-api:<tag>
az containerapp update -n taxonomy-demo-api -g taxonomy-demo-rg --image taxonomydemo53a156.azurecr.io/taxonomy-api:<tag>
```
Logs must show "serving data loaded from local cache serving_v1.sqlite, matches Postgres release v1":
`az containerapp logs show -n taxonomy-demo-api -g taxonomy-demo-rg --tail 50`.

**Load bar (1 s p95, as users experience it):** `python scripts/hard_cases.py --api <API> --skip-ui --load-users 20
--load-seconds 300 --reuse-connections` with `$env:API_ACCESS_CODE` set. 2026-12-08: client p95 359 ms, server p95
261 ms (header `Server-Timing`), 0 errors (`reports/integration/azure_live_checks.json`). Without
`--reuse-connections` every sign-in opens a new connection, unlike a browser, and the client p95 was 1.6 s.

**Reset the demo data now:** GitHub, Actions, `demo-keepalive`, "Run workflow", tick "Also reset". Or:
`curl -X POST -H "X-Reset-Token: <RESET_TOKEN>" <API>/admin/reset`.

**Netlify credits (limited: about 15 per production deploy; 160 left on 2026-12-08).** `netlify.toml` has an
`ignore` rule: Netlify builds only when `ui/` or `netlify.toml` changed since the last built commit, so docs, README and
API-only pushes show as skipped. A retry of the same commit always builds. Batch UI changes into one push; run API
checks against the API address directly, not through `/api` on Netlify; never load-test through Netlify.

**Netlify credit rules until Dec 11, end of day** (the free plan pauses the whole site at 0 credits until the next
billing cycle):
- Never let the balance drop below **60 credits**. On 2026-12-09 it was 148, so at most about 5 more UI deploys.
- If a deploy breaks something, **roll back in Netlify** instead of pushing a fix; a rollback costs no credits:
  Deploys, open an earlier deploy that was live, "..." menu, "Publish this version" (wording may differ).
- **Never use Netlify's own agent runs** ("New version from the live app", the "Make a ..." box): they spend credits.
- After each deploy, note the credit count.

**Netlify (once; Netlify site settings).**
1. Add new site, Import an existing project, GitHub, this repository.
2. Branch to deploy: `main`. Base directory: empty. Build command and publish directory: leave empty
   (`netlify.toml` sets them: publish `ui`).
3. Site configuration, Environment variables, Add: `API_URL` = the API address above (no trailing slash), scope Builds.
4. Production branch = `main`: Site configuration, Build & deploy, Continuous deployment, Branches and deploy
   contexts, Configure: Production branch `main`; Branch deploys "Deploy only the production branch"; Deploy
   Previews "Don't deploy pull requests"; Save. Then Deploys, Trigger deploy, Deploy site, and check the deploy
   line says `main@<commit>`.
5. Site configuration, Access & security, Visitor access: no site protection (or "Non-production deploys only").
   Netlify's team login would hide the whole site, `/api` included; the access code is the gate.
6. Deploys, Trigger deploy. Then tell the API the exact site origin (CORS; set 2026-12-08):
   `az containerapp update -n taxonomy-demo-api -g taxonomy-demo-rg --set-env-vars
   "CORS_ORIGINS=https://rolesmith-app.netlify.app"`.

**Live UI checks through the access link** (PowerShell, repo folder; `$env:API_ACCESS_CODE` from the secrets file):
`$env:ACCESS_VIA_LINK = "1"`, then `python scripts/ui_e2e.py --ui <UI> --api <UI>/api` and
`python scripts/hard_cases.py --api <UI>/api --ui <UI>`. Every browser enters through `#access=` and stops if a
pop-up shows or the code stays in the address bar. 2026-12-08: e2e 16/16, UI hard cases = baseline, pages ready in
0.5-1.1 s (median, one user; a page waits for ~10 steps in series, each ~65 ms; the server needs 4-32 ms per call).
Reset afterwards.

**GitHub Action `demo-keepalive`** (`.github/workflows/demo-keepalive.yml`): `/health` once an hour (at :30; monitoring
only) and the nightly reset at 08:00 UTC. Scheduled workflows run only from the default branch (`main`). Private
repo: each job counts as at least 1 Actions minute (about 25 a day, of the free 2,000 a month). Add the secret: GitHub, the repository, Settings, Secrets and variables, Actions, New repository secret:
name `RESET_TOKEN`, value = `RESET_TOKEN` from the secrets file. Then tab Variables, New repository variable:
`DEMO_API_URL` = the API address.

**Dec 12 checklist (after the demo week):**

| date | step | done |
|---|---|---|
| 2026-12-12 | `ACCESS_CODE_REQUIRED=true` and restart (above); `/roles` without the code = 401; share the `#access=` link again | [ ] |
| 2026-12-12 | min replicas 0 and pause the keep-warm (below; this also pauses the nightly reset) | [ ] |
| after the demo | change the code default `DB_BACKEND` from `supabase` to `sqlite` (`app/state.py`; a code change, so a PR) | [ ] |
| after the demo | show a one-line dataset credit on the live site (Kaggle LinkedIn Job Postings, CC BY-SA 4.0); a `ui/` change, so Priyanka approves it | [ ] |

**Dec 12 (after the demo week): scale to zero and pause the keep-warm** (otherwise the hourly pings wake a
scale-to-zero app once an hour):
```
az containerapp update -n taxonomy-demo-api -g taxonomy-demo-rg --min-replicas 0
gh workflow disable demo-keepalive        # or GitHub, Actions, demo-keepalive, "..." menu, Disable workflow
```
After that, the first visit after a quiet period waits for a cold start (about 20 s plus the image pull).

**Cost.** Postgres B1MS + 32 GB: covered by the student free services for 12 months if the account still has them
(else about $16 a month from the credit). Registry Standard: on the student free list (12 months). Container App, min 1:
about $1 a day after the monthly free grant. Check: Azure portal, Cost Management, Cost analysis, filter tag
`project = taxonomy-demo`. Delete everything later in one go: `az group delete -n taxonomy-demo-rg` (the team's OK first).

**Fallback (and the freeze rule).** If the hosted version is not green by **Dec 10, 12:00**, the demo runs locally:
Docker on SQLite (section 1b: `$env:DB_BACKEND = "sqlite"`, `docker compose up -d`, then
`docker compose exec api python scripts/reset_demo.py`).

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
| A screen shows 401 / "not signed in" | Pick the persona again. Sessions survive `docker compose restart` and a `run_demo.ps1` restart. |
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
