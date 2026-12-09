# HANDOFF — Section B Skill Taxonomy

## ▶ Source of truth: `main` (2026-12-08)

`ui-integration-v2` was merged into `main` (PR #7, merge commit `3aaad97`; PR #6 workflow too). PRs #2-#4 closed
("Merged into main via #7"); #1 shows merged (its commits were inside #7); #5 (auth) targets `main`, post-demo. Tags:
`demo-2026-12-11` kept, `fallback-v1` = head of `ui-integration`. CODEOWNERS: `ui/` Priyanka, the rest 1303d.
Branch and tag map: docs/REPO_MAP.md. No branch deleted yet.

## ▶ Hosted demo on Azure (2026-12-08)

The hosted demo database is **Azure Database for PostgreSQL** (`taxonomy-demo-pg`, B1MS, 32 GB, Canada Central,
Postgres 19), not Supabase: Supabase's free-tier egress limit (5 GB a month) was exceeded. Supabase is untouched and
kept for Auth later. Code: `DB_BACKEND=postgres` + `DATABASE_URL` (same code paths as `supabase`; refuses Supabase
hosts; cached-per-release startup kept). API: Azure Container Apps `taxonomy-demo-api` (express environment
`taxonomy-demo-env`, min 1 / max 1 replica until Dec 11, then min 0), image in the private registry
`taxonomydemo53a156` (Standard, student free list). UI: Netlify production deploy of `main` with `/api/*`
proxied to the API (`netlify.toml`). All in `taxonomy-demo-rg`, tag `project=taxonomy-demo`, subscription Azure for
Students only. Live URLs, commands, Netlify settings, costs and the Dec 12 scale-down: docs/demo_runbook.md section 6.
- API: https://taxonomy-demo-api.proudstone-7c663bff.canadacentral.azurecontainerapps.io (access code required;
  `/health` open). UI: https://rolesmith-app.netlify.app (access code OFF until after the demo: ACCESS_CODE_REQUIRED=false, rate limits per minute: 600 requests and 60 writes per browser, 5,000 per IP; image main-e23a8e9; Dec 12: back on, runbook section 6); visitors get the link `/#access=<code>` (code shared privately, never written down; runbook section 6). 2026-12-08 live through the link: UI e2e 16/16, UI and API hard cases = baseline, pages 0.5-1.1 s, demo data reset.
- Secrets (values only in `%USERPROFILE%\secrets	axonomy.env`): `DATABASE_URL` (admin), `DATABASE_URL_API` (API user
  `taxapi`), `AZURE_PG_*`, `AZURE_APP_SESSION_SECRET`, `ACCESS_CODE`, `RESET_TOKEN`, `ACR_PULL_TOKEN`.
- Fallback: local Docker on SQLite. Freeze rule: not green by Dec 10, 12:00 → the demo runs locally on SQLite.

## ⚠ For the deploy session (2026-12-07): Supabase egress

Supabase egress went over the free quota (6.8 of 5 GB this cycle; it resets Dec 20). Until the team says otherwise:
- **The Azure API must use the cached-per-release startup** (`app/repository.py` `cached_supabase_repository`, the
  default on `DB_BACKEND=supabase` since this fix). Ship `serving_v1.sqlite` with the image or a mounted volume
  (`SERVING_DB`). At start the API reads only the one-row `serving.release` (a few KB) and stops with a clear error on
  a checksum mismatch. **Never set `SERVING_FULL_LOAD=1` on Azure**: it downloads ~97 MB at every start, and Azure
  restarts containers often.
