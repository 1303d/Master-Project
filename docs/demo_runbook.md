# Demo runbook (Friday 2026-12-11)

**Check out the `demo-2026-12-11` tag** (step 0.1). That is the tested demo version.

**Build the Docker image on the demo laptop before Dec 11.** The first build takes about 15 minutes and needs
internet; the demo itself needs none.

For: teammates who run the demo without Dhanush. Windows, PowerShell, from the repo folder. Free and local: no paid
calls; after the first Docker build, no internet needed. API details: `docs/frontend_api_guide.md`. Each step below
matches a step of `docs/api/demo_transcript.json` (step IDs in brackets).

## 0. One-time setup on a new machine

1. Get the code: `git clone https://github.com/1303d/Master-Project.git taxonomy-demo`, then `cd taxonomy-demo`,
   then `git checkout demo-2026-12-11`.
2. Get the data file. It is **not in git**, because it holds masked quotes from job postings.
   - File: `serving_v1.sqlite` (80 MB), in the team's private Google Drive folder `taxonomy-share/demo-2026-12-11/`.
   - Put it here: `data\serving\serving_v1.sqlite` in the repo folder. Create the `data\serving` folder first:
     `mkdir data\serving`.
   - Check it: `(Get-FileHash data\serving\serving_v1.sqlite).Hash` must be
     `AFE3D09BE5E28EACC1F8C1039D48E29820745476B14AEBA7EF5E35B384FD34FB`.
3. Install Docker Desktop and start it (whale icon in the taskbar says "running").
4. Build once, **with internet**: `docker compose build` (about 15 min; it downloads Python packages and the small
   embedding model into the image).

## 1. Start, check, reset, stop (Docker)

Warning: run these commands in the repo folder (the one with `docker-compose.yml`).

1. Start: `docker compose up -d`. Wait about 30 s. This starts the API and the UI.
   The UI is at <http://localhost:3000> (open it on `localhost`, not `127.0.0.1`). Sign in by picking a persona.
   The click path below works in the UI; `docs/ui_integration_notes.md` maps each step to a screen.
2. Check that it is up: open <http://localhost:8000/docs>. The page must list the endpoints and show version 1.1.2.
   If not, read the log: `docker compose logs api`.
3. Before each rehearsal and before the real demo, reset the sample data (the API can keep running):
   `docker compose exec api python scripts/reset_demo.py`. Then sign in again.
4. Stop: `docker compose down`. The sample data stays on the Docker volume. (`docker compose down -v` deletes it;
   the next start seeds it again.)

Settings (optional): `CORS_ORIGINS`, `APP_SESSION_SECRET` and `API_PORT` are read from your shell or from a `.env`
file next to `docker-compose.yml` (never commit it). Without them: CORS allows `http://localhost:5173` and
`http://localhost:3000`, port 8000, and a session secret is created once on the volume, so sign-ins survive a restart.

**Fallback if Docker fails:** use Python 3.11 on Windows instead. Steps 0.1 and 0.2 still apply.
1. `py -3.11 -m pip install -r requirements.txt`.
2. Download the model once, with internet:
   `py -3.11 -c "from sentence_transformers import SentenceTransformer as S; S('BAAI/bge-small-en-v1.5', revision='5c38ec7c405ec4b44b94cc5a9bb96e735b38267a')"`.
3. Start: `powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1` (set `$env:TAXONOMY_PYTHON` to your
   `python.exe` if it says "Python 3.11 not found"). Leave this window open.
4. Reset: `powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1`. Stop: Ctrl+C.

## 2. Click path (three demo roles)

**A. Systems / network admin, the main story** (persona: Hiring Manager)

1. Pick the persona "Hiring Manager (sample)" [1a–1c]. Show the company standard list (5 communication skills) [1d].
2. Open the role "systems / network admin" [2a, 2b]. The page lists 9 common task groups.
   - First show the empty state once [2c-empty]: tick only group 2, "Advise others on the design or use of
     technologies". "Needed for your tasks" shows the sentence "No skill stands out for this task group
     specifically. The skills under “Also common for this role” cover it." Untick it again.
   - Tick groups 1, 3 and 4: "Set up computer systems, networks, or other information systems", "Resolve computer
     problems", "Maintain electronic, computer, or other technical equipment". All three have linked skills.
