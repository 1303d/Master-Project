# CLAUDE.md — Skill Taxonomy (Section B)

> **Layout (2026-11-18):** top level = current pipeline (see README.md); Sprint 1–4 v1 code, prompts and reports are in `old/` (same structure).
> **Detailed working state, history and next steps live in [docs/HANDOFF.md](docs/HANDOFF.md).**
> Read it first when resuming. The user's personal reply-style rules are in `~/.claude/CLAUDE.md`.
> **Missing context?** If something from earlier work is unclear and not in HANDOFF.md, search the original
> session transcript (do not read it whole — it is ~3.8 MB):
> `C:\Users\dhanu\.claude\projects\C--Users-dhanu\19222a92-5266-4f39-be95-1985d7169a24.jsonl`
> (session ID `19222a92-5266-4f39-be95-1985d7169a24`). Use grep with a keyword, then read only the matches.

## Project
Northeastern "Taxonomy of Work" capstone (15 weeks, 7 sprints). Team of 3, **Section B = skill
taxonomy** (Section A builds the task taxonomy). Framework: extract atomic skill statements from job
postings → embed → cluster → label → hierarchy → (Sprint 5) map to Section A's tasks.
Reference standards for Section B: **ESCO** and **Lightcast Open Skills**.
Current phase: **Sprint 4 — Hierarchy, naming, ESCO evaluation** (Sprint 3 done and demoed; Sprint 2 report
`docs/sprints/sprint-2/sprint2_final_report.md`). Prototype demo Friday 2026-10-23, 3 pm. End goal (brief): given a business
initiative, return ranked tasks and skills with supporting postings.

## Folder structure (this folder: `C:\master`; git repo, remote `origin` on GitHub, branch `main`)
Newer parts (pipeline, Supabase, UI, tests) are in README.md ("How it works"), docs/REPO_MAP.md (folders, branches) and docs/HANDOFF.md.
| Path | Purpose |
|---|---|
| `src/download_data.py` | Downloads Kaggle `arshkon/linkedin-job-postings` via kagglehub into `data/raw/linkedin/` (no login needed) |
| `src/clean_postings.py` | Normalises text, **tags** (does not drop) duplicates/short/missing → `data/interim/postings_clean.parquet` |
| `src/make_gold_sample.py` | Picks 100 usable postings stratified by sector → `data/gold/gold_labels.csv`. Refuses to overwrite an existing file |
| `src/gold_tool.py` | Labelling helper: `show N`, `save N ...`, `status`. Masks emails/phones on display |
| `old/src/check_gold.py` (archived) | Cross-checks gold labels against posting text ("NOT IN TEXT") and lists dropped suggestions ("DROPPED") |
| `data/raw/linkedin/` | Raw Kaggle files (postings.csv 517 MB + jobs/, companies/, mappings/). Never edit |
| `data/interim/` | Cleaned, tagged postings |
| `data/gold/` | Gold set (`gold_labels.csv`), `LABELING_RULES.md`, `gold_example.xlsx` (3 worked examples; **local-only**: has posting text, not in git) |
| `data/gold/reference/` | Teammate's drafts (`teammate_gold_draft.xlsx` = v1, **local-only**: posting text + e-mails, not in git; `golden-set-priyanka.txt` = her 50 labels). Reference only |
| `docs/` | `HANDOFF.md`, data model, guides; `docs/sprints/sprint-1..4, rebase` = per-sprint README + reports (Sprint 2 plan there is outdated: USAJOBS) |
| `old/learn/` | Interactive study pages for the user (HTML). **New study pages also go here** (overrides the `learn/` default in `~/.claude/CLAUDE.md`); never recreate a top-level `learn/` |
| `cache/` | API/LLM response cache per provider (gitignored); keys = model + prompt + text — never change the formula |
| `reports/` | Quality reports, token logs, final Sprint 2 report |
| `data/processed/` | LLM outputs (`statements_*.csv`, `skill_links.csv`), gitignored, shared via Drive |

