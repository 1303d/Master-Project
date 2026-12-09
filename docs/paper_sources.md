# Paper sources: quoted lines from internal notes

The paper (`paper/main.tex`) cites a few facts from internal working notes that are not in the public
snapshot. This file quotes each cited line, so every `% src:` comment points to a public file.
Each quote names its original file and line. The files are as of commit `58f7207` (branch `paper`) unless
another commit is given. Quotes are verbatim, except where `[...]` marks text cut that the paper does not use.

## S1 — course length
- Original: `CLAUDE.md:12`
> Northeastern "Taxonomy of Work" capstone (15 weeks, 7 sprints).

## S2 — the guiding principle
- Original: `docs/HANDOFF_2026-12-05.md:49`
> - Stability over scores (the professor's priority). Rules are fixed before a run; no tuning on test sets; bars do not move.

## S3 — corpus cleaning counts
- Original: `docs/HANDOFF.md:654`
> - Postings 123,849 · duplicates 16,320 · missing 7 · short 636 · usable 106,909.

## S4 — the evaluation set
- Original: `docs/HANDOFF.md:169-170`
> Eval set = 180 postings: 150 dev (50/sector, unlabelled, for prompt diffs) + 30 surprise (10/sector, labelled by
> Dhanush, one final run only, never for tuning). Old gold: dev split only, never the test split.

## S5 — cache and masking rules
- Original: `CLAUDE.md:35`, `CLAUDE.md:97`, `CLAUDE.md:113-114`, `CLAUDE.md:117`
> `cache/` [...] API/LLM response cache per provider (gitignored); keys = model + prompt + text — never change the formula

> Cache every API/LLM call to disk.

> - Two contact maskers: `old/src/make_gold_postings.py` (US phones only, gold set) and `gold_tool.hide_contacts`
>   (broader, also masks some dates; used for the sample and Greenhouse). Do not change either: caches key on text.

> - Raw postings contain recruiter emails/phones (personal data) — mask before sharing.

## S6 — task over-counting
- Original: `docs/HANDOFF_2026-12-05.md:28`
> 1. **Completeness diagnosis** (`scripts/diagnose_completeness.py`): 18/20 postings were counter over-counts; rule passed

## S7 — skill-list stability numbers
- Original: `docs/HANDOFF_2026-12-05.md:216-217`
> | **0.851** | `skill_level_results.json` level (a); = the live API 1.1.x (checked pair by pair, all 400 Needed lists equal) | 200 dev | Needed ∪ Common, with the company-standard skills moved out of both (v1.1.0 precedence) | now | **yes: overall skill-list Jaccard** |
>
> | **0.607** | `serving_checks.json` `needed_only_mean_jaccard` (also = the API today) | 176 dev (with a Needed list) | Needed only (task-linked skills) | duty-rule-v1; unchanged by 1.1.x | **yes: task-linked, dev** |

## S8 — what the screens show
- Original: `docs/HANDOFF_2026-12-05.md:55`
> - Screens show reasons and sections, never percentages. Sections are computed per request.

## S9 — releases, no live learning
- Original: `docs/HANDOFF_2026-12-05.md:56`
> - No live learning. Data ships in versioned releases (~every 2 months).

## S10 — Supabase egress
- Original: `docs/HANDOFF.md:28`
> Supabase egress went over the free quota (6.8 of 5 GB this cycle; it resets Dec 20). [...]

## S11 — Supabase latency
- Original: `docs/HANDOFF_2026-12-05.md:306-309`
> - **Open: load on Supabase fails the 1 s bar.** 20 users × 5 min: 0 errors, p50 1.6 s, p95 2.9 s (SQLite 0.1 / 0.86 s).
>   Cause: each app-state database step is a round trip Boston → Oregon (~0.1 s, 2-11 per request, 72-99% of the
>   request time; `reports/integration/latency_backends.json`). Serving reads are in memory and equal on both. Options:
>   fewer queries per request, a closer region. Not changed (bar kept).

## S12 — the task tuning gold
- Original: `docs/TEAMMATE_HANDOFF_task_eval_matching.md:11-13`, branch `feature/task-extraction-validation`,
  commit `a926c11`. Written by **Lochan Enugula**.
> - Reference: `data/eval/task_gold/locked/task_gold_eval25_reference_v1.xlsx` — **human-authored task lists with
>   AI-assisted revisions approved in bulk** (owner-confirmed; individual authors not recorded; not an independent
>   row-by-row review; single annotation pass → no agreement ceiling). 305 tasks, E09 zero-task, 14 unsure rows.