3. Show the four sections [2c]. Needed for your tasks: network design, VPN, LAN, VMware. Also common for this role:
   collaboration, firewalls. Company standard: communication and 4 more. Point at the reason line under each skill.
4. Create the draft "Senior Systems Administrator" [3a]. The company standard skills are already in it. Save the
   ticked items [3b].
5. Search "ansible" and add Ansible; drop one skill [4a, 4b]. Ansible shows under "Added by you". The company
   standard skills cannot be removed.
6. Submit to HR [5a]. Switch to "HR Partner (sample)": open the draft and send it back with the note "Please confirm
   the network skills." [5b, 5c]. Switch to the HM: resubmit [5d]. Switch to HR: approve, then send to TA [5e, 5f].
   Show the full history [5g].
7. Switch to "Talent Acquisition (sample)": the list and the short status history, without names or notes [6a, 6b].
8. Switch to the HM: internal candidates (sample) [7a, 7b]. Send an intro request for Candidate A [8a].
9. Switch to "Demo Admin (sample)", which simulates the employee: consent [8b, 8c]. Switch to the HM: Candidate A
   now shows the name "Casey Everly (sample)" [8d, 8e].
10. Optional: engagement panel for "Systems Administrator (sample)" (sample numbers) [E6].

**B. Paralegal / legal assistant** (HM) [2d]: open the role, tick groups 1 and 2 ("Prepare legal or regulatory
documents.", "Discuss legal matters with clients, ..."); both have linked skills. Needed: legal research, legal document drafting, contract
drafting. Common: organization, Microsoft Office. The seeded draft "Litigation Paralegal (sample)" is also there.

**C. Data scientist** (HM) [2e]: open the role, tick groups 1 and 3 ("Analyze data to improve operations.",
"Analyze scientific or applied data using mathematical principles."); both have linked skills. Group 2 has none:
leave it unticked. Needed: model evaluation, machine learning, data analysis. Common: Python, SQL. The seeded "Data Scientist (sample)" is waiting with HR (open it as HR).

## 3. If something fails

| symptom | fix |
|---|---|
| Start fails: port 8000 in use ("port is already allocated") | Another API is running. Stop it (`docker compose down`, or Ctrl+C in a `run_demo.ps1` window), or find it with `netstat -ano \| findstr :8000` and stop it with `Stop-Process -Id <PID>`. Or use another port: `$env:API_PORT = "8001"; docker compose up -d` (fallback: `run_demo.ps1 -Port 8001`), and point the frontend proxy to 8001. |
| Log says "STOP: ... serving_v1.sqlite not found" | Step 0.2 is missing: put the file in `data\serving\`, then `docker compose up -d` again. |
| `docker compose` says it cannot connect / "error during connect" | Docker Desktop is not running: start it, wait for "running", try again. |
| A screen shows 401 / "not signed in" | Pick the persona again. Sessions survive `docker compose restart` and a `run_demo.ps1` restart. |
| Old drafts, no company standard list, or odd data | The demo store is stale: `docker compose exec api python scripts/reset_demo.py` (fallback: `reset_demo.ps1`), then sign in again. |
| Browser console shows a CORS error | Open the frontend on `localhost`, not `127.0.0.1`. If its port is not 5173 or 3000: `$env:CORS_ORIGINS = "http://localhost:<port>"; docker compose up -d` (it recreates the container; the data stays). A Vite proxy avoids CORS. |
| `/docs` does not open | `docker compose logs api` shows the error. Fallback: "Python 3.11 not found": set `$env:TAXONOMY_PYTHON` to `python.exe`. |

**Fallback if the frontend fails:** run the same story from <http://localhost:8000/docs>. For each step, open the
endpoint, click "Try it out", paste the body from the transcript step, and click "Execute". Start with `POST /session`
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
- Task groups are O\*NET work activities. A few task groups can be mapped wrongly; none of them is shown on these
  role pages.