## Setup & commands (Windows; use `py`, not `python` — `python` points to a venv without pip)
```
py -m pip install -r requirements.txt
copy .env.example %USERPROFILE%\secrets\taxonomy.env   # then fill the keys (see "Secrets file" below)
py src/download_data.py         # ~160 MB download, unzips into data/raw/linkedin
py src/clean_postings.py        # writes data/interim/postings_clean.parquet
py src/make_gold_sample.py      # only if data/gold/gold_labels.csv does not exist
py src/gold_tool.py status
py src/gold_tool.py show 8
py src/gold_tool.py save 8 --by Dhanush --suggested "a; b" --gold "a; c" [--notes "..."] [--sector "Legal"]
py old/src/check_gold.py   (archived Sprint 1-2 tool)
```
Git repo (push to `main` only when asked). Python 3.11 at `C:\Users\dhanu\AppData\Local\Programs\Python\Python311`
— use that full path: since 2026-10-20 `py` resolves to a venv without pandas.

## Key decisions (and why)
- **Dataset: Kaggle `arshkon/linkedin-job-postings`** (123,849 US postings, listed 2024-03-24 → 2024-04-20).
  Chosen by the team for recency/size. Its `job_skills` column has only 35 broad categories → useless as gold.
  ⚠️ It is LinkedIn-derived: the brief bans *scraping* LinkedIn but allows published datasets. **Approved** (user,
  2026-10-07; brief p.3/p.5 names Kaggle dumps). **Final corpus decision 2026-10-07: Kaggle**, not the teammate's
  Greenhouse pilot (`taxonomy-skill-project/`, 5 mostly-tech employers); Greenhouse is now a live side feed.
  Extractor = **Qwen3.8 27B on Groq (free), prompt v3** (test strict F1 .66 / lenient .74); Claude Haiku 5.5 was
  a research benchmark only.
- **Rejected datasets:** `abigailhaddad/usajobs-scraping` (3.2M federal postings, 10.7 GB, many template/junk
  postings, federal-only) and `will4381/job-posting-classification` (skills column generated by GPT-4o-mini
  with admitted hallucinations; also LinkedIn-derived).
- **Tag, don't drop:** 16,320 duplicate descriptions, 7 missing, 636 short (<200 chars) are flagged
  (`is_duplicate`, `is_missing`, `is_short`, `is_usable`, `text_id`, `dup_count`). Embed/extract **unique** texts
  only; `dup_count` can weight skill frequency; duplicates map back for "supporting postings".
- **Gold set = 100 postings, labelled by humans** (brief requires hand labelling). 8 sectors + Mixed:
  IT 15, Health Care 15, Engineering 12, Sales+Marketing 12, Finance+Accounting 12, Management 10,
  Legal 8, Admin/HR/Customer Service 8, Mixed 8. Seed 42, 300–5000 chars, usable rows only.
  Sector = posting's **first-listed** LinkedIn job function.
- **LinkedIn function tags are noisy** (e.g. "Attorney" tagged IT; some postings have only one, wrong tag),
  so a `sector_fixed` column exists and scores should be reported by `sector_fixed`.
- **Labelling = LLM-suggested, human-corrected.** Claude suggests; the human decides. Both are saved
  (`suggested_skills`, `gold_skills`) so the report can quantify human edits. Report must say this.
  Gemini (not Claude) is the extractor being evaluated.
- **Gold set is per posting** (skills unique within a posting, repeats across postings expected). ESCO is a
  dictionary, not a gold set — it cannot measure recall.
- **Labelling rules** (`data/gold/LABELING_RULES.md`): one skill per item, posting wording, drop filler
  ("skills", "strong", "knowledge of"), no degrees / years / licenses / certifications / traits / tasks.
  Duties-section items are tasks (Section A) unless also stated as a requirement.
- **Skill vocabulary idea:** an open, growing alias sheet linked to ESCO (+ Lightcast) — *not* a fixed
  top-500 list (would bias recall and pre-empt Sprint 3–4). ESCO API test on 16 legal terms: ~7 good,
  4 no match, 5 **wrong** matches (e.g. depositions → "mineral deposits") → legal skills must be
  human-reviewed; ESCO is EU-centric and misses US legal procedures/tools.

