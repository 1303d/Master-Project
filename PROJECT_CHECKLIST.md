# Section B project checklist (open items)

Keep this file in the repo root. Update the status column whenever an item changes; never delete a row, mark it
done with the date and commit. Last full review: 2026-11-06.

Status: OPEN, IN PROGRESS, BLOCKED, DONE (date)

## A. Sprint 4 deliverable (due now)

| # | Item | Why it matters | Owner | Status |
|---|---|---|---|---|
| A1 | Topic names for all 374 (GPT-OSS 120B, one model) | Leaves need names | Claude Code | DONE (2026-11-05) |
| A2 | Names for cut B's L4 (8) and L3 (25) groups | Top levels need names for review | Claude Code | DONE (2026-11-05) |
| A3 | Team review: flagged topics, 30 disagreements, random 30 (10 shared), top two levels, 30 misfits | Brief: "reject vague or mixed topics", "review the hierarchy by hand" | Dhanush (AI-assisted) | DONE (2026-11-06): decisions in final_review_decisions.csv and mixed_topics_final_decisions.csv; human agreement not measured |
| A4 | Apply review decisions (renames, remove not_a_skill, note mixed, move misfits) by script | Final taxonomy | Claude Code | DONE (2026-11-06): src/apply_review.py; reports/sprint4_review/apply_report.md |
| A5 | **Skill library as a cross-sector branch** (196 library skills, 39 transversal topics): decide where it sits in the hierarchy and add it | The Sprint 3 deck promised it; otherwise generic skills are missing from the taxonomy | Team + Claude Code | DONE (2026-11-06): 37 transversal topics = 9th top-level branch "Cross-sector Skills" (Dhanush's choice); 908 library links to domain topics kept |
| A6 | Evaluation vs ESCO: coverage, purity (minus baseline) and nearest-neighbour agreement, per level | The brief names all three; only purity is done | Claude Code | DONE (2026-11-06): per level in apply_report.md section 5 |
| A7 | Document over- and under-merges found in the review | Brief requirement | Team | IN PROGRESS (2026-11-06): candidate list in apply_report.md open item 8; team to write up |
| A8 | Misfit check: skills closer to another topic, or least similar to their own | Wrong members would show up in answers | Claude Code | DONE (2026-11-05): 590 of 7,808 closer to another topic; top 30 reviewed |
| A9 | Load final tables to Supabase with `taxonomy_version` (topics with name, description, size, centroid; memberships with strength; hierarchy) | Data contract; Section A must be able to compare topics | Claude Code | DONE (2026-11-06): taxonomy_version 'sprint4_v1', 5 new tables; old tables unchanged |
| A10 | Sprint 4 report: methods, k-means optimal K (200–350 stable, 250 chosen), HDBSCAN leaves, cut B rule (size target set beforehand; purity check added later), stability (L4 lowest), 39 excluded topics, naming model change, review results, limits | The deliverable | Dhanush | OPEN |
| A11 | Push the commits to the shared repo after the review | Teammates can't see unpushed work | Dhanush | OPEN |

## B. Extraction and gold set

| # | Item | Why it matters | Owner | Status |
|---|---|---|---|---|
| B1 | Confirm keys rotated, Drive sync off, `.env` removed from Drive | Keys were exposed | Dhanush | CHECK |
| B2 | Batch model: Google Cloud student credits check; professor email (Haiku, or Mistral pay-as-you-go) | 1,567 of 2,000 v8 postings not extracted | Dhanush | OPEN |
| B3 | When a model is approved: run all 2,000 on that one model (no mixing with the 433 Mistral postings) | Consistent taxonomy | Claude Code | BLOCKED (B2) |
| B4 | Duplicate postings in the batch: mark one canonical posting per group for counting | Inflated counts and co-occurrence | Claude Code | OPEN |
| B5 | Adopt rules A–G in `LABELING_RULES.md` (generic-laws middle ground, experience-phrase rule, spelling rule, teamwork/analytical tie-break); remove PROPOSED, date it | Objection window closed 2026-11-04 | Dhanush | CHECK |
| B6 | Lochan's agreement labels (#44, #47); calibration chat; round 2 on fresh postings | Human agreement is the real ceiling; fresh postings also test two-run agreement and the 2-of-3 vote | Team | OPEN |
| B7 | 18 open gold items (`still_open_after_v4.csv`) | Gold v4 is still proposed | Team | OPEN |
| B8 | 30-item type check (skill / knowledge / tool) | Types are unverified | Dhanush | OPEN |
| B9 | Final test evaluation: one human audit of the test gold (posting text only, frozen rules), then score the final model once | Every score so far is on dev | Team | OPEN (after B5) |
| B10 | One ESCO version everywhere: re-run `link_reference.py` on Lochan's v1.2.1, update Rule E | 106 linked skills currently unscorable | Claude Code | OPEN (Sprint 5) |
| B11 | Trait filter on the skill library ("attention to detail" is in it) | Contradicts Rule E | Claude Code | OPEN |

## C. Sprint 5 and the course rubric

| # | Item | Why it matters | Owner | Status |
|---|---|---|---|---|
| C1 | **Section A: shared posting IDs and the same postings** | Task–skill mapping fails without a shared join key | Dhanush | OPEN, URGENT |
| C2 | Re-run the pipeline on the v8 extraction; compare v3 vs v8 taxonomies on the same postings | Shows the extraction improvement | Claude Code | BLOCKED (B3) |
| C3 | Embed name plus description (the "names fool the model" fix) | Fewer misplaced skills | Claude Code | OPEN (Sprint 5) |
| C4 | Token counts per sprint (`token_calls.csv`, `token_usage.csv`) | Brief requirement | Claude Code | IN PROGRESS (token_calls.csv committed; Sprint 4 review calls logged 2026-11-06) |
| C5 | Log of Claude Code prompts and decisions per sprint | 15 rubric points for Claude Code use | Dhanush | OPEN |
| C6 | Report provenance honestly: gold corrections proposed by Claude and GPT, approved by Dhanush; Sonnet names replaced; model choices made by rules fixed in advance; test half scored once in Sprint 2 and once by an automated test | Credibility | Dhanush | OPEN |

## D. Decisions made during the review (2026-11-06)

| # | Item | Status |
|---|---|---|
| D1 | Hierarchy leaf set 335 -> 330 (removed T0328, T0299, T0301, T0172, T0026, T0313 pending check; reinstated T0293) | DONE (2026-11-06): T0313 removed (no IT subgroup) |
| D2 | T0282 renamed "Management System Standards"; ISO 10993 and ISO 11783 moved out as candidates | DONE (2026-11-06) |
| D3 | T0070 rename to "Construction, Safety and Environmental Regulations" (after full-member check) | DONE (2026-11-06): supported by 8/32 environmental members |
| D4 | Member status table: nothing deleted; statuses for Sprint 5 | DONE (2026-11-06): 3,859 rows, also in Supabase |
| D5 | 22 look-alike clusters: member review and acronym expansion | OPEN (Sprint 5) |
| D6 | Possible new topics seen in the review: IBM enterprise programming (AS400, RPG, REXX), Java (JPA, EJB), game development, prior authorization, software-development process | OPEN (Sprint 5) |

## E. Task taxonomy, integration and serving (added 2026-12-05; see docs/HANDOFF_2026-12-05.md)

| # | Item | Why it matters | Owner | Status |
|---|---|---|---|---|
| E1 | **Workhuman demo, Friday 2026-12-11** | Demo date | Team | OPEN |
| E2 | Duty → IWA check: rule **duty-rule-v1** (R1, cosine-weighted IWA vote over 10 nearest tasks; frozen on dev 0.58) | Test (once): top-1 **0.55 < 0.70 → FAIL, stays xfail**; top-3 0.74 (no bar). R0 on test, reporting only: top-1 0.43, top-3 0.70 (reports/integration/duty_rule_test.json, duty_r0_test.json); /tasks/match switched | Claude Code | DONE 2026-12-05 (bar not met) |
| E3 | Write-side plan `docs/write_side_plan.md`: drafts, statuses, intro requests, sample recognition and engagement data, privacy rules (plan only) | Demo needs the write side; open questions Q1-Q10 need answers | Claude Code | DONE 2026-12-05 (plan) |
| E4 | Supabase: restore the paused project ("tenant/user not found"), then load serving tables; implement `SupabaseRepository` | SQLite is demo-only | Dhanush + Claude Code | BLOCKED (project paused) |
| E5 | Task test set E14–E25: relabel under R1–R20, then the one-time test run | Every task score so far is dev | Team | OPEN |
| E6 | Team confirms the 0.25 "also common" cut-off (skills and task groups) | Provisional value | Team | OPEN |
| E7 | Pop the `C:\master` stash "pre-integration 2026-12-05" | Main still uses the old secrets path | Dhanush | OPEN |
| E8 | Task-linked (needed-for-tasks) Jaccard: **0.607** dev (176 pairs), **0.534** test (85 pairs); overall skill-list Jaccard 0.851 (API 1.1.x). The old 0.4959 / 0.8161 are obsolete (before duty-rule-v1). Table: handoff section 11. Reported only, no bar | Honest task → skill stability number | Team | NOTE |
| E9 | Untracked folder `Group-2 task team progres/` in `C:\master`: decide what it is and where it goes | Not in git | Dhanush | OPEN |
| E10 | **Open decision (team + professor):** does the 0.70 duty bar apply to top-1 or to top-3? Depends on how the screen shows duty matches (one IWA group, or a short list to pick from). Bar not moved until decided | Test top-1 0.55 fails, top-3 0.74 would pass | Team + professor | OPEN |
| E11 | Post-demo: store per-run IWA assignments (the bge-only and MiniLM-only swap rankings in `scripts/task_taxonomy_full_v1.py`, step 8a; computed today, not saved) so rule R2 becomes possible. **No paid calls:** both runs are local embeddings | R2 skipped (no stored runs) | Claude Code | LATER (after 2026-12-11) |
| E12 | Write side MUST items for the demo built (drafts, transitions, sample recognition/candidates, intro + simulated consent, sample engagement, privacy tests); 10 open questions Q1-Q10 in `docs/write_side_plan.md` section 12 go to the team and Workhuman; code uses restrictive defaults marked `TODO(privacy-Qn)` | Demo 2026-12-11 | Claude Code / Team | BUILT 2026-12-05; questions OPEN |
| E13 | Backend ready for the React frontend: API contract v1.0.0 frozen (`docs/api/openapi_v1.json` + drift test), guide `docs/frontend_api_guide.md`, CORS from env, `scripts/run_demo.ps1` / `reset_demo.ps1`, demo story test (repeatable), migrations 0001-0004 frozen | Priyanka builds the frontend without Dhanush | Claude Code -> Priyanka | DONE 2026-12-05 |
| E14b | Frontend gaps (guide section 7). Closed in v1.1.0: reason text, company standard, sessions across restarts (with `run_demo.ps1`). Still open: consent simulated by admin, no intro after Posted, TA history minimal, open privacy questions Q1-Q10 | Demo story limits | Team | PARTLY DONE 2026-12-05 (3 gaps + Q1-Q10 left) |
| E15 | Task group -> skill map **stability** (plan `reports/integration/map_eval_plan.md`, committed first): 20 x 80% subsamples, median top-5 Jaccard role-level **0.7292**, cross-role **0.7375**, combined role page 0.725 (bar 0.70: **pass, narrow**; a quarter of units below 0.44 / 0.55). `reports/integration/map_stability.json`. Secondary (no bar): groups actually displayed (share >= 0.25, 66 of 343) median **0.6846**; 2 of the 10 least stable are displayed (compliance: Develop organizational policies; cloud/devops: Design computer systems) (`map_followups.json`) | The map is shown on the role page | Claude Code | DONE 2026-12-05 |
| E16 | Task group -> skill map **correctness**: label `reports/integration/map_label_sheet.csv` (135 rows since 2026-12-06: +30 real links at ranks 3-5, +5 decoys; 1 relevant / 0 not; do NOT open `map_label_key.csv`), then `python scripts/score_map_labels.py`. Bars: role-level precision >= 0.80; cross-role no bar; decoy relevant rate <= 0.20 (else void); top-3 rule (plan 2b): precision at ranks 4-5 < 0.70 -> next release shows the top 3 skills only | Is the map right, not only stable | Dhanush (labels) | WAITING for labels |
| E17 | Next release: a **reviewed IWA override list** for out-of-domain mappings (word-sense errors such as pipelines -> plumbing, containers -> watercraft, client -> patients). Found by the O*NET occupation hierarchy: 39 role x IWA pairs, 18 IWAs, 65 task mentions (0.3%), none displayed (`reports/integration/iwa_out_of_domain.csv`). Not fixed now; human review first (some may be correct, e.g. support for medical devices) | IWA mapping quality | Team | OPEN (next release) |
| E18 | Demo roles for 2026-12-11: use **systems / network admin** (181 postings, displayed-group stability 0.82) and **paralegal / legal assistant** (207, 0.78); optional third **data scientist** (127, 0.73, only 3 displayed groups). Avoid contracts (9 postings, 3 title misses), compliance (0.35), security (0.43, SOC Analyst title miss); careful with cloud/devops (0.60) (`map_followups.json`, demo_roles) | Show the most stable pages | Team | DONE 2026-12-05: seed, demo transcript and guide walk-through use the three demo roles; no sample person or requisition uses contracts, compliance or security (only `GET /roles` lists all 13) |
| E19 | Post-demo: **rank stability of shown skills**. Only 55% of "Needed" skills stay in the top 5 in >= 80% of the 20 resamples (median by rank: rank 1 0.95, rank 4 0.65, rank 5 0.60; `map_stability.json`, skill_stays_in_top5). For the next release, **decide the rule in advance** (for example: show a skill only if it stays in >= 80% of resamples), commit it, then test it **fresh** (new seeds / new data), not on these results. Not implemented now | Stable skill lists on screen | Team | OPEN (next release) |
| E20 | API **v1.1.0** (additive): `reason` on every role-page task group, suggested skill and draft item (fixed templates `app/reasons.py`, no numbers; client text kept as `user_note`); company standard list per org (migration 0005, frozen; `config/company_standards.yaml`, 5 ESCO-mapped communication skills; `GET /org/standards`, admin-only `PUT`; auto-added to new drafts, cannot be removed, edits apply to new drafts only; **precedence: company standard wins**); session secret created once by `run_demo.ps1` (restart test); spec re-exported, transcript regenerated, guide updated | Frontend shows reasons and the company standard section | Claude Code -> Priyanka | DONE 2026-12-05 |
| E21 | API **v1.1.1**: draft items take `user_note` (input `reason` = deprecated alias, marked in the spec; both forms tested); reason sentences without section-name prefixes, task groups in typographic quotes; `pytest.ini` testpaths = tests (root run = handoff command); demo runbook `docs/demo_runbook.md` (start/reset/stop, click path for the 3 demo roles, fixes, honest lines, /docs fallback) | Teammates run the demo without Dhanush | Claude Code -> Team | DONE 2026-12-05 |
| E22 | **Docker demo** (branch `docker-demo`, PR #2 into feature/integration, NOT merged; tag `demo-2026-12-11` = `bfd08c5`): built on Priyanka's PR #1; offline API image, compose (state volume, read-only serving DB, env-only secret/CORS); runbook Docker-first, `run_demo.ps1` fallback; `serving_v1.sqlite` must be in the team Drive folder `taxonomy-share/demo-2026-12-11/` (runbook step 0.2) | Demo on any machine | Priyanka reviews `docs/docker_changes_for_priyanka.md`; Dhanush uploads the DB | OPEN (review + upload) |
| E23 | First release after the demo: **ship the winning skill level** of the skill-level experiment (plan `reports/integration/skill_level_plan.md`, results `skill_level_results.json`). Result 2026-12-06: winner **(a) individual skills** (keep). (c) ESCO level 3 was more stable (0.730 vs 0.685 displayed) but lost 21% coverage (limit 10%); (b) vendor families = no change. Re-test (c) only after the ESCO links are cleaned (B10). (b) = (a) is real: only 5 of 172 shown skills are in a vendor family (handoff section 11) | Stability vs coverage, rule fixed before results | Claude Code | DONE (decision: keep (a)) |
| E24 | Post-demo: **LLM task-skill linking pilot** (not run). Give the LLM each posting plus its already-extracted tasks and skills; it only links them, with an evidence quote and a stated/inferred label; keep stated links only. Pilot 50 postings, run twice; score against the map label sheet (bar 0.80); estimate the cost of all 2,000 before any full run | Explicit-link map is sparse (66 of 100 displayed groups have a link) | Dhanush + Claude Code | OPEN (post-demo) |
| E25 | **Empty 'Needed for your tasks' sections** (34 of 100 displayed task groups; the demo click path ticked two). Fixed 2026-12-06 in API **1.1.2** (additive): `needed_for_tasks_empty` gives a fixed sentence per chosen group with no linked skill (no numbers; tests for no-numbers and repeat requests); guide section 4 rules 9-10 (show the sentence in place of the list, no '0 skills'; all displayed groups in API order, nothing re-sorted or cut); click path ticks only groups with linked skills on all three demo roles, sysadmin group 2 previewed once (runbook, demo-flow test) | The demo showed empty sections without a word | Claude Code | DONE (1.1.2) |
| E26 | Post-demo: **ship the winning link-score variant** of the shrinkage experiment (plan `reports/integration/shrinkage_plan.md`, results `shrinkage_results.json`) in the first release after the demo, **only after label-sheet precision is in (E16)**. Result 2026-12-06: winner **(a) lift (keep)**; hyper-lift and EB05 lost 44-47% of linked displayed groups and were less stable on displayed groups (both scores already conservative + the 90% bootstrap rule = uncertainty counted twice) | Stable, correct task -> skill links | Claude Code + Dhanush | DONE (decision: keep (a)) |
| E27 | Post-demo: **shrinkage variant without the bootstrap rule**: hyper-lift and EB05 with 'score > 1' and support >= 5 only (no 90% bootstrap rule; the score itself carries the uncertainty). Same metrics, resamples and decision rule as E26. **Write the plan down and commit it before running** (`reports/integration/shrinkage_nobootstrap_plan.md`) | E26 counted the uncertainty twice | Claude Code | OPEN (post-demo; plan first) |
| E28 | **Supabase as the app database** (DB_BACKEND supabase default, sqlite fallback; backup, drop old Section B data, load, RLS, reset --confirm-shared, re-runs, README "Run and test the demo"). Approved 2026-12-06 | Shared team demo data | Claude Code | DONE 2026-12-07 (handoff section 15, `docs/supabase_load.md`). Open: load p95 2.9 s on Supabase vs the 1 s bar (network round trips) |
| E29 | **Out-of-scope titles and role picker** (API 1.2.0 `covered`/`reason`, cut-off 0.7953 chosen on existing data; UI picks never automatic) and `GET /requisitions` in one query | Hard-case suite: forced roles for Chef/Nurse; 9.4 s list under load | Claude Code | DONE 2026-12-06 (branch ui-integration, PR #3) |
