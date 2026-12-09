# Run and test the demo

For teammates: use the hosted demo, or run it on your own Windows laptop and try to break it, in about 20 minutes
plus the first build. The demo script for Friday 2026-12-11 is [demo_runbook.md](demo_runbook.md).
(Moved here from the README on 2026-12-09.)

## Hosted demo (no install)

The UI is <https://rolesmith-app.netlify.app> (Netlify, builds `main`). The API runs on Azure Container Apps with
**Azure Database for PostgreSQL** (`DB_BACKEND=postgres`, API 1.3.2). Supabase was the first database; it was
replaced after the project exceeded its free-tier egress limit (5 GB a month). Supabase stays as it is and will host
sign-in later.

The access code is off until after the demo (`ACCESS_CODE_REQUIRED=false`), so the link opens without a code. After
the demo the code is turned back on and shared privately as a link (never in the repo):
[demo_runbook.md](demo_runbook.md) section 6.

**It is a shared workspace:** every visitor uses the same fictional company and demo people, sees what others create,
and the data resets every night (08:00 UTC). Do not type real personal data.

**Fallback:** local Docker on SQLite (below). If the hosted version is not green by Dec 10, 12:00, the demo runs that
way.

## Local demo on SQLite

**Which data?** You test on **SQLite**, a local copy that only you see (`DB_BACKEND=sqlite`).

**You need:** Git, [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running), about 5 GB of free
disk, and internet for the first build (about 15 minutes). No keys and no paid services.

### 1. Get the code and the data file (once)

1. Open PowerShell in the folder where you keep projects.
2. Run `git clone https://github.com/1303d/Master-Project.git taxonomy-demo`.
3. Run `cd taxonomy-demo`. You are on `main` (API 1.3.2, UI v2).
4. Download `serving_v1.sqlite` and `SHA256SUMS.txt` from the team's private Google Drive folder
   `taxonomy-share/demo-2026-12-11/`. Warning: the file holds masked quotes from job postings. Never put it in git.
5. Run `mkdir data\serving`, then move both files into `data\serving\`.
6. Check the file. This must print `True`:
   ```powershell
   (Get-FileHash data\serving\serving_v1.sqlite).Hash -eq (Get-Content data\serving\SHA256SUMS.txt).Split(" ")[0]
   ```
   `False` means a broken download: download it again.

### 2. Start, reset, open, stop

Warning: set SQLite in **every new PowerShell window** before `docker compose up`. Without it, the API looks for
Supabase (the code default) and stops with "DB_BACKEND=supabase needs SUPABASE_DB_URL".

1. Run `$env:DB_BACKEND = "sqlite"`.
2. Start: `docker compose up -d`. The first time it builds (about 15 minutes). Later starts take about 30 s.
3. Check: `docker compose logs api` shows `backend: sqlite`, and <http://localhost:8000/docs> shows version 1.3.2.
4. Reset the sample data: `docker compose exec api python scripts/reset_demo.py`.
5. Open <http://localhost:3000> (use `localhost`, not `127.0.0.1`). After a reset, also clear the browser data
   once: press F12, open Console, run `localStorage.clear()`, then reload.
   Sign in (demo sign-in, not security: the password is checked in the browser, and each login opens the matching
   API persona). Password `demo` for all:
   - `maya@northbeam.io`: hiring manager (API persona `u-hm`)
   - `ana@northbeam.io`: HR (`u-hr`)
   - `amara.okafor@northbeam.io` (open to internal moves) and `hannah.brooks@northbeam.io` (not open): employees
     (`u-emp`, read-only: posted roles only)
6. Stop: `docker compose down`.

**If Docker fails:** use Python 3.11 without Docker. See "Fallback if Docker fails" in
[demo_runbook.md](demo_runbook.md) section 1 (`scripts\run_demo.ps1`). Set `$env:DB_BACKEND = "sqlite"` first there
too.

### 3. Test checklist (about 20 minutes)

Do a reset (step 2.4) before you start.

1. **Demo path (10 min):** follow [demo_runbook.md](demo_runbook.md) section 2 in three browser windows (hiring
   manager, HR, employee). Each step says what you must see. `python scripts/ui_e2e.py` runs the same path.
2. **Try to break it (7 min).** On the hiring manager page, type each title as a new role:
   - `Chef` and `Registered Nurse`: "This title isn't covered yet. Choose the closest role from the full list." and
     all 13 roles.
   - `Nurse` alone: known gap. It shows candidates (help desk first) instead of "not covered"; nothing is made
     until you pick. No need to report it.
   - `SOC Analyst`: a short list of candidate roles; you pick one. The app never picks by itself.
   - `Analyst`: 2–3 candidates; you pick one.
   - An empty title, a very long title (type to the 60-character limit), and a typo (`Data Scientsit`): a clear
     message or a sensible answer, never a blank page or a crash.
   - Refresh the page in the middle of a step: your work so far is still there, or the page says what to do.
   - Switch people in the middle of a flow (avatar top right → Sign out, sign in as someone else), then switch back.
   - Restart the API while the page is open: `docker compose restart api`. Wait 30 s and continue.
3. **Display checks (3 min), on every page you saw:**
   - No percentages on role, requirement and candidate pages (the HR dashboard keeps its sample percentages,
     labelled "Sample data").
   - A reason under every skill.
   - "Sample data" on every page that shows recognition, people or workforce numbers.
   - Only people who turned on "Open to internal moves" are named (Hannah never is); others are counted only.

### 4. Report a problem

Send it to the team chat with:
1. The step (for example "checklist 2, title Chef").
2. What happened, and what you expected.
3. A screenshot. Warning: keep screenshots on your laptop and in the chat. Never commit them to git.
