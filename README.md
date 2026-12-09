# Taxonomy of Work — Skill Intelligence

**An evidence-grounded skill taxonomy and job-description recommendation system, built from real job postings.**

It helps HR teams decide which skills a role really needs, shows how often employers ask for each one, and backs every suggestion with evidence from real postings. People stay in control: the system suggests, explains and warns, and a person makes the call.

> Graduate capstone, IE 7945 Taxonomy of Work, Northeastern University · Section B (skill taxonomy)

---

## Run and test the demo

For teammates: run the demo on your own Windows laptop and try to break it, in about 20 minutes plus the first
build. The demo script for Friday 2026-12-11 is [docs/demo_runbook.md](docs/demo_runbook.md).

**Which data?** You test on **SQLite**, a local copy that only you see (`DB_BACKEND=sqlite`).

**Hosted demo (no install).** The shared demo runs on Azure: the API on Azure Container Apps with **Azure Database
for PostgreSQL** (`DB_BACKEND=postgres`), the UI on Netlify. It moved off Supabase because Supabase's free tier limits
egress to 5 GB a month and the project went over it; Supabase stays as it is and will host sign-in later. Ask Dhanush
for the access code (never in the repo); the UI is <https://rolesmith-app.netlify.app> (the code is off until after the
demo). **It is a shared workspace:** every visitor uses the same
fictional company and demo people, sees what others create, and the data resets every night (08:00 UTC). Do not type
real personal data. Details: [docs/demo_runbook.md](docs/demo_runbook.md) section 6. **Fallback:** local Docker on
SQLite (below); if the hosted version is not green by Dec 10, 12:00, the demo runs that way.

**You need:** Git, [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running), about 5 GB of free
disk, and internet for the first build (about 15 minutes). No keys and no paid services.

### 1. Get the code and the data file (once)

1. Open PowerShell in the folder where you keep projects.
2. Run `git clone https://github.com/1303d/Master-Project.git taxonomy-demo`.
3. Run `cd taxonomy-demo`, then `git checkout ui-integration-v2` (Priyanka's redesign, API 1.3.2; today's demo
   UI is `ui-integration`, API 1.2.0).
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
Supabase and stops with "DB_BACKEND=supabase needs SUPABASE_DB_URL".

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
[docs/demo_runbook.md](docs/demo_runbook.md) section 1 (`scripts\run_demo.ps1`). Set `$env:DB_BACKEND = "sqlite"`
first there too.

### 3. Test checklist (about 20 minutes)

Do a reset (step 2.4) before you start.

1. **Demo path (10 min):** follow [docs/demo_runbook.md](docs/demo_runbook.md) section 2 in three browser windows
   (hiring manager, HR, employee). Each step says what you must see. `python scripts/ui_e2e.py` runs the same path.
2. **Try to break it (7 min).** On the hiring manager page, type each title as a new role:
   - `Chef` and `Registered Nurse`: "This title isn't covered yet. Choose the closest role from the full list." and
     all 13 roles.
   - `Nurse` alone: known gap. It shows candidates (help desk first) instead of "not covered"; nothing is made
     until you pick. No need to report it.
   - `SOC Analyst`: a short list of candidate roles; you pick one. The app never picks by itself.
   - `Analyst`: 2–3 candidates; you pick one.
   - An empty title, a very long title (type to the 60-character limit), and a typo (`Data Scientsit`): a clear message or
     a sensible answer, never a blank page or a crash.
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

---

## What it does

| | Product | What the user gets |
|---|---|---|
| **B2B** | **HR job-description builder** | Pick a role and sector → see the skills employers ask for, with the share of postings ("64% of 120 postings"), real evidence quotes, "often asked together" suggestions and vendor tool families. Build the JD from a skill cart; nothing is added without approval. |
| **B2C** | **Skill exploration newsletter** *(MVP)* | A weekly issue with a skill of the week, skill showdowns, myths vs. posting evidence and anonymous polls. No accounts and no personal data. |

---

## How it works

```mermaid
flowchart LR
    A[2,000 job postings<br/>AI/Data · IT · Legal] --> B[LLM skill extraction<br/>prompt v9a · Claude Sonnet 5.5]
    B --> C[Entity resolution<br/>duplicate names merged]
    C --> D[Embeddings + clustering<br/>bge-small · UMAP · HDBSCAN]
    D --> E[Taxonomy<br/>concept hierarchy + vendor tool families]
    C --> F[Skill graph<br/>same_as · product_of · related_to · is_a]
    C --> G[Reference links<br/>ESCO · O*NET · Lightcast]
    E --> H[(Supabase / Postgres)]
    F --> H
    G --> H
    H --> I[JD builder · newsletter]
```

1. **Extract:** every posting becomes a list of skills, each typed as skill, knowledge or tool, with an exact evidence quote.
2. **Resolve:** duplicate names ("O365", "Microsoft 365") become one skill, with guards against wrong merges.
3. **Organise:** concept skills are clustered into topics and a multi-level hierarchy. Named tools are grouped by vendor (Microsoft → Azure → Azure AD).
4. **Connect:** a skill graph links products to vendors and skills that are asked for together, with strict thresholds.
5. **Serve:** results go to Postgres views that the dashboard reads.

---

## Key results

