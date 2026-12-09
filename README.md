# Rolesmith

**Forge roles from work people actually do.**

Define a role from real job postings, then look inside the company: recognition shows who already does that work.

**Live demo:** <https://rolesmith-app.netlify.app>

![Rolesmith demo: sign in, search a title and pick the role family, tick task groups, look inside, HR review with the offer, post internally](docs/media/rolesmith-demo.gif)

> A Northeastern University graduate capstone (IE 7945 Taxonomy of Work, Section B), developed with Workhuman as
> industry partner. Not a Workhuman product. The company and people shown are fictional (Northbeam Systems).

---

## What it does

- **Roles from real postings.** Type a job title and pick the role family. Rolesmith shows the O\*NET task groups
  found in real postings for that role, and the skills each task group needs.
- **Reasons, not scores.** Every suggestion says why it is there. No percentages are shown.
- **Look inside.** Recognition shows who in the company already does the work. Only employees who opt in are named;
  the others are only counted.
- **HR review and posting.** HR reviews the role, sets the offer, and approves it or asks for changes. HR then posts the
  role internally or externally.

---

## How it works

```mermaid
flowchart LR
    A[2,000 job postings] --> B[Skill and task extraction<br/>Claude Sonnet 5.5]
    B --> C[O*NET task groups]
    C --> D[Task–skill map]
    D --> E[API<br/>FastAPI]
    E <--> F[(Azure Database<br/>for PostgreSQL)]
    E --> G[UI on Netlify]
```

1. An LLM reads each posting once. It lists the skills (with an exact evidence quote) and the tasks.
2. Tasks are grouped under O\*NET work activities. Skills are linked to the task groups they support.
3. The API serves these results; the app data (roles, reviews, status) lives in Azure Database for PostgreSQL.
4. Supabase was the first database. It was replaced by Azure Postgres after the project exceeded Supabase's
   free-tier egress limit. Supabase is kept for sign-in later.

---

## Results

| | |
|---|---|
| Corpus | **2,000 postings** in 3 sectors (AI/Data, IT, Legal)[^corpus] |
| Unique skills | **10,954**[^skills] |
| Skill extraction F1 | **0.80 strict / 0.85 lenient** on 30 held-out postings, scored against LLM-made labels[^f1] |
| Task extraction, run-to-run agreement | **0.96**[^task] |
| Role page stability | **0.87**[^role] |
| Title match | **0.91**[^title] |
| Live load test | **p95 359 ms**, 0 errors[^load] |
| Total pipeline spend | **about $38.50**[^spend] |

Every model, prompt and threshold was chosen by a rule written down before the comparison was run. The decision log
is [data/eval/LOG.md](data/eval/LOG.md).

[^corpus]: `data/eval/LOG.md` (corpus line: IT 667, Legal 667, AI/Data 666).
[^skills]: `data/eval/LOG.md` (entity resolution: 39,821 mentions, 10,954 unique skills).
[^f1]: `reports/eval180/surprise_score_*__gold_gpt.md`; `data/eval/LOG.md`. Prompt v9a, Claude Sonnet 5.5, scored once.
[^task]: `reports/task_extraction_v3/full2000/summary.md`, section 6 (strict F1 0.9586 on 100 postings).
[^role]: `reports/task_taxonomy/tasks_v1_groups/metrics.json` (median top-10 task-group overlap per role, 0.8702).
[^title]: `reports/integration/serving_checks.json` (0.9077 on 65 titles; bar 0.90).
[^load]: `reports/integration/azure_live_checks.json` (20 users for 5 minutes, 35,140 requests; server p95 261 ms).
[^spend]: `data/eval/SPEND.md` and `data/eval/spend_ledger_key2.csv`.

---

## Honest limitations

- **The task–skill links are the weakest layer.** Their stability is 0.725 overall and 0.68 on the task groups the
  UI shows (bar 0.70). Some task groups may be linked to the wrong skills.
- **Matching a typed duty to a task group fails its bar:** top-1 0.55 against 0.70. The UI does not use it.
- **Legal is the weakest sector** for skill extraction.
- **People, recognition and consent are fictional sample data.**
- **Applications, mail and the "Open to internal moves" switch are kept in the browser only.**
- **The postings are from 2023–24.**
- **The hosted demo is a shared workspace.** Every visitor sees what others create, and the data resets every night
  (08:00 UTC). Do not type real personal data.

---

## Tech stack

Python · FastAPI · PostgreSQL 19 on Azure · Docker · Azure Container Apps · Netlify · plain HTML, CSS and JavaScript ·
Claude Sonnet 5.5

---

## Team

Dhanush Manoharan · Priyanka Raj Rajendran · Lochan Enugula. Built with Claude Code.

## Data and licences

- **Job postings:** "LinkedIn Job Postings (2023 - 2024)" by Arsh Koneru (Kaggle user `arshkon`),
  <https://www.kaggle.com/datasets/arshkon/linkedin-job-postings>, licensed under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (as listed in the dataset's Kaggle metadata).
  We changed it: cleaned, sampled 2,000 postings, and extracted skills and tasks. Any derived dataset we publish
  uses the same licence, CC BY-SA 4.0. Raw text is never committed; evidence quotes are masked for contacts and
  company names.
- **O\*NET 31.0:** this project uses information from the O\*NET 31.0 Database by the U.S. Department of Labor,
  Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license. O\*NET® is a trademark of
  USDOL/ETA. The project changed the information; USDOL/ETA has not approved, endorsed or tested these changes. See
  [docs/onet_attribution.md](docs/onet_attribution.md).
- **ESCO v1.2:** European Commission, CC BY 4.0.
- **Lightcast:** used internally for coverage checks only; no Lightcast labels are published.

---

## More

- [docs/RUNNING.md](docs/RUNNING.md): run and test the demo (hosted, or local on SQLite).
- [docs/REPO_MAP.md](docs/REPO_MAP.md): branches, tags, folders and the sprint history.
- [docs/demo_runbook.md](docs/demo_runbook.md): the demo script and the hosted setup (section 6).