- **Never run test suites, e2e, hard cases, load tests, backups or `load_supabase.py --verify` against Supabase from
  Azure** (or from anywhere, without the team's OK). They need `--allow-supabase-egress` now; do not add it in CI or
  start scripts.
- Health probes: use a path that does not touch the app state (for example `/roles`; on `auth-approval`, `/health`).
Details: docs/demo_runbook.md, "Supabase egress".

## ▶ RESUME HERE (2026-11-18, late) — Sprint 3–4 CLOSED; next = skill relationships (decisions open)
**Privacy cleanup (2026-11-18):** 8 files with raw posting text are now **local-only** (untracked, in `.gitignore`,
and removed from all git history with filter-repo): `data/gold/gold_example.xlsx`,
`data/gold/reference/teammate_gold_draft.xlsx` (had 15 e-mails), and the 6 `old/reports/noise_review/` review sheets
(noise_review_*, Priyanka_reviewed, reviewed_lochan). Copies: `%USERPROFILE%\taxonomy_backup\posting_text_files\`;
pre-rewrite mirror: `%USERPROFILE%\taxonomy_backup\repo_mirror_before_rewrite.git` (never upload). Teammates must
re-clone. Mentions of these files below are history.
**Restructure done (2026-11-18):** the top level holds only the current pipeline (README.md table); Sprint 1–4 v1
code, prompts, reports, the old UI (`app/`), old SQL and old docs are in `old/` with the same structure (git mv, history
kept). Tests: `python -m pytest -q tests old/tests` → 51 passed, 1 skipped (the old-gold-split reproduction test is
archived and skipped by rule). `data/` was not moved (kept code reads `data/gold/...` paths). Direct initiative path,
test v2 and the Section A assessment are **paused until after Friday's meeting**.

**Supabase reloaded (2026-11-18):** old v1 tables/views moved (not dropped) to schema `archive_v1`; schema v2 in
`public` (9 tables, RLS on, no policies) + 5 JD-builder views — see `docs/for_priyanka.md` (Priyanka: Docker /
deployment). Repo move out of Drive planned in `docs/move_out_of_drive_plan.md` (not done).

**Sprint 3–4 is closed.** Final layout: `data/processed/sprint3_batch3s_2026-11-18/sprint4_er_final/`
(`topic_names.csv`, `hierarchy.csv`, `skill_membership.csv` with columns `tree` Concept/Tools and `cross_sector`).
Report: `reports/sprint4_3s_er_final/tools_v2_report.md`; earlier steps `reports/sprint4_3s_er_tools/tools_report.md`,
`reports/sprint34_final/comparison.md`. Every rule: `data/eval/LOG.md`.

```
Skills (10,954 after entity resolution; stable canonical_skill_id)
├── Concept hierarchy: 296 topics → Ward cut B (L2 80 / L3 25 / L4 8), AMI 0.76 / 0.75 / 0.65
├── Tools branch: 185 nodes (2,885 tools = extraction type 'tool' in > 50% of mentions)
│   ├── Vendor families (named by the vendor; 17 sub-families, e.g. Microsoft → Azure, Excel, Power BI)
│   ├── Reference categories: Lightcast sub-category → ESCO group → O*NET category (LLM-named; Lightcast labels private)
│   └── Other tools (IT 262 / AI/Data 220 / Legal 72)
└── Cross-sector flag: 231 skills (library-3s: ≥ 2 of 3 sectors, ≥ 3 postings each)
```
- Key numbers: flagged share concept topics 27.7% (82/296), overall 24.3% (117/481; buckets flagged, vendor nodes not).
  Clustering = the new base after ER (343 topics, flagged 33.5%; old base 378 / 30.2%) — the tool layer is a
  presentation layer on top of it, the clustering run is unchanged.
- Tool layer steps: LLM product_of ($0.38; 1,303 of 2,565 tools got a parent) → nodes < 3 merged (371 → 185) →
  nested families + bucket check ($0.125; 352 non-products moved to concept topics, 554 stay in Other tools).
- Known weak spots: the bucket check moved all 352 "no" skills (bge cosine ≥ 0.5 is too low a bar; some moves wrong,
  e.g. CASB → Molecular Biology); receiving topics were not renamed; some extraction "tools" are documents/actions.
- Spend ~$20.97 of $25. Supabase unchanged.
- **Next:** skill relationships — open decisions in `docs/skill_relations_plan.md` (ESCO broader → is_a?, related_to hub
  filter); LLM product_of is now done (`relations_draft/product_of_llm.csv`). Reviews pending: `canonical_er/er_check_50.xlsx`,
  176 held ER groups, `relations_draft/relations_sample_50.xlsx`. Later: `old/` restructure, Supabase reload, repo out of Drive.

## ⏸ (frozen 2026-11-18) — Sprint 3–4 FINAL: new base after entity resolution; next = skill relationships
**Final Sprint 3–4 run = the new base after entity resolution (ER).** Pointer: `data/processed/sprint3_batch3s_2026-11-18/FINAL_RUN.json`.
Rules and numbers: `data/eval/LOG.md` ("Final Sprint 3–4 iteration"); table: `reports/sprint34_final/comparison.md`.
- **ER** (`scripts/entity_resolution.py`): 11,839 → **10,954 skills** (885 merged; exact-normalised auto-merge + claude-sonnet-5-5
  "same" verdicts; version guard; short/ambiguous acronyms only with a stated meaning; groups > 5 names or any pair < 0.85
  cosine held). **176 groups (486 names) held for review**: `canonical_er/er_held_groups.csv`; 50-merge check sheet
  `canonical_er/er_check_50.xlsx` (not yet reviewed). Map: `canonical_er/entity_resolution.csv` (raw key → canonical,
  stable `canonical_skill_id` = SK + sha1[:10]). Cost $1.28.
- **New base** (`canonical_er/`, `sprint4_er/`, `reports/sprint4_3s_er/`): name + evidence bge-small, UMAP 10D, HDBSCAN
  10/1, seed 42 → 343 topics; Ward cut B; Cross-sector 257 skills. 1 of 2 reviewed renames applied (T0248; T0335 had no
  match ≥ 0.5 Jaccard).
- **Why the new base:** the pre-set winner rule (flagged ≥ 3 points below the new base AND hierarchy AMI ≥ new base − 0.02)
  picked no comparison run. A was closest (flagged 28.4%) but its hierarchy AMI 0.670 < 0.677; B missed the flagged bar.

| run | topics | noise | flagged | subsample AMI | hierarchy AMI L2/L3/L4 (mean) | cost |
|---|---|---|---|---|---|---|
| old base (name + evidence) | 378 | 24.7% | 30.2% | 0.856 | 0.73 / 0.69 / 0.64 (0.687) | $0.25 |
| **new base (ER) = FINAL** | 343 | 23.8% | 33.5% | 0.845 | 0.72 / 0.70 / 0.67 (0.697) | $1.50 |
| A co-occurrence reassignment | 342 | 23.8% | 28.4% | 0.845 | 0.72 / 0.68 / 0.61 (0.670) | $0.07 |
| B LLM definitions | 342 | 23.8% | 31.6% | 0.845 | 0.71 / 0.67 / 0.64 (0.673) | $0.35 |
| C-0.3 bge + co-occurrence | 362 | 22.9% | 50.8% | 0.870 | 0.84 / 0.81 / 0.69 (0.780) | $0.25 |
| C-0.5 bge + co-occurrence | 418 | 18.9% | 55.3% | 0.890 | 0.84 / 0.81 / 0.77 (0.807) | $0.30 |

- Caveat: the final base is flagged more often than the old base (33.5% vs 30.2%) with fewer topics; the old base was not
  a candidate under the rule. A bucketed 518 of 670 target skills and made some wrong moves (looker → Teamwork).
- **Method C insight:** co-occurrence clusters are the most *stable* (subsample AMI up to 0.89, hierarchy up to 0.81) but
  *type-mixed* (tools + duties + domains that appear in the same postings). **Use them as "skill bundles" for
  suggestions (skills that go together in a job), not as the taxonomy.** Outputs kept: `canonical_er_c03/`, `canonical_er_c05/`.
- Archived: the 440-topic review run → `<run>/archive/review_440/`, `reports/archive/sprint4_3s_ev_reviewed/`
  (k-means splits left 77 of 112 parts mixed).
- Lightcast is now read as a third reference (names only, private output; see CLAUDE.md) — the "no script reads them"
  line below is outdated.
- Spend: ~$20.29 of the $25 stop. Supabase unchanged (drop/reload still needs confirmation).

**Next:** skill relationships (same_as / product_of / related_to / is_a) — plan in `docs/skill_relations_plan.md`;
data model in `docs/data_model.md`. Still open: review `er_check_50.xlsx` + held groups; `old/` restructure; Supabase reload;
move the repo out of Drive.

## ⏸ (frozen 2026-11-18) — Sprint 5: extraction phase COMPLETE; next = reference linking
**Extraction phase done.** Full run log: `data/eval/LOG.md`; batch how-to: `docs/HANDOFF_lochan.md`.
- **Locked:** prompt v9a (`prompts/skill_extraction_v9a.txt`) + `claude-sonnet-5-5` (Batch API, effort medium,
  cached system prompt). Rules: `data/gold/LABELING_RULES_v5.1.md`.
- **Production batch done:** batch3s, 2,000 postings (IT 667 / Legal 667 / AI/Data 666), 0 failed, 39,821 items,
  $9.42. Outputs: `data/batch/runs/batch3s_v9a_claude-sonnet-5-5_2026-11-17/` (gitignored; IDs in
  `data/batch/batch3s_2000_ids.csv`).
- **Surprise set (final check, run once 2026-11-17):** F1 strict **0.80** / lenient 0.85 vs `gold_gpt` (PRIMARY);
  Legal is weakest (0.70 / 0.77). **Gold is LLM-labelled, not human** (GPT + Claude under rules v5.1; logged as a
  DEVIATION; labeller agreement strict 0.77, Legal 0.64). Sensitivity: gold_claude 0.79, gold_agreed_strict 0.77.
  Reports: `reports/eval180/surprise_score_surprise_v9a_*__<gold>.md`. The surprise set is now used up: never rerun
  or tune on it.
- Spend: $17.00 of the $25 stop (`data/eval/SPEND.md`).
- **TODO: move the repo out of the Google Drive folder later.** Drive put 204 `desktop.ini` files inside `.git`
  (bad refs/objects in `git fsck`); deleted 2026-11-18, fsck clean, `main` pushed to `github.com/1303d/Master-Project`.
  They can come back while C:\master is a Drive sync root.
- **NightlyGreenhouse: removed (2026-11-18); candidate for a future weekly refresh.** Task
  `SkillPipeline\NightlyGreenhouse` disabled; `scripts/nightly_greenhouse.cmd` exits at once. Its code
  (`src/pipeline.py` Greenhouse path, `config/boards.yaml`, the .cmd) moves to `old/` in the restructure.
- **Archive (2026-11-18):** tag `sprint4-v1-archive` (`fed9fd4`). Backup outside the repo, never committed or uploaded:
  `C:\Users\dhanu\taxonomy_backup\` (project zip 729 MB + full Supabase CSV export, row counts verified).
- **Sprint 3 rerun on batch3s done (2026-11-18):** 11,839 skills → 406 topics, noise 22%; library rule `library-3s`
  (≥ 2 of 3 sectors, ≥ 3 postings each) → 254 cross-sector skills. Folder `data/processed/sprint3_batch3s_2026-11-18/`.
  Restructure into `old/` and the Supabase drop/reload wait until the rerun (Sprint 4 too) is committed.

**Next phase (3 sectors, for the JD builder):**
1. ✅ Reference linking (2026-11-18): `src/link_reference.py` (the current copy; `lochan/src/` and `exports/` hold
   byte-identical copies) with new `--skills/--out` → `data/processed/sprint3_batch3s_2026-11-18/canonical/skill_links.csv`.
   ESCO v1.2 + O\*NET 31.0, thresholds 0.85 / traits 0.88 as before: known_skill 41% of skills (66% of mentions),
   trait 0.1%, new_candidate 59%. Lightcast files stay manual-only: no script reads them.
2. Alias table: grow `config/skill_aliases_manual.csv` from batch3s (merge spelling and name variants).
3. 3-sector skill groups: group the linked, aliased skills per sector (AI/Data, IT, Legal) as input for the JD builder.

## ⏸ (frozen 2026-11-15) — Sprint 5: 3-sector eval set (180 postings), prompt v8 vs v9
**The brief wins over everything below:** `docs/CLAUDE_CODE_BRIEF_eval180.md` (+ `data/gold/LABELING_RULES_v5.md`,
`prompts/skill_extraction_v9.txt`, `scripts/sample_gold_3sectors.py`). Scope = 3 sectors: AI/Data, IT, Legal.
**Change of plan 2026-11-15 (later): production model = Claude** (Haiku 5.5 / Sonnet 5.5 / Opus 5.5, decided in
step 4); professor approved his Anthropic key for the pipeline. Qwen v8/v9 runs ABANDONED (`data/eval/runs/
ABANDONED_qwen/`, ~10 postings each, never compared); Mistral recheck 2026-12-01 CANCELLED; NightlyGreenhouse
re-enabled. Step 3 = v8 vs v9 on Sonnet 5.5 (Batch API, cached system prompt, effort medium, temperature not
settable) via `scripts/claude_batch_eval.py submit|status|collect`; spend in `data/eval/SPEND.md`
(`scripts/spend_tracker.py`, $25 stop). Step 4 = winning prompt on Haiku/Sonnet/Opus.
**Security note:** `C:\master` is a Google Drive sync root (DriveFS roots table); `.env` has a cloud copy from
2026-10-23. Sync paused since 2026-11-02 (do NOT resume until Dhanush decides). **Option A done 2026-11-15:** secrets
moved to `%USERPROFILE%\secrets\taxonomy.env` (outside Drive and OneDrive); `src/env_file.py` is the one setting; no
`.env` left in C:\master. Still open (Dhanush): delete the Drive copy of `.env`, ask the professor about key rotation
(see PROJECT_CHECKLIST B1). Known pre-existing failure: `tests/test_core.py::test_reproduce_official_test_score`.
F5 confirmed (extract developer skills in IT postings, filter scope later). Old gold mapping for Task 4 = rule F3 (worker's duties), Mixed only if clear.
Eval set = 180 postings: 150 dev (50/sector, unlabelled, for prompt diffs) + 30 surprise (10/sector, labelled by
Dhanush, one final run only, never for tuning). Old gold: dev split only, never the test split.
- **Lightcast xlsx files in `sprint-5/`** are for Dhanush's manual labelling only. No script or Claude reads them.
- **Sprint 5 batch (2,000 postings) is ON HOLD** until step 4 (model comparison) is reviewed.
- Cache key = model + prompt + call settings + text (checked 2026-11-15, `src/extract_skills.py:120`).

**Sprint 4 final state (2026-11-06):** done. All 374 topics named (gpt-oss-120b); review applied → 330 leaves;
cut B rebuilt (L2 80 / L3 25 / L4 8 + Cross-sector Skills branch); ESCO purity/coverage/NN eval; `sprint4_v1`
Supabase tables. Report + figures: `reports/sprint4_final/` (commit `6c6eb27`, not pushed). Demo page:
`site/sprint4/index.html` (share: `scripts\share_sprint4_page.cmd`, quick tunnel, URL changes each run) and
claude.ai artifact WWuW1yvAFTMFPkytWDer6W. Speaker script: `learn/sprint4_speaker_script.html`.
Sprint 3 embeddings (bge-small, 11,093 skills, Supabase `skill_embeddings`) are not needed for the eval work.

**Task 1 done 2026-11-15:** `data/eval/` (raw text gitignored; git has `eval_set_180_ids.csv` + `FROZEN.txt`).
4 replacements (3 dev, 1 surprise → refrozen) in `data/eval/replacements.csv` via `scripts/replace_eval_posting.py`;
`scripts/eval_set_report.py --check` verifies the surprise hash. Dev input for all runs: `data/eval/dev_150.csv`
(contacts masked with `gold_tool.hide_contacts`; order = rank, then sector).
**Next:** step 3 block 1 (10 postings per prompt) → Dhanush OK → rest of 150 → `compare_runs.py` (Task 3) → review
→ step 4 → Task 4 (old gold 3-sector dev F1) / Task 5 (surprise labelling workbook). Run log: `data/eval/LOG.md`.

# History

## ⏸ RESUME HERE (frozen 2026-11-05 evening) — Sprint 4: hierarchy built, waiting on ESCO files + topic names
**Git:** last commit `59c5600` (not pushed). Uncommitted: only `reports/token_calls.csv` (token log, commit with next work).
Work between 10-27 and 11-05 (prompts v5–v8, gold v4 dev proposal, Mistral provider) is in commits `768d388`..`c37101f`
and their reports (`reports/dev_diagnosis_2026-11-02.md`, `reports/batch_v8_mistral_status.md`); not re-summarised here.

**Sprint 4 state:**
1. **Leaves:** HDBSCAN run `hdbscan_10_umap10_ms1_2026-10-23` (374 topics) kept as leaves. k-means sweep done
   (`reports/sprint4_kmeans/k_choice.md`: UMAP-10 K 250 chosen, K 350 sensitivity; no elbow, metrics disagree).
2. **Frozen input:** `src/sprint4_lochan.py` = pinned wrapper for Lochan's freeze/features code (his commit `4389ed7`,
   unchanged) → `data/processed/sprint4_input_<run>/`, `sprint4_features_<run>/`.
3. **Hierarchy:** `src/build_hierarchy.py` → `reports/sprint4_hierarchy/` (report.md, hierarchy_A..D.csv, stability.csv,
   cuts_summary.csv, excluded_topics.csv). 335 eligible leaves (39 excluded by Lochan's screens). Ward over leaf
   centroids, 4 nested levels. Cuts L2/L3/L4: A 100/30/10, B 80/25/8, C 60/20/6, D 40/12/5. AMI falls with depth
   (L2 ≈.70–.73, L4 .50–.67). Average linkage rejected (one giant group) → kept in `alt_average/`. ESCO NOT in distance.
4. **ESCO purity per level: BLOCKED** — needs Lochan's ESCO v1.2.1 CSV folder (skillsHierarchy_en.csv,
   broaderRelationsSkillPillar_en.csv, …). Then: `set ESCO_DIR=<folder>` and re-run `src/build_hierarchy.py`.
5. **Topic naming: RUNNING** (`scripts/name_topics.cmd`, window "topic naming", loops every 10 min until done).
   Groq `qwen/qwen3.8-27b`, prompt `prompts/topic_naming_batch_v1.txt`, 38 batches × ~10 topics. At freeze: 6/38 cached,
   slowed by Groq 429 (200k tokens/day). Log: `logs/name_topics.log`. Output when done:
   `reports/sprint4_naming_v2/topic_names.csv` + agreement with Lochan's names. Stop:
   `taskkill /FI "WINDOWTITLE eq topic naming*" /T /F`. Re-run resumes from cache.
6. **Paused batches (do not restart without the user):** Task Scheduler `SkillPipeline\QwenBatch` disabled (v3 is
   superseded; it ate the Groq quota — `reports/qwen_v3_batch_paused.md`). Mistral v8 2,000-posting batch: 433 done,
   $10 allowance used up, resets 2026-12-01; no extra accounts/pay-as-you-go (`reports/batch_v8_mistral_status.md`).

**Next, in order:**
1. Get Lochan's ESCO v1.2.1 folder → run ESCO purity per level → update report.md.
2. When `topic_names.csv` exists: run `src/name_topics.py --report-only`, attach names to the hierarchy CSVs.
3. Show the user cuts A–D with purity + names; the **user picks the final cut**.
4. Decide the model for the 2,000-posting v8 batch (user is checking Gemini student credits / Haiku with professor OK /
   NEU GPU). All 2,000 on one model; the 433 Mistral postings are a pilot only.
5. Later Sprint 4: topic-ID matching across runs; noise review import (see the 10-27 section below, still pending).

## ⏸ RESUME HERE (frozen 2026-10-27) — Sprint 3 done + demoed; now the noise review
**Git:** last commit `e9945ee` "tunnel server UI update" (not pushed). UNCOMMITTED: app/server.py, app.css, app.js
(traffic-light pipeline: green running / yellow Groq 429 wait / red stopped; Kaggle link on Postings; notepad on
Statements; resizable library panel), reports/token_calls.csv, reports/sprint3_noise.xlsx, reports/noise_review/,
src/make_noise_xlsx.py, src/make_noise_review.py, reports/deck_src/ (pptxgenjs build.js of sprint3_deck.pptx;
needs `npm i` + NODE_PATH for apply_theme). Commit only when the user asks.

**Active state (unchanged since v2):** run `hdbscan_10_umap10_ms1_2026-10-23` in Supabase, 11,093 skills, 374 topics,
noise 2,447 skills = 22.1% (23.5% of mentions), AMI 0.842, Jaccard 0.535. Library-v2 196 skills / 980 links / 249
strong. pgvector `skill_embeddings` 11,093 rows. verify_db 11 PASS.
Deliverables: reports/sprint3_report.html/.pdf, reports/sprint3_deck.pptx (16 slides), docs/sprint3_demo_slides.md.

**UI:** `app/server.py` (port 8765 local). Login = cookie page, password `UI_PASSWORD` in .env (never print it).
Share with team: run `scripts\share_ui.cmd` (port 8770 + cloudflared quick tunnel; URL changes each run; it dies
when the window closes). New endpoints: /api/logs (qwen/load/greenhouse tails), /api/statements/sample, /api/models,
/learn/*. Langfuse traces work (v2 API, count = GENERATION observations).

**Noise review (in progress, 2026-10-27):** `src/make_noise_review.py` → `reports/noise_review/noise_review_{Dhanush,
Lochan,Priyanka}.xlsx` (816/816/815, round-robin by postings, all 2,447 once). Sheet "Review": skill, postings,
nearest topic, library, type, 2 example postings (title, company, evidence, LinkedIn link), yellow DECISION dropdown
(skill / trait / not_a_skill / alias / unsure), "alias of", note. `src/make_noise_xlsx.py` → reports/sprint3_noise.xlsx
(Summary formulas, Skills, Noise names, Noise skills, Sweep noise). Noise facts: 78% of noise skills are in 1 posting;
top 100 = 54% of noise mentions.

**Agreed noise plan (user diagram):** 1) manual review (the 3 sheets) → 2) re-cluster the noise (try HDBSCAN 2nd pass
vs k-means) → 3) hard leftovers go to a separate pool for LLM retrieval (Sprint 5–6). Advice given: keep ONE pgvector
table with a `pool` label, not separate vector DBs.

**Next, in order:**
1. When the 3 files come back: write an import script → Supabase review_decisions (aliases also → config/skill_aliases_manual.csv), then rebuild (normalize → embed → cluster → library → load).
2. Noise experiment: HDBSCAN 2nd pass vs k-means on the noise; report noise drop.
3. Sprint 4: topic labels (better than centroid skill), hierarchy, ESCO evaluation, topic-ID matching across runs.
4. Optional (user's call): delete clean-up Group B (taxonomy-skill-project/, dashboard_kaggle/, exports/, old docs) and .venv.

## (previous) RESUME HERE (frozen 2026-10-22 ~17:00, Thursday) — Sprint 3, demo Fri 2026-10-23 15:00
**State:** all work below is **UNCOMMITTED** on `main` (ask before commit/push). Supabase is live with the new
taxonomy tables loaded (HDBSCAN run active). UI has a working **Skill map** tab. QwenBatch is running headless.

**Pipeline (run with the full Python path; in PowerShell prefix `&`):**
`& "C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe" <script>`. Folder `D` =
`data/processed/sprint3_full_2026-10-22/` (gitignored), canonical outputs in `D/canonical/`.
1. `src/normalize_aliases.py` → `canonical/aliases.csv`, `unique_skills.csv` (rules R1 hyphens, R2 ms→microsoft
   except MS-DRG, R3 drop "skills" if short form exists; 11,449 → 11,366). Re-embedded with Lochan's
   `src/embed_skills.py` → `canonical/embeddings/` (GPU, 2 s).
2. `src/cluster_skills.py --method hdbscan|leiden|agglomerative|kmeans --param ...` (+ `--min-samples`, `--knn`,
   `--mutual`, `--partition rb|cpm`) → `canonical/clusters/<run_id>/` (assignments, topics, run.json) + sweep.csv.
3. `src/cluster_stability.py` → `canonical/stability.csv` (5×80% subsamples, 3 seeds, AMI, per-topic Jaccard).
4. `src/build_library.py --run <run>` → `canonical/library_hdbscan/` (library.csv keyed by skill_key, rule
   library-v1: ≥5 postings, ≥4/8 sectors, top sector ≤50%; status confirmed ≥10 postings; entropy/ln8;
   links = co-occurrence, hypergeometric p + BH q over the full family of 67,501 pairs; strong = ≥5 postings,
   lift ≥1.5, q<0.05; groups.csv with is_transversal flag, 45 flagged). 197 library skills (148 confirmed),
   985 links (272 strong). Tools (excel, word, power bi) stay IN the library (user decision).
5. `src/load_taxonomy.py --activate` → Supabase (first load only; refuses a 2nd run until topic-ID matching
   exists). Loaded `hdbscan_10_umap10_ms1_2026-10-22`: 388 topics, 11,366 memberships (2,474 weak),
   34,098 related_to, 197 library, 985 links.
6. `src/make_skill_map.py` → `canonical/skill_map_3d.csv` (UMAP 3D, display only).
Schema: `sql/taxonomy_schema.sql` (skill_aliases, cluster_runs, topics[is_transversal], run_clusters,
skill_topics, skill_relations, skill_library, library_links + view active_skill_topics), applied via
`src/db.py --init` (now runs both schema files). `verify_db.py` 10 PASS, tests 41 pass.

**UI:** `& "...python.exe" app\server.py` → http://127.0.0.1:8765/#map (deep link
`#map/attention%20to%20detail` preselects a library skill). New endpoints `/api/map`, `/api/library`. Plotly from
jsDelivr (`plotly.js-dist-min@2.35.2`) → needs internet. Top-20 *domain* (non-transversal) topics coloured, weak
grey, library = diamonds; click a chip → thick (strong) / thin (weak) lines to linked topic centroids.

**QwenBatch:** task action now `conhost.exe --headless scripts\qwen_batch.cmd` (no window to close). Restarted
2026-10-22 ~16:00 at posting #93/2,000; Groq 429s are retried. Sleep/shutdown still stops it; it resumes from
cache at the 02:20 trigger. Supabase DB password was reset by the user (works).

**Key findings to tell in the demo / report:** HDBSCAN vs Leiden agree (AMI 0.78) on HDBSCAN's clustered 78%;
choice is about the hard 22%. Noise ≠ rare skills (22.5% vs 19.5%); it is generic cross-sector skills → the
library + ER links. Leiden resolutions not nested (48%) → hierarchy via agglomerative over topic centroids.
CPM was NOT more stable than RB modularity (review page claim is wrong — fix `learn/clustering-review.html`).
About half the topics are fragile (per-topic Jaccard ~0.5) for every method. Agglomerative least stable (0.61).
GPT review of the library (pasted in chat) agreed: library = label on a skill, FDR, entropy, status; later:
skill_type, title spread, sector-bias test, held-out validation, token benchmark.

**DECISION (user, 2026-10-22 evening): method = HDBSCAN (10, ms1, UMAP 10D) + skill library + links.** Leiden is no
longer a finalist. The intrusion test (`src/intrusion_test.py`, UI `/static/intrusion.html`, 40 blind items in
`reports/intrusion/`) stays as evidence for the report. Hierarchy = Sprint 4 (brief p.2), not Sprint 3.
Sprint 3 gaps vs brief: embeddings not in Supabase yet (pgvector 0.8.2 available, not enabled), stability report not written.
Study pages: `learn/cluster-topics.html`, `learn/library-links.html` (entropy, lift, hypergeometric p, BH q).

**Alias clean-up (2026-10-22 night):** `src/find_alias_candidates.py` (rule / level / vendor / embed / ref signals) →
`reports/alias_candidates_reviewed.csv` (289 high+medium pairs checked against evidence: 269 yes, 16 no, 4 earlier).
273 aliases in `config/skill_aliases_manual.csv` (rule R4 in normalize_aliases.py) and in Supabase review_decisions
(reviewer Dhanush). Next rebuild: 11,366 → 11,093 canonical skills. **APPLIED 2026-10-22 ~22:30 (run v2):** new folder `D/canonical_v2/`
(aliases, embeddings 11,093, clusters/hdbscan_10_umap10_ms1 = 374 topics / 22.1% noise, library_hdbscan = 196 lib /
980 links / 255 strong, skill_map_3d.csv, stability.csv). Supabase taxonomy tables were backed up to
`D/canonical/supabase_backup_before_v2/` then cleared and reloaded: active run `hdbscan_10_umap10_ms1_2026-10-23`.
UI SKILL_MAP points to canonical_v2. Same statement snapshot as v1 (only aliases changed). microsoft excel is now
HDBSCAN noise (weak member) but a confirmed library skill. Intrusion-test items (reports/intrusion/) are from v1.

**Library-v2 (2026-10-22 ~23:00):** fixes #8 + #5 of the disadvantages list. `src/skill_types.py` ->
`canonical_v2/skill_types.csv` (tool / knowledge / skill / trait / unknown from skill_links + ESCO reuse_level; aliases
inherit). `build_library.py` rule library-v2 counts job TEMPLATES (company_id + normalised title; whole companies were
tried and rejected: staffing firms mix roles -> 255 -> 154 strong). Result `canonical_v2/library_hdbscan_v2/`: 196 lib,
980 links, 249 strong (was 255; empathy / writing lost = real template cases). Supabase: new columns n_templates,
skill_type, reuse_level (schema alter in taxonomy_schema.sql), loaded with `load_taxonomy.py --library-only`.
UI library panel shows type + postings / templates. Still open from the list: #2 sensitivity, #3 sectors, #4 sample, #6
topic-id matching; #1 / #7 are report wording.

**Embeddings in Supabase (2026-10-22 ~23:30, brief Sprint 3 "store it in the shared database"):** pgvector enabled
(`create extension vector with schema extensions` in taxonomy_schema.sql), table `skill_embeddings` (vectors_sha256,
skill_key, model_id, revision, embedding vector(384), HNSW cosine index), loaded by `src/load_embeddings.py` (11,093
rows for canonical_v2, cosine check vs numpy). verify_db has a check that the active run finds all its vectors.
DB 99 MB / 500 MB. Committed a35f805 "sprint - 3 skill library updates" (not pushed); embeddings work is after it.
Sprint 3 left: stability report (+ chosen parameters) in reports/.

**Clean-up 2026-10-27 (user approved Group A only):** deleted the pre-alias run (`sprint3_full…/embeddings/`, `clusters/<run>/`
folders; `clusters/sweep.csv` kept), empty/failed Gemini v3 outputs, old `data/processed/statements.csv`, old dev/test logs,
caches (30 MB). NOT touched: taxonomy-skill-project/, dashboard_kaggle/, exports/, old sprint2 docs, .venv (user's call).

**Known weak spots:** topic labels = centroid skill (python topic shows "scala"); weak memberships can be odd
(attention to detail → "zoom", margin 0.017); library ids/links tied to the HDBSCAN run (rebuild if Leiden wins).

**Next, in order:**
1. Topic labels (better than centroid skill; e.g. top-3 member skills or a free LLM label, reviewed) → reload.
2. Commit (ask the user first).
3. **Fri morning:** PPT slides with content for the 15:00 demo (story: rules → model choice → pipeline →
   clustering sweep/stability → library ER idea → live Skill map).
4. After demo: daily "assign new skills" step after LoadQwen (embed new → kNN vote → assigned/weak);
   human intrusion test (60 topics × 2 finalists); pick method; topic-ID matching; hierarchy; Sprint 3 report;
   fix CPM line in `learn/clustering-review.html`; add `pglast` only if kept (dev-only parser check).

## (older) Sprint 3 clustering notes (2026-10-22, before the library work)
**Done 2026-10-22 (uncommitted):** Lochan's branch merged (`2894113`), full embedding 11,449×384
(`data/processed/sprint3_full_2026-10-22/`). New: `src/cluster_skills.py` (hdbscan/agglomerative/kmeans/leiden,
run_id folders, sweep.csv), `src/normalize_aliases.py` (R1–R3 → 11,366 canonical, `canonical/`),
`src/cluster_stability.py` (5×80% subsamples + 3 seeds → `canonical/stability.csv`), draft
`sql/taxonomy_schema.sql` (ER tables: aliases, cluster_runs, topics, run_clusters, skill_topics, skill_relations —
**NOT applied**, user to review), `learn/clustering-review.html` (GPT-style review; its CPM recommendation is
WRONG per stability — fix it). Installed umap-learn, leidenalg, igraph, pglast (add the first three to requirements).
**Findings:** finalists = Leiden RB res 20 k15 (321 topics, 100% coverage, best per-topic Jaccard 0.59) and
HDBSCAN 10 ms1 (388 topics, 78% coverage, AMI 0.85 but on clustered points only). Agglomerative least stable
(AMI 0.61) → use only over centroids for hierarchy. Leiden resolutions not nested. ~half of topics fragile for
every method. Only 5% of HDBSCAN noise has a near-duplicate (cos≥0.9) → handle noise via related_to/weak
membership (ER model), not merging.
**Plan:** user resumes Thu 2026-10-22 11:00; work all Thursday; Friday morning = PPT slides with content
for the Fri 15:00 demo.
**Next:** review + apply schema → load finalist into tables → human intrusion test (60 topics × 2) →
pick method → hierarchy over centroids → topic labels → kNN assignment for new skills → Skill map tab → report.

## (previous) RESUME HERE (frozen 2026-10-21, afternoon — user went to class)
**Where we are:** Sprint 2 closed and pushed (`c9336d3` "code fix + security update" on `main`). Starting Sprint 3.
Prototype demo **Friday 2026-10-23, 3 pm**. End goal (brief): initiative → ranked tasks + skills with postings.

**Done today:** Supabase (2,453 postings; Haiku 2,000 research benchmark + growing Qwen), view
`current_statements` (one model per posting — embeddings/RAG read ONLY this) + contract view `statements`
(kind = skill); live Greenhouse pipeline + LiteLLM router (Groq Qwen → Gemini) + UI (`app/server.py`);
ESCO/O*NET rule E (`link_reference.py`); Sprint 2 gap fixes (validation, max-matching scorer, 16 tests,
`verify_db.py` 10 PASS, `make_gold_postings.py`); gold complete (5 postings re-reviewed, 1,333 skills).
**Official test score (Qwen v3): strict 0.66 / lenient 0.74.** Final report `reports/sprint2_final_report.md`.

**Running on its own (Windows Task Scheduler, survives closing VS Code / Claude):**
- `SkillPipeline\QwenBatch` — free Groq Qwen on the 2,000 sample (~110/day; 87 done at freeze). Restarted
  2026-10-21 after Windows killed it on battery; **all 3 tasks now allowed on battery** (laptop must stay on).
- `SkillPipeline\LoadQwen` hourly → Supabase; `SkillPipeline\NightlyGreenhouse` 02:00 (first run tonight).

**Update 15:50:** QwenBatch stopped again at 14:23 (`^C`, exit 0xC000013A — its console window was closed;
87/2,000 done). It auto-restarts at the 02:20 daily trigger. **Pending fix (user approved later):** run the task
hidden so no window can be closed, then restart. Lochan's reconciliation done (read-only): 79 with skills,
8 zero-skill, 0 failed, 1,913 not run; bundle `exports/sample2000_qwen_v3_2026-10-21_1545.zip` (gitignored, share via Drive).

**Next, in order:**
0. Make QwenBatch run hidden + restart it (user said hold until home, ~2 h).
1. User: reset the Supabase DB password (old one was in a deleted screenshot, never pushed) → update `.env`
   → Claude checks `py src/db.py --check`.
2. **Sprint 3:** embed unique skills from `current_statements` with `BAAI/bge-small-en-v1.5` → store in
   Supabase (pgvector, keep model tag) → cluster with 2 methods (HDBSCAN + agglomerative), parameter sweep,
   stability report → topic + topic-membership tables (contract §4–5) → UMAP 3D "Skill map" tab in the UI
   (top-20 topics, hover names, search highlight).
3. Optional: Langfuse keys in `.env` (UI button + tracing).
4. Thursday evening: demo rehearsal (story in chat 2026-10-21: rules → model choice → live UI → scale).
**Team-owed:** confirm rules A–E, official gold version (v1 / v2), disagreements, data contract with Section A,
Drive link for the README.
**Gotcha:** use `C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe` (not `py`).

## ▶ CURRENT STATUS (2026-10-20) — extractor optimisation before Sprint 3 (read this first)
Sprint 2 is done (see README). Now improving the extractor before the 2,000-posting run.
- Gold split 50/50: `data/gold/gold_split.csv`, `gold_postings_dev.csv` / `_test.csv` (`src/make_gold_split.py`).
  **Test half is untouched** — score it once, after everything is frozen.
- New CLI: `extract_skills.py --postings --tag --prompt --examples K`; `evaluate.py --tag --split dev|test`
  (also writes `reports/errors_<tag>_<split>.csv`); `src/list_recall.py` (recall on list items).
- Dev results (lenient P/R/F1 · list-item recall): v1 .68/.77/.72 · v2 .75/.72/.74 · v2+kNN-examples .75/.72/.74
  (+72% tokens → dropped) · **v3 .72/.75/.74, list recall .83** (working prompt). Strict F1 .63/.65/.65/.65.
- Human-vs-human agreement (3 postings only): strict .63, lenient .73.
- Labeling rules A–D added to `data/gold/LABELING_RULES.md` (still marked PROPOSED → team confirms → AGREED).
- Audit: `data/gold/AUDIT_CHECKLIST.md`, blind sheet `reports/audit_dev_blind.csv` (437 items), hidden key
  `reports/audit_dev_key.csv`.
- Agreed sequence: rules AGREED → blind gold audit (dev + test, same rules) → gold_labels_v2.csv →
  alias table (from dev errors only) + alias-adjusted F1 → prompt v4 mirrors agreed rules → re-score on dev
  (gold v1 and v2) → freeze prompt/aliases/scorer → score test once → run 2,000 postings
  (`data/processed/extraction_sample_2000.csv`, `src/make_extraction_sample.py`) → Supabase.
- Report: strict F1, alias-adjusted F1, list-item recall; pre- and post-audit scores.
- Waiting on user: team confirms rules, fills blind sheet, creates Supabase project (`SUPABASE_DB_URL` in `.env`).
- Nightly pipeline idea (extract → ESCO/O*NET linking → Supabase) agreed in principle; no Google search
  (cost, ToS, not reproducible).

### Update 2026-10-20 (later) — model comparison, extractor chosen
- Papers in `data/gold/reference/` read (SkillSpan, Rethinking SE, SKORE, GoLLIE). Prompt v4 (rules A–D +
  paper ideas) = no gain (dev strict .63 / lenient .73) → **v3 stays frozen**.
- Dev, prompt v3 (strict F1 / lenient F1 / list recall): Qwen 27B (Groq) .65/.74/.83 · gpt-oss-120b .59/.71/.84 ·
  Nemotron 3 Ultra 550B (OpenRouter free) .51/.60 · **Claude Haiku 5.5 .65/.75/.86**. Gemini 3.8 Flash free tier
  stopped at 20/50 (daily cap). Gemma 4 31B free: upstream 429s.
- Bias check (`src/bias_check.py`): dev gold = 55% kept from the Claude draft, 45% human-added. Haiku recall
  kept .83 vs Qwen .73, human-added .79 vs .78 → Haiku's gain is drafter bias. Report human-added recall as the fair number.
- **Chosen for the 2,000 run: Claude Haiku 5.5 + v3** (class Anthropic key, ~$2; no rate limits).
  Output `statements_claude-haiku-5-5_sample2000.csv`, log `reports/extract_sample2000_haiku.log`.
  **Done 2026-10-20:** 2,000/2,000 postings, 0 failures, 28,834 statements, 11,410 unique skills (lowercase),
  71 postings with zero skills, evidence verbatim 99.2%, tokens 4.74M in / 2.53M out (≈ $1.74).
  **Test (gold v1, scored once):** Haiku strict .66 / lenient .75 (P .72 R .78); Qwen strict .66 / lenient .75.
  Test bias check: recall kept/human-added — Haiku .79/.80, Qwen .77/.75 (no drafter bias visible on test).
- **Rule E (LABELING_RULES.md): ESCO + O\*NET are the rule book** for skill vs trait. Traits = O\*NET Work
  Styles + ESCO's 18 transversal attitudes (incl. attention to detail). Reference data: `src/download_reference.py`
  → `data/reference/` (ESCO 13,479 skills, 443 attitude-group items, 6 O\*NET 31.0 files).
- New providers in `extract_skills.py`: `openrouter`, `anthropic`. `py` currently lacks pandas → use
  `C:\Users\dhanu\AppData\Local\Programs\Python\Python311\python.exe`.

- **Reference linking built (`src/link_reference.py`)** → `data/processed/skill_links.csv` (12,875 unique skills).
  Exact match, then bge-small cosine ≥ 0.85 (skills) / ≥ 0.88 (traits; lower gave wrong traits such as
  "change control" → "adapt to change"). Sample2000: known_skill 69% · trait 2% · new_candidate 29%.
  New candidates are often real US skills missing from both libraries (month-end close, journal entries, GAAP,
  CI/CD, OSHA, KPIs) → keep them, human review. `--write-gold-v2` → `data/gold/gold_labels_v2.csv`
  (20 trait items removed, column `removed_traits`). `evaluate.py --gold … --links …` scores on v2 with
  predicted traits dropped: F1 unchanged (Haiku dev .65/.75, test .66/.75), since traits are only ~2%.

### ROADMAP (keep this current; the user relies on it)
Target pipeline: postings (Kaggle static + Greenhouse live API) → clean/dedupe → LLM extractor →
ESCO/O\*NET check → unknown skills to human review → processing → Supabase.
**Rule (2026-10-20): the professor's Anthropic key is NOT used in the pipeline** (research / Claude Code only).
Pipeline extractor = free provider; Groq Qwen 27B + v3 matches Haiku on test (.66 / .75).
**Demo: Friday 2026-10-23, 3 pm** (prototype showcase). Target ≥ 1,000 Kaggle postings extracted by then.
1. ✅ Haiku sample2000 = research data only (CSV, not in Supabase). Qwen batch re-run started 2026-10-20 ~22:30
   on the free Groq tier (`reports/extract_sample2000_qwen.log`, ~30 postings/h; laptop stays on overnight).
2. 🟡 Supabase: code ready — `sql/supabase_schema.sql`, `src/db.py --init/--check`, `src/load_supabase.py`
   (loads postings + skills straight from the Groq cache, so it can run any time). Needs `SUPABASE_DB_URL` in `.env`.
3. ✅ Greenhouse: `src/pipeline.py` (boards from `config/boards.yaml`, copied from Lochan's repo) — fetch → clean →
   dedupe (text_hash, any source) → extract → load → link; every stage writes `pipeline_events`.
4. ✅ `src/llm_router.py`: LiteLLM Router, Groq Qwen → Gemini Flash fallback (tested: fallback worked while Groq
   was rate-limited), Langfuse via `langfuse_otel` when `LANGFUSE_PUBLIC_KEY/SECRET_KEY/HOST` are set.
   UI: `app/server.py` (stdlib WSGI, http://127.0.0.1:8765) + `app/static/` (Lochan's CSS) — tabs Pipeline status
   (stage flow, active model, fallbacks, verdict bar, Kaggle batch progress, events), Review queue (unknown skills,
   evidence highlighted, decisions → `review_decisions` + `skill_links.review_status = reviewed`), Skills; Langfuse button.
   **2026-10-21:** Supabase loaded (2,453 postings; 29k statements incl. the Haiku 2,000 *research benchmark*,
   statement_id `<posting>:claude-haiku-5-5:skill:<i>`, loaded with `load_supabase.py --benchmark`).
   View **`current_statements`** = one model per posting (Qwen where done, else Haiku; Greenhouse all) —
   embeddings / RAG read ONLY this view; vectors keep the model name so Haiku can be filtered out.
   Windows tasks: `SkillPipeline\LoadQwen` hourly (`scripts/load_qwen.cmd`, `--if-new`, log
   `reports/task_load_qwen.log`), `SkillPipeline\NightlyGreenhouse` 02:00 (`scripts/nightly_greenhouse.cmd`,
   `--max-new 30`, log `reports/task_greenhouse.log`), `SkillPipeline\QwenBatch` daily 02:20 + started
   2026-10-21 02:16 (`scripts/qwen_batch.cmd`, the 2,000 Kaggle batch, resumable, log
   `reports/extract_sample2000_qwen.log`). Remove with `schtasks /delete /tn "SkillPipeline\<name>"`.
   UI is not a task: start it with `python app/server.py` (Python 3.11 path) → http://127.0.0.1:8765.
   **2026-10-21 Sprint 2 gap fixes** (roommate's review list): extractor validates answers before caching +
   per-call token log `reports/token_calls.csv` + summary written on stop; evaluate.py uses maximum matching
   (order-independent; no reported number changed) + coverage line; `tests/test_core.py` (16 pass);
   `src/verify_db.py` (10 PASS); contract view `statements` (kind = skill); `src/make_gold_postings.py`
   (reproduces gold_postings.csv exactly with the original US-phone masker); final report
   `reports/sprint2_final_report.md` (honest test-set wording §4). **Gold review 2026-10-21:** postings 37, 76, 80, 84, 96
   (labeller was unrecorded) re-reviewed by Dhanush vs ESCO/O*NET (+ Lightcast web for 96) → gold 1,317 → 1,333 skills;
   posting 11 sector_fixed = Health Care. New official numbers: Qwen test strict .66 / lenient **.74** (was .75),
   Haiku test .66 / .75; gold v2 removes 19 traits. `data/gold/gold_labels_review.xlsx` = CSV export, reviewed rows green.
   Team still owes: rules A–E, official gold version, disagreements, data contract, Drive link.
   Paused 2026-10-21 02:20. **Next: Sprint 3** (embed `current_statements` → 2 clustering methods → sweep →
   stability → topic tables); Langfuse keys still missing; demo rehearsal Thursday evening; demo Fri 3 pm.
   Project end goal (brief): initiative → tasks → skills with supporting postings (not an ATS matcher).
   Explainer: `learn/taxonomy-of-work-project.html`.
5. ⬜ Sprint 3: embed `current_statements` skills (bge-small) → cluster (≥ 2 methods, sweep, stability) → topics tables.
6. ⬜ Report: test scores, bias check, rule E, model comparison, ceiling (human agreement on more postings).
7. ✅ Sprint 5 extraction (2026-11-17): v9a + Sonnet 5.5, batch3s 2,000 done, surprise F1 strict 0.80 (LLM gold).
8. ⬜ Sprint 5 next: reference linking → alias table → 3-sector skill groups for the JD builder (see RESUME HERE).

### Plan — reference linking (skill vs trait verdict), Sprint 3
Problem: the LLM decides "skill or trait?" from its own judgement; no shared rule to land on.
1. Download ESCO v1.2 CSV (skills + "attitudes and values") and O\*NET database text files (Skills, Knowledge,
   Technology Skills, Tools Used, **Work Styles** = traits). Store in `data/reference/` (not edited).
2. `src/link_reference.py`: match every extracted skill to these lists — exact/alias first, then embedding
   similarity with `BAAI/bge-small-en-v1.5` (installed).
3. Verdict per skill: `known_skill` (ESCO/O\*NET skill/knowledge/tool, keep ID) · `trait` (O\*NET Work Style /
   ESCO attitude → excluded) · `new_candidate` (no match → **kept**, flagged; humans review frequent ones).
   Never delete unmatched items: ESCO missed ~half of US legal terms, and new skills are what the taxonomy must find.
4. Tune the similarity threshold on dev gold only; freeze; then report bucket shares + precision per bucket on test.
5. The evidence check (skill phrase quoted from the posting, 99% verbatim) stays as the anti-hallucination guard.

Last updated: 2026-10-06 (end of a ~3-day Claude Code session, 2026-10-05 → 2026-10-06).
Summary/conventions: [../CLAUDE.md](../CLAUDE.md). Secrets: only variable names are mentioned here.

**Source session:** `19222a92-5266-4f39-be95-1985d7169a24`
- Transcript: `C:\Users\dhanu\.claude\projects\C--Users-dhanu\19222a92-5266-4f39-be95-1985d7169a24.jsonl` (~3.8 MB)
- Resume (run from `C:\Users\dhanu`): `claude --resume 19222a92-5266-4f39-be95-1985d7169a24`
- If this file lacks a detail, **search** the transcript instead of reading it whole, e.g.
  `grep -o '.\{150\}mineral deposits.\{150\}' <transcript> | head -3` (tested: works; plain keyword + context)

---

## 1. Current status at a glance

| Item | Status |
|---|---|
| Raw data downloaded (Kaggle LinkedIn) | ✅ `data/raw/linkedin/` |
| Cleaning + tagging | ✅ `data/interim/postings_clean.parquet` (123,849 rows, 106,909 usable) |
| Gold sample (100 postings, 8 sectors) | ✅ `data/gold/gold_labels.csv` |
| Gold labelling | 🟡 **6 / 100** done (all Legal: #1, #8, #17, #18, #47, #56) |
| Legal sector | 🟡 6/8 — #71 shown (awaiting user labels), #94 not shown yet |
| Label cross-check script | ✅ `src/check_gold.py` |
| Final gold set decision (ours vs teammate v2) | 🔴 **Unresolved** |
| Instructor approval for LinkedIn-derived Kaggle data | 🔴 **Not asked yet** (waiting on user/team) |
| Lightcast API | 🔴 **Blocked — waiting on user to register** and put `LIGHTCAST_CLIENT_ID` / `LIGHTCAST_CLIENT_SECRET` in `.env`. `src/lightcast.py` was drafted but **never saved** (session interrupted) |
| ESCO download | ⬜ Not started (only ad-hoc API searches done) |
| Gemini extractor (+ caching, rate limits) | ⬜ Not started (`GEMINI_API_KEY` not set up — UNVERIFIED whether user has one) |
| Scoring script (precision / recall / F1) | ⬜ Not started |
| `statements` table | ⬜ Not started |
| Quality report | ⬜ Not started |
| Git repo | ⬜ Folder is not a git repository |

---

## 2. Chronological summary

### 2026-10-05
1. **User profile** created at `~/.claude/CLAUDE.md` (beginner, short STE-style replies, HTML lessons in `learn/`).
2. Created `C:\Master's-project`. User shared the capstone brief PDF; user is in **Section B (skills)**,
   team of 3, starting at **Sprint 2** with ~4 days.
3. Wrote `learn/skill-taxonomy-project.html` (big picture, pipeline, Sprint 2, P/R widget, quiz).
4. Clarified Sprint 2 with the user: extraction runs on **all** postings; gold set = **100 postings
   labelled by humans**; no screenshots (text already available); ESCO cannot be a gold set.
5. **Dataset #1 considered:** HF `abigailhaddad/usajobs-scraping` — 3,244,472 rows, 10.7 GB parquet,
   no skills column; useful fields `qualificationSummary`, `requirements`, `howYouWillBeEvaluated`;
   `majorDuties` = tasks. Sample rows contained HR templates ("[Insert Duties]").
6. Reviewed 3 papers the user found:
   - Zhang et al. 2022, *Skill Extraction from Job Postings using Weak Supervision* (arXiv 2209.08071) → ESCO-embedding matcher idea.
   - Myronenko & Pylieva 2024 (UCU) → GPT-4 ≈ 46% F1 on SkillSpan skills, fine-tuned BERT ≈ 52%; exact-match scoring is strict.
   - Springer 2024, *Comparative Analysis of LLMs in Structured Information Extraction from Job Postings* (Greek tourism postings).
7. Published a Sprint 2 plan artifact (https://claude.ai/artifact/EsqJbZ1ojnuYZ4NMA2dnSo) — teammates got
   "page not found" (private link), so exported `docs/sprint2-plan.pdf` + `docs/sprint2-plan-full.html`.
   ⚠️ This plan describes the **USAJOBS** dataset and is now outdated.

### 2026-10-06
8. **Dataset #2 considered:** HF `will4381/job-posting-classification` (33,233 rows, 164 MB). Rejected as
   gold: `relevant_skills` generated by GPT-4o-mini (card admits hallucinations); LinkedIn-derived.
9. Discussed human-labelled gold sets (SkillSpan `jjzha/skillspan`, `jjzha/green`, TechWolf
   `skill-extraction-tech/house`) — **user wants US-only**, and these are EU/UK, so not used.
10. Tested **Greenhouse job board API** (no key): Airbnb 151, Stripe 718, GitLab 210 jobs, full text.
    Kept as fallback source.
11. **Dataset #3 chosen:** Kaggle `arshkon/linkedin-job-postings`. Created project structure,
    `download_data.py` (kagglehub, no login needed), downloaded 159 MB zip.
12. Profiled `postings.csv`: 123,849 rows, 7 missing descriptions, 16,021 duplicate descriptions (raw
    count; 16,320 after normalisation), median 3,435 chars, dates 2024-03-24 → 2024-04-20, 35 skill
    categories only, 387 industries, 53 states (CA 10,318, TX 8,617, NY 5,440…), 7,520 location = "United States".
13. User asked for alternatives to dropping → decided **tag, don't drop**; embed unique texts only.
    Wrote/ran `clean_postings.py`.
14. Wrote `LABELING_RULES.md` and `gold_example.xlsx` (3 worked examples: QA Tester, Senior Accountant,
    Associate Attorney).
15. Explained gold set is per posting (≈100 postings × 10–20 skills ≈ 1–2k labels, repeats allowed).
    User proposed per-sector unique lists; explained why that cannot measure recall; suggested per-sector scores instead.
16. Agreed **8 sectors + Mixed** split; rewrote `make_gold_sample.py` (stratified) and built `gold_tool.py`.
17. Teammate's `gold_draft.xlsx` (v1) reviewed: 100 unique, same quotas, but 9 duplicate ids, 17 emails /
    8 phones in text, 8/15 "IT" rows not IT, `final_skills` = draft in all rows. Copied to
    `data/gold/reference/teammate_gold_draft.xlsx`.
18. Investigated sector noise: teammate's script picked *any* IT tag; ours uses first tag, but some postings
    have a **single wrong tag** (Attorney, Statistician, Writer, Sales Technician as IT). Added `sector_fixed`.
19. Teammate's **v2** (`C:\Users\dhanu\Downloads\gold_draft_v2.csv` — ⚠️ **not copied into the repo**):
    PII masked ✅, labeled_by/notes ✅, levels rebalanced (23 blank), but 9 duplicate ids and ~10 wrong
    sectors remain (Packaging Associate/Kitting Team Lead/Audit Manager in IT; Parking Attendant/SRE in
    Finance; Ob/Gyn chair, Exec Compensation, BCBA in Sales).
20. Labelled Legal postings with the user one by one (full text shown, Claude suggests, user decides).
21. Priyanka's 50 labels (`data/gold/reference/golden-set-priyanka.txt`, on v2 postings): **~44/50 identical
    to the Claude draft**, grouped items (e.g. `databases (Oracle, Sybase)`), a duplicate item
    (`lead generation` twice), a garbled item (`Cybersecurity Frameworks Data`). She did fix several sectors.
22. User (not from law) worried about mistakes → wrote `check_gold.py`. Findings: missing *personal injury
    / general litigation* (#18), *depositions, court appearances* (#47), *immigration law, visa types, EOIR*
    (#56); `written communication` not in text for #18/#56.
23. Discussed a "top-500 skills" glossary → recommended an **open alias vocabulary linked to ESCO +
    Lightcast**, labels never restricted. Wrote `learn/skill-vocabulary-plan.html` (8 steps).
24. ESCO API test on 16 legal terms → ~half fail (see CLAUDE.md). Explained Lightcast (categories,
    extraction API, "two machines vote" pre-fill idea: Claude draft + Lightcast agree → quick accept;
    disagree → human checks). User decided to **set up Lightcast**; `.env.example` and requirements were
    updated; `src/lightcast.py` write was interrupted.

---

## 3. Gold labels done (in `data/gold/gold_labels.csv`, labeled_by = Dhanush)

| n | Title | Notes / pending fixes |
|---|---|---|
| 1 | Family Law Paralegal (Houston) | Done. Dropped my suggestions: interpersonal skills, customer service |
| 8 | IP Staff Scientist / Patent Agent (Boston) | "IP analysis" → `IP due diligence` (posting wording) |
| 17 | Legal Coordinator (Ryan Specialty) | Uses `Microsoft Office` umbrella — **app-listing rule undecided** |
| 18 | Legal Assistant (Randstad/Hanover) | Pending: add *personal injury litigation*, *general litigation*; `workflow adaptation` overlaps `adaptability` |
| 47 | Litigation Attorney (Marks O'Neill, Pittsburgh) | Pending: add *depositions*, *court appearances* (+ maybe practice areas) |
| 56 | Associate Immigration Attorney (Hirewell) | Pending: add *immigration law* (+ maybe visa types / EOIR); trait-like items |
| 71 | Health Care Litigation Attorney (LHH) | Shown; my suggestion `litigation; health care law; trial advocacy`. **Awaiting user** |
| 94 | Mid-Level Attorney (Doyle Dennis) | Not shown yet |
| 2 | Business Development Manager (EcoFlow) | Shown, skipped (Sales) — not saved |

---

## 4. Next steps (priority order)
1. **Decide the single final gold set**: ours (`gold_labels.csv`, 6 done) or teammate v2 (50 labelled but
   mostly copied drafts). Recommendation given: v2 if her 50 get a real review; otherwise ours.
2. **Ask the instructor**: is LinkedIn-derived Kaggle data OK? Is LLM-assisted (human-corrected) labelling OK?
3. Apply pending fixes to #18, #47, #56; decide the app-listing rule; label #71, #94.
4. Split remaining postings ~33 each; run `check_gold.py` after each batch.
5. Register for Lightcast → keys in `.env` → recreate `src/lightcast.py` (token via
   `https://auth.emsicloud.com/connect/token`, scope `emsi_open`; skills/extract under
   `https://emsiservices.com/skills/versions/latest` — UNVERIFIED endpoints, from memory) with disk cache.
6. Build Gemini extractor (provider-agnostic wrapper, disk cache, retry on 429, token logging) on the 100
   gold postings + a sample (~2–5k unique postings).
7. Scoring script: normalised names (lowercase, filler removal, alias table), exact + fuzzy match, P/R/F1,
   per `sector_fixed`.
8. Write `statements` table (posting_id, kind='skill', text, method) and the quality report (method,
   scores, prompts, token usage, labelling process, sector-noise finding).
9. Optional: ESCO CSV download + alias vocabulary (`learn/skill-vocabulary-plan.html`).
10. Housekeeping: `git init`, start `docs/prompt_log.md` (counts toward Claude Code usage points).

## 5. Open questions / unresolved decisions
- Final gold set: ours vs v2? Whose labels count?
- **Corpus date conflict:** older folder `C:\Master's Project\CLAUDE.md` (Sprint 1 work, 2026-09-24) says the
  corpus must be **Jan–Sep 2026** postings with an ETL in `pipeline/` (SQLite `data/postings.db`, USAJobs
  Historic, ATS boards, HN). This session uses **2024** Kaggle data. Which is the team's Sprint 2 corpus? (UNVERIFIED)
- **Lightcast access:** the older CLAUDE.md says that, since an April 2026 policy change, free self-serve
  access is nonprofit-only and capped (~50 extractions/month). If true, bulk extraction / "two machines vote"
  is not feasible; downloading the skill list may still be. (UNVERIFIED)
- App rule: list each app (Word, Excel…) vs `Microsoft Office` umbrella (recommended: list each app).
- Visa types / practice areas: separate skills or one umbrella item?
- Data contract with Section A (statements schema) not agreed yet.
- `GEMINI_API_KEY`: does the user/team have one? (UNVERIFIED)

## 6. Important numbers & paths
- Postings 123,849 · duplicates 16,320 · missing 7 · short 636 · usable 106,909.
- Gold: 100 postings, seed 42, 300–5000 chars; quotas in CLAUDE.md.
- Functions (primary tag share): Management 13.6%, Health Care 13.5%, Other 10.2%, Engineering 9.1%,
  Sales 8.8%, IT 8.6%. Experience levels (usable): Mid-Senior 35,772, Entry 29,903, not listed 26,844,
  Associate 8,694, Director 3,309, Internship 1,288, Executive 1,099. 69,061 unique titles.
- Files outside the repo: `C:\Users\dhanu\Downloads\gold_draft_v2.csv` (teammate v2), old project
  `C:\Master's Project\`, user profile `~/.claude/CLAUDE.md`, old memory
  `~/.claude/projects/C--Users-dhanu/memory/masters-capstone-project.md` (partly outdated).

## 7. Memory vs repo discrepancies found while writing this
- `src/lightcast.py` does not exist (planned in chat, write interrupted).
- No `.env` file exists yet (only `.env.example` with variable names).
- `docs/sprint2-plan.*` still describe USAJOBS, not the Kaggle dataset now in use.
- `README.md` setup is correct but does not mention the gold tools.
- Teammate v2 file was analysed in chat but never copied into `data/gold/reference/`.