| | |
|---|---|
| Postings processed | **2,000** (3 sectors) |
| Skill mentions extracted | **39,821** |
| Unique skills (after entity resolution) | **10,954** |
| Extraction quality, held-out set | **0.80 strict F1 / 0.85 lenient** (30 postings never used in development) |
| Taxonomy | concept hierarchy + **116 vendor families**, 481 nodes in total |
| Reference coverage (ESCO + O\*NET + Lightcast) | **59% of skills, 80% of mentions** |
| Cost of the full 2,000-posting run | **≈ $9.42** |

Every model, prompt and threshold was chosen by a rule written down **before** the comparison was run. The decision log is in [`data/eval/LOG.md`](data/eval/LOG.md).

---

## Quick start

```bash
git clone https://github.com/1303d/Master-Project.git
cd Master-Project
pip install -r requirements.txt
# Keys: copy .env.example to %USERPROFILE%\secrets\taxonomy.env (outside the repo).
# The path is set in src/env_file.py. Never put keys inside the repo.
python scripts/load_supabase_v2.py --dry-run   # rebuilds and checks all tables locally
```

Raw postings and run outputs are not in git (see [Data and licences](#data-and-licences)). To run the demo app, see [Run and test the demo](#run-and-test-the-demo).
See [`docs/for_priyanka.md`](docs/for_priyanka.md) for database access and the dashboard views.

---

## Project journey

| Sprint | Focus | Highlights |
|---|---|---|
| [1](docs/sprints/sprint-1/) | Data and contract | Corpus, schema, reference tables (O\*NET, ESCO) |
| [2](docs/sprints/sprint-2/) | Extraction | Prompt design, gold set, caching and cost tracking |
| [3](docs/sprints/sprint-3/) | Representation and clustering | Embeddings, HDBSCAN, stability analysis |
| [4](docs/sprints/sprint-4/) | Labelling and hierarchy | Topic naming, hierarchy, evaluation against references |
| [Rebase](docs/sprints/rebase/) | 3-sector rebuild | v9a + Sonnet, 2,000 postings, entity resolution, tool layer, skill graph |

Each sprint is also a [GitHub Release](https://github.com/1303d/Master-Project/releases), so you can browse the repo exactly as it was at the end of that sprint.

---

## Branches and tags (2026-12-08)

**`main` is the source of truth.** It holds the pipeline, the API, UI v1 and v2 (with Priyanka's 8 Dec fixes),
Docker and the hosted demo (merged from `ui-integration-v2` via PR #7, merge commit `3aaad97`). Work on a branch
and open a pull request into `main`; `.github/CODEOWNERS`: `ui/` = @PriyankaRajRajendran, the rest = @1303d.

| branch | state |
|---|---|
| `main` | source of truth; Netlify and the Azure API deploy from here |
| `ui-integration-v2` | merged into `main` (PR #7); kept until after the demo |
| `ui-integration` | UI v1 fallback, tag `fallback-v1`; not in `main` |
| `auth-approval` | Supabase sign-in + admin approval, PR #5 into `main`, post-demo |
| `feature/ui` | Priyanka's UI work; not in `main` |
| `feature/integration`, `docker-demo`, `docker-setup`, `feature/backend-serving`, `feature/task-taxonomy`, `feature/skill-stability`, `ci/demo-keepalive` | merged into `main` |
| `feature/task-extraction-validation`, `feature/sprint4-gold-validation-intrusion-v2`, `sprint3/skill-preparation-embeddings` | older work; see their history |

| tag | points at |
|---|---|
| `demo-2026-12-11` | the frozen demo build |
| `fallback-v1` | head of `ui-integration` (UI v1 fallback) |
| `sprint1` … `sprint4`, `sprint4-v1-archive`, `rebase-v1` | sprint milestones |

No branch is deleted before the demo.

## Repository layout

```
src/        pipeline code (extraction, linking, clustering, taxonomy)
scripts/    runnable steps and batch drivers
prompts/    extraction prompt (v9a) and helper prompts
config/     settings, weights, role → O*NET map
sql/        Postgres schema and dashboard views
docs/       data model, guides, sprint reports (docs/sprints/)
data/       gold sets and evaluation (raw postings are not in git)
reports/    evaluation and taxonomy reports
tests/      unit tests
old/        Sprint 1–4 v1 code, reports and study pages, kept for history
```

---

## Transparency: methods and AI use

- **Models:** extraction and naming use Claude Sonnet 5.5 through the professor's approved API key. Every call is cached and its cost logged.
- **Labels:** the held-out extraction set and the initiative gold set were labelled by LLMs (GPT and Claude), not by humans. On the held-out extraction set, agreement between the two labellers was 0.77 strict / 0.84 lenient F1. Reviews that were AI-assisted are marked as such in the log.
- **Limitations:** data is historical (postings from 2024), samples per role are small, Legal is the weakest sector, and about a quarter of topics are flagged as mixed. The first initiative → skills test showed that generic O\*NET tasks aren't enough (skill nDCG@10 = 0.05); integrating task-team data is the next step.

---

## Data and licences

- **Postings:** [Kaggle LinkedIn Job Postings 2023–24](https://www.kaggle.com/datasets/arshkon/linkedin-job-postings). Raw text is never committed; evidence quotes are masked for contacts and company names.
- **O\*NET 31.0:** CC BY 4.0 · **ESCO v1.2:** European Commission.
- **Lightcast:** used internally for coverage checks only; no Lightcast labels are published.

---

## Team

Section B (skills): **Dhanush Manoharan** · **Priyanka** · **Lochan**
Built with Claude Code.