## Conventions / user preferences
- Any UI change must follow Priyanka's guidance in ui/; read it before touching ui/.
- User is a beginner coder, AI/ML grad student; writes casually (sometimes Tanglish). Short replies,
  simple English (see `~/.claude/CLAUDE.md`). Long explanations → interactive HTML in `old/learn/` (not a top-level `learn/`).
- Before code changes: state what/why in 2–3 bullets; after: say how to verify. Verify by running.
- Follow `karpathy-guidelines` skill on coding tasks (user memory). Minimal, surgical changes.
- **Secrets (one setting, `src/env_file.py`):** real environment variables first (a hosted deploy or Docker sets
  them); then the file `%USERPROFILE%\secrets	axonomy.env` (override the path with env var `TAXONOMY_ENV_FILE`),
  which only fills unset variables. A file inside a git repo folder (C:\master, the worktrees) is **never read**:
  `env_file` ignores it (test: `tests/test_env_file.py`). Every script loads keys through `env_file.load()`. Never
  commit, print or log secrets. Cache every API/LLM call to disk.
- When labelling with the user: show the **full** posting text, bold suggested skills, list what is
  not labelled and why, then save with `gold_tool.py` (normalise filler words, tell the user what changed).

## Known issues / gotchas
- `python` on PATH is a venv without pip → always use `py`.
- In PowerShell a quoted exe path needs `&`: `& "C:\...\Python311\python.exe" app\server.py`.
- `cat > file` with no input hangs the Bash tool (happened once) — use heredocs.
- `make_gold_sample.py` raises if `gold_labels.csv` exists (protects labels).
- `check_gold.py` word matching is noisy (e.g. "organization" vs "organized" flagged).
- Teammate's gold drafts (v1/v2) contain 9 duplicate posting_ids, ~10 wrong sectors, and ~44/50 of
  her "final" labels are unchanged Claude drafts.
- No Lightcast API access. Hand-copied Lightcast reference libraries (AI/Data, IT, Legal; 2026-11) are in
  `sprint-5/*.xlsx` (gitignored; selected sub-categories, hand-copied). Since 2026-11-18 (Dhanush) `src/link_reference.py
  --lightcast` reads their `skill_name` column only, as a third reference; never their decision columns, and
  Lightcast names stay out of public outputs. ESCO v1.2 + O\*NET 31.0 remain the reference for skill vs trait.
- Two contact maskers: `old/src/make_gold_postings.py` (US phones only, gold set) and `gold_tool.hide_contacts`
  (broader, also masks some dates; used for the sample and Greenhouse). Do not change either: caches key on text.
- Two project folders exist: this one and an older `C:\Master's Project` (space) with an ETL for a
  **2026-only** corpus and a note that free Lightcast access is nonprofit-only/capped. See HANDOFF.
- Raw postings contain recruiter emails/phones (personal data) — mask before sharing.
- **Local-only files (posting text; removed from git AND history 2026-11-18):** `data/gold/gold_example.xlsx`,
  `data/gold/reference/teammate_gold_draft.xlsx`, the 6 `old/reports/noise_review/` review sheets (noise_review_*,
  Priyanka_reviewed, reviewed_lochan). Ignored in `.gitignore`; never commit them. Copies: `%USERPROFILE%	axonomy_backupposting_text_files`.

<!-- claude-reflect: learned rules (saved from the band; edit freely) -->
## Learned rules
- Classify extracted skills strictly according to ESCO and O*NET definitions, not as traits, and treat them as the grounding rule book.
- The professor approved his Anthropic API key for pipeline work on 2026-11-15 (Haiku/Sonnet/Opus 5.5; model picked by the eval180 step 4). Key only in the secrets file; never print, log or commit it. Eval spend stop: $25 cumulative (`data/eval/SPEND.md`).
- Never score partial benchmark results against a baseline; wait until all postings finish, then score once.
<!-- end claude-reflect -->
