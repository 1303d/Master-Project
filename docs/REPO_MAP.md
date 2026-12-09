# Repository map

Branches, tags, folders and the sprint history. (Moved here from the README on 2026-12-09.)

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

## Folders

```
app/        API (FastAPI)
ui/         Rolesmith UI (plain HTML, CSS, JS); read ui/UI_FIXES_GUIDE.md before changing it
src/        pipeline code (extraction, linking, clustering, taxonomy)
scripts/    runnable steps, batch drivers, demo and test scripts
prompts/    extraction prompt (v9a) and helper prompts
config/     settings, weights, role → O*NET map
sql/        Postgres schema
docs/       runbook, data model, guides, sprint reports (docs/sprints/)
data/       gold sets and evaluation (raw postings are not in git)
reports/    evaluation, taxonomy and integration reports
tests/      tests
old/        Sprint 1–4 v1 code, reports and study pages, kept for history
```

## Project journey

| Sprint | Focus | Highlights |
|---|---|---|
| [1](sprints/sprint-1/) | Data and contract | Corpus, schema, reference tables (O\*NET, ESCO) |
| [2](sprints/sprint-2/) | Extraction | Prompt design, gold set, caching and cost tracking |
| [3](sprints/sprint-3/) | Representation and clustering | Embeddings, HDBSCAN, stability analysis |
| [4](sprints/sprint-4/) | Labelling and hierarchy | Topic naming, hierarchy, evaluation against references |
| [Rebase](sprints/rebase/) | 3-sector rebuild | v9a + Sonnet, 2,000 postings, entity resolution, tool layer, skill graph |

Each sprint is also a [GitHub Release](https://github.com/1303d/Master-Project/releases), so you can browse the repo
exactly as it was at the end of that sprint.

## Historical docs

- [for_priyanka.md](for_priyanka.md): Supabase access and dashboard views from before the move to Azure Postgres.
  Historical; the hosted demo no longer uses Supabase.
- [supabase_load.md](supabase_load.md): the Supabase load (2026-12-07). Historical for the same reason.
