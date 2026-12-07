# Backend serving design (draft, 2026-12-05)

Status: **design only**. Nothing here is built yet. Branch `feature/backend-serving` (from `origin/main` 647517c).
It builds on what exists on `main`, `feature/task-taxonomy` and `feature/skill-stability`.
Every number names its source file. Numbers from other branches are read there, not copied into this branch.

Contents: 1 inventory · 2 layers and versions · 3 facts · 4 statistics · 5 app state · 6 sections per request ·
7 endpoints · 8 privacy · 9 runtime rules · 10 hardening · 11 tests to build · 12 gaps · 13 merge plan.

---

## 1. Inventory of the current Supabase schema

### 1.1 How this was checked
- **Live database: not reachable on 2026-12-05.** A read-only connection (`default_transaction_read_only=on`)
  with `SUPABASE_DB_URL` failed. The Supabase pooler answered `FATAL: (ENOTFOUND) tenant/user ... not found`.
  This usually means the project is **paused or deleted**. Dhanush must check the Supabase dashboard (gap G1).
- So the inventory comes from the files that created the database:
  - `sql/schema_v2.sql` (9 tables), `sql/views_v2.sql` (5 views): schema `public`.
  - `old/sql/supabase_schema.sql`, `old/sql/taxonomy_schema.sql`, `old/sql/taxonomy_versions_schema.sql`: the v1
    objects that were moved to schema `archive_v1` on 2026-11-18 (`docs/HANDOFF.md`, line 16).
  - Row counts: `python scripts/load_supabase_v2.py --dry-run` on 2026-12-05 (builds the tables locally, writes
    nothing). They equal the counts in `docs/for_priyanka.md` (load of 2026-11-18).

### 1.2 Schema `public` (schema v2, current)
RLS is enabled on every table with **no policies** (`sql/schema_v2.sql`, lines 100-108). Only the service-role DB URL can read.
All views are `security_invoker` (`sql/views_v2.sql`). Writer for all 9 tables: `scripts/load_supabase_v2.py` (one shot;
it refuses to run when `public` is not empty).

| object | kind | key | rows | layer | flag |
|---|---|---|---|---|---|
| `postings` | table | posting_id | 2,000 | fact | holds two role vocabularies (`role_group`, `task_role_group`) |
| `skills` | table | canonical_skill_id (+ unique skill_key) | 10,954 | fact | **mixed**: `mention_count`, `posting_count`, `cross_sector` are statistics |
| `skill_statements` | table | statement_id; FK posting, skill | 39,821 | fact | `evidence_masked` = masked text (privacy rule applies) |
| `entity_resolution` | table | raw_name; FK skill | 12,053 | fact (lineage) | |
| `reference_links` | table | (canonical_skill_id, source) | 10,954 | fact | |
| `topics` | table | topic_id; self-FK parent_family | 481 | fact | **mixed**: `n_members` is a statistic |
| `topic_membership` | table | (skill, topic) | 10,151 | fact | `low_confidence` only; no strength/label yet (skill-stability) |
| `hierarchy` | table | topic_id | 481 | fact | partly **duplicated** by `skill_relations` `is_a` rows |
| `skill_relations` | table | (source, target, type, sector) | 25,021 | fact (draft) | **mixed**: facts (`same_as`) and suggestions (`related_to` with score); all `status = draft` |
| `v_title_to_role` | view | - | 1,270 | statistic (computed on read) | |
| `v_role_skill_frequency` | view | - | 15,352 | statistic (computed on read) | **duplicate** of the planned `role_skill_stats`; no flip test, no minimum n |
| `v_skill_evidence` | view | - | 39,821 | fact view | |
| `v_related_suggestions` | view | - | 7,416 | statistic (suggestions) | |
| `v_vendor_families` | view | - | 1,487 | fact view | |

View row counts come from `docs/for_priyanka.md` (2026-11-18). They could not be re-counted (the database was not reachable).

There is **no task-side table** in Supabase yet, **no app-state table**, and **no taxonomy version** column.

### 1.3 Schema `archive_v1` (moved, not dropped)
Created by `old/sql/*.sql`. Written by `old/src/load_supabase.py`, `src/load_taxonomy.py` (v1) and `old/app/server.py`
(review queue, pipeline status; it read **and wrote** the database).

| group | objects | layer | flag |
|---|---|---|---|
| raw data | `postings` | fact | **privacy: has `description`, `company`, `url`, `location`** (`old/sql/supabase_schema.sql`, lines 8-19) |
| extraction | `skill_statements`, views `statements`, `current_statements` | fact | superseded by public |
| v1 taxonomy | `skill_aliases`, `skill_embeddings`, `skill_library`, `skill_links`, `library_links`, `topics`, `skill_topics`, `cluster_runs`, `run_clusters`, `taxonomy_topics`, `taxonomy_topic_membership`, `taxonomy_topic_hierarchy`, `taxonomy_library_links`, `skill_relations`, view `active_skill_topics` | fact + statistic | superseded by public; two topic systems side by side |
| app / ops state | `review_decisions`, `skill_member_review`, `pipeline_runs`, `pipeline_events` | app state | **mixed** into the data schema |

The exact column lists come from `old/sql/*.sql`. Live row counts are unknown until the database is reachable.

---

## 2. Layers and versions

Three layers, and nothing mixed:

| layer | changes when | written by | read by |
|---|---|---|---|
| **FACTS** | a new pipeline build | the loaders (offline) | build script, API |
| **STATISTICS** | a new build, or a new threshold version | ONE build script (offline) | API |
| **APP STATE** | users act | the API only | API |

- `taxonomy_versions(taxonomy_version pk, built_at, skill_run, task_run, onet_config, row_policy, thresholds_sha256, status draft|active|retired, notes)`.
  - Every fact and statistic table carries `taxonomy_version`.
  - Exactly one version is `active`.
  - The API reads the active version, unless an admin asks for another.
- Facts from the files are loaded with their IDs unchanged. Statistics are **never** computed in the API.
- One config file holds every threshold: `config/serving_v1.yaml`. The build script copies its sha256 into
  `taxonomy_versions`. Proposed keys:
  - `common_share: 0.25` (provisional, confirmed by Dhanush).
  - `min_postings_cell: 30`.
  - `link_min_support: 5`, `link_min_lift: 1.0`, `link_stable_share: 0.90`.
  - `borderline_flip_rate: 0.10`.
  - `optional_floor: 0.05` (skill-stability; pending).
  - `top_groups: 10`, `representatives: 3`.
  - `match_model: bge-small@5c38ec7c`.

---

## 3. FACTS

| table | key | from (source of truth) | notes |
|---|---|---|---|
| `postings`, `skills`, `skill_statements`, `entity_resolution`, `reference_links`, `topics`, `topic_membership`, `hierarchy`, `skill_relations` | as in 1.2 | `scripts/load_supabase_v2.py` | Unchanged, plus `taxonomy_version`. Move the statistic columns (`mention_count`, `posting_count`, `cross_sector`, `n_members`) to statistics (gap G6). |
| `skill_topic_membership` | (skill, topic) | `feature/skill-stability`: `reports/stability/2026-11-27-membership/skill_topic_membership.csv` | `strength`, `label` (core >= 0.7, edge 0.4-0.7, loose < 0.4), `best_alt_topic`, `suggested_move`. Replaces `topic_membership.low_confidence`. Noise skills (label -1) get no topic row; they stay reachable through links and search. |
| `tasks` | group_id (unique task) | `feature/task-taxonomy`: `data/processed/tasks_v1/tasks.csv` | 16,777 unique tasks (`reports/task_taxonomy/tasks_v1/metrics.json`, `dedup.unique_tasks`). Columns: verb, canonical_key, representative wording, n_mentions, n_postings. |
| `task_mentions` | task_statement_id | `data/processed/tasks_v1/task_mentions.csv` | 22,337 usable rows under row policy v1.1 (`row_policy_metrics_v1_1.json`). Evidence text is masked before load, using the same rule as skill evidence. Blocked rows are not loaded. |
| `task_onet_map` | (group_id, role_group, rank) | `data/processed/tasks_v1/task_onet_map.csv` | Frozen V8 config (`data/task_extraction/onet_mapping_v3_manifest.json`). Top-3 IWAs, with DWA and GWA. O*NET 31.0, CC BY 4.0 (`docs/onet_attribution.md`). |
| `task_skill_links` | (task_statement_id, skill_id) | `data/processed/tasks_v1/task_skill_links.csv` | Within-posting links only: 59,313 explicit and 446,872 posting links; 0 leave their posting (`metrics.json`, `task_skill`). |
| `task_groups` | task_statement_id | `data/processed/tasks_v1/task_groups.csv` | Group = the frozen V8 top-1 IWA (Option A, chosen in `reports/task_taxonomy/tasks_v1_groups/metrics.json`). 255 groups. |
| `onet_iwas` | iwa_id | O*NET 31.0 `GWAs to IWAs to DWAs.txt` | IWA, DWA and GWA names, for labels. |

Task families (`tasks_v1_families`) are **not** loaded: they failed stability (median Jaccard 0.39,
`reports/task_taxonomy/tasks_v1_families/metrics.json`).

---

## 4. STATISTICS (keyed by `taxonomy_version`; built by one script)

One build script, `scripts/build_serving_stats.py` (to write). It reads the facts, reads `config/serving_v1.yaml`, and
writes all tables below in one transaction. It is deterministic: fixed seeds, sorted inputs.

| table | key | content | source today |
|---|---|---|---|
| `role_skill_stats` | (version, role_group, seniority, skill_id) | n_postings, n_found, share, level (`role_seniority` / `role`), flip_rate, borderline, tag (common / optional / -) | `feature/task-taxonomy`: `data/processed/tasks_v1/role_skill_stats_fallback.csv` (fallback) and `feature/skill-stability`: `reports/stability/2026-12-03-flip/requirements_flip.csv` (role level). **Two implementations; merge into one** (gap G4). |
| `role_group_stats` | (version, role_group, seniority, iwa_id) | the same columns, for IWA groups | `data/processed/tasks_v1/role_group_stats.csv` |
| `role_group_skill_stats` | (version, role_group, seniority, iwa_id, skill_id) | support, lift, stable, group_postings, shown | `data/processed/tasks_v1/role_group_skill_stats.csv` (Part 1 of 2026-12-05) |
| `group_skill_stats` | (version, iwa_id, skill_id) | the same, across roles | `data/processed/tasks_v1/group_skill_stats.csv` |
| `group_representatives` | (version, role_group, iwa_id, rank) | group_id, real wording, mentions, postings (rank <= 3) | `data/processed/tasks_v1/group_representatives.csv` |
| `title_to_role` | (version, title_norm) | role_group, n_postings | today the view `v_title_to_role` |

Seniority fallback: a role x seniority cell with < 30 postings uses its role group's rows, with `level = 'role'`.
- 28 of 72 cells keep their own stats, and 342 postings use the fallback (`reports/task_taxonomy/tasks_v1_families/metrics.json`, `fallback`).
- `contracts` (10 postings) is below 30 even at role level. It shows no "common" line.

Measured facts to show next to the statistics:
- Cross-role group x skill: 300 pairs pass the display rule (`tasks_v1_groups/metrics.json`).
- Role-specific: 112 pairs at role level. Median top-10 coverage is 0.2 role-specific vs 0.8 cross-role
  (`tasks_v1_groups/role_links_metrics.json`).

---

## 5. APP STATE

All app-state tables live in schema `app`. They are written only by the API.

| table | key | columns |
|---|---|---|
| `org_settings` | org_id | company_standard_skills (skill_id list), pay_bands (role_group x level -> min/mid/max, currency, source), defaults |
| `users` | user_id | org_id, email, display_name, created_at |
| `user_roles` | (user_id, role) | role in `hiring_manager`, `hr`, `ta`, `admin` |
| `requisitions` | req_id | org_id, owner (HM), title, role_group, seniority, taxonomy_version (pinned at create), status, timestamps |
| `requisition_status_log` | (req_id, at) | from, to, by, note |
| `requisition_items` | item_id | req_id, kind (`task` / `skill`), ref_id (iwa_id or skill_id), source (`posting_data` / `company_standard` / `added_by_user`), linked_group_ids, reason, position |
| `intro_requests` | intro_id | req_id, candidate_ref, requested_by, status (requested / consented / declined / expired), timestamps |
| `consent` | (person_ref, scope) | given_at, withdrawn_at, scope (`recognition_visible_to_hr`, `name_visible_to_hm`) |

Requisition status flow (the API refuses other moves):
`Draft -> With HR -> Approved -> Sent to TA -> Posted`. A requisition can also go `Draft / With HR / Approved -> Filled internally`.
HR can send it back from `With HR` to `Draft`. The tasks and skills can be edited only in `Draft`.

---

## 6. Sections computed per request (never stored)

Input: role_group, seniority, the chosen IWA groups, and the org. Thresholds come from `config/serving_v1.yaml`.

1. **tasks list.** The role's IWA groups from `role_group_stats`, by share.
   - A group with share >= `common_share` is marked **"common"**. Its flip test result shows as "borderline" when it applies.
   - Each group shows up to 3 representative wordings (`group_representatives`), with mention counts.
2. **needed_for_tasks.** For the chosen groups, `role_group_skill_stats` rows with `shown = true`.
   - When the role-specific table has none, show the cross-role `group_skill_stats` rows, labelled "across roles".
   - Reason: role-specific coverage is low (median 0.2).
3. **common_for_role.** Skills with share >= `common_share` and n_postings >= 30 (cell, or role after fallback), minus `needed_for_tasks`.
4. **company_standard.** `org_settings.company_standard_skills`, minus the two sections above.
5. **added_by_user.** `requisition_items` with source `added_by_user`.

Every item carries `provenance` (`real_pipeline` or `sample`), `n`, `share` and `borderline`. Anything not measured shows **"Pending"**.

---

## 7. Endpoints

All endpoints need a server-side session. Responses carry `taxonomy_version` and `provenance`.

| endpoint | request | response | reads | privacy rule |
|---|---|---|---|---|
| `GET /users/me` | - | user, org, roles | `users`, `user_roles` | own record only |
| `POST /roles/match` | `{title, sector?}` | top-3 role groups, score, n_postings | `title_to_role`; local bge-small vectors of the titles | no posting IDs returned |
| `GET /roles` | `?sector=` | role groups, n_postings, seniority cells and their level | `postings` aggregates (via stats) | counts only |
| `GET /roles/{id}/tasks?seniority=` | role, seniority | tasks list (section 6.1) | `role_group_stats`, `group_representatives`, `onet_iwas` | wordings are model-written tasks; no evidence text |
| `POST /tasks/match` | `{text, role_group?}` | top-5 IWA groups, score | local bge-small vectors of IWA names and representative wordings | the input text is not stored |
| `POST /requirements/suggest` | `{role_group, seniority, iwa_ids[], req_id?}` | sections 6.2-6.5 | `role_group_skill_stats`, `group_skill_stats`, `role_skill_stats`, `org_settings`, `requisition_items` | org-scoped |
| `GET /skills/{id}/why?role=` | skill, role | n, share, borderline, linked groups, up to 3 evidence snippets | `role_skill_stats`, `role_group_skill_stats`, `v_skill_evidence` | snippets masked; no posting_id, no company |
| `GET/POST/PATCH /requisitions` | list / create / update or status move | requisition + items | `requisitions`, `requisition_items`, `requisition_status_log` | HM: own; HR: org; TA: only `Sent to TA` and later |
| `GET /recognition/summary?req=` | req | internal-recognition summary for the req's skills | recognition source (none yet: `sample`) | **never to TA**; HM sees Candidate A-C; HR sees names only with consent |
| `GET /candidates?req=` | req | internal candidates, match on tasks/skills | candidate source (none yet: `sample`) | as above |
| `POST /intro-requests` | `{req_id, candidate_ref}` | intro request | `intro_requests`, `consent` | the name is revealed only after consent |
| `GET /pay-bands?role=` | role, level | band | `org_settings.pay_bands` | HR + HM; `Pending` when not set |
| `GET /engagement?req=` | req | engagement metrics | none yet | `sample` + `Pending` |

---

## 8. Privacy in the API

- **TA** never gets recognition fields (`/recognition/*`, candidate match scores, intro data). The API strips them; the UI cannot ask for them.
- **Hiring manager** sees internal candidates as "Candidate A", "Candidate B", "Candidate C" until the person consents (`consent.name_visible_to_hm`).
- **HR** sees names only of people who opted in (`consent.recognition_visible_to_hr`).
- Postings: no description, no company, no posting_id to end users. Evidence only as `evidence_masked` (company -> "[company]", contacts masked).
- No Lightcast names anywhere (CLAUDE.md rule).
- `archive_v1.postings` holds raw descriptions and companies. The API never reads `archive_v1` (gap G2).

## 9. Runtime rules
- **No clustering and no LLM call per request.** Everything comes from facts and statistics.
- Only `/roles/match` and `/tasks/match` run one small local embedding: bge-small, pinned revision. Its vectors for titles, IWA names and representative wordings are built offline and stored with the version.
- Thresholds come only from `config/serving_v1.yaml`, through `taxonomy_versions`.

## 10. Hardening
- A role `app_reader` (SELECT on the active facts and statistics only) and `app_writer` (schema `app` only). The API uses these, never the owner.
- RLS on every table, with explicit policies per role. Org isolation on all `app` tables (`org_id = current org`).
- `REVOKE ALL` from `anon` and `authenticated` on `public`, `app` and `archive_v1`. The Supabase REST keys are not used.
- The DB URL is a server-side secret only (env / secret store). Never in the image, the repo, logs or the browser.

---

## 11. Tests to build later
1. **Label -1 is never shown as a group.** No skill topic -1, and no one-task family, appears as a group in any response.
2. **Noise skills stay reachable.** Every skill with topic label -1 can be found through `/skills/{id}/why`, links and search.
3. **Paraphrase test.**
   - Title rewordings and duty rewordings must give the same role / IWA groups.
   - Use real paraphrases from the dedup groups (`dedup_near_merges.csv`), plus a **control set** of different duties that must give different answers.
4. **Version drift test.** Between two `taxonomy_version`s, report the changed "common" items, the moved IWA groups and the changed links, and fail above a set limit.
5. **Diversity check.** A suggestion list is not dominated by one topic, vendor family or GWA (cap per family). Report it per role.
6. **Privacy tests.** TA responses have no recognition fields. HM sees no names before consent. No posting_id, company or unmasked contact appears in any response.
7. **Threshold test.** Changing `config/serving_v1.yaml` changes `thresholds_sha256` and needs a new version.

---

## 12. Gaps, in priority order
1. **G1 Database not reachable.** The pooler says "tenant not found" (2026-12-05). Check whether the project is paused or deleted. If it is deleted, reload `public` from `scripts/load_supabase_v2.py` (the full CSV export backup is listed in `docs/HANDOFF.md`, line 104).
2. **G2 Raw posting text in `archive_v1.postings`.** Drop the archive, or revoke all access to it, before any app uses the database.
3. **G3 No versioning.** Add `taxonomy_versions` and the `taxonomy_version` columns before the first task-side load.
4. **G4 Two skill flip tests.**
   - `feature/skill-stability` (`src/requirements_tags.py`): role level, seed 20261203, borderline = flip_rate **>= 0.10**, Core/Optional tags.
   - `feature/task-taxonomy` (`src/task_taxonomy/full_v1.py`): role x seniority with fallback, seed 20261205, stable = flip_rate **<= 0.10**.
   - They disagree at exactly 0.10. Merge them into one module with one definition and one seed.
5. **G5 Cut-offs are provisional.** Skill Core 0.25 (skill-stability) and IWA-group "common" 0.25 (task-taxonomy) both wait for Dhanush. The Optional floor 0.05 is pending too.
6. **G6 Mixed tables.** Move the statistic columns out of `skills` and `topics`. Split `skill_relations` into facts (`same_as`, `is_a`) and suggestions (`related_to`). Remove the `is_a` / `hierarchy` duplicate.
7. **G7 Role-specific links are sparse.** Median top-10 coverage is 0.2 (vs 0.8 cross-role). The API shows the cross-role fallback with a label. More postings per role would help.
8. **G8 No app-state tables or auth.** Build schema `app`, the roles and RLS (sections 5 and 10).
9. **G9 No real data** for recognition, candidates, pay bands and engagement. Use `sample` + `Pending` until a source exists.
10. **G10 Stale deploy doc.** `docs/for_priyanka.md` names the old secrets path (`%USERPROFILE%\secrets\taxonomy.env`). Resolved 2026-12-07: environment variables first, then `%USERPROFILE%\secrets	axonomy.env`; a `.env` in a repo folder is ignored (`src/env_file.py`, CLAUDE.md).
11. **G11 Build script.** `scripts/build_serving_stats.py` and `config/serving_v1.yaml` do not exist yet.

## 13. Merge plan

Branches (state on 2026-12-05):
- `feature/task-taxonomy`: 143 files changed vs `main`.
- `feature/skill-stability`: 382 files changed (mostly report artifacts).
- `feature/backend-serving`: this doc only.

`git diff --name-only` shows **no file changed by both feature branches**.

Steps:
1. Create `integration/2026-12` from `origin/main`.
2. Merge `feature/skill-stability` (reports, the membership and flip code). Run the tests.
3. Merge `feature/task-taxonomy`. Run the tests and verify the frozen manifests (extraction v3.1 / v3.1.1, O*NET v3).
4. Merge `feature/backend-serving`.
5. Resolve G4 (one flip module) in the integration branch, as its own commit.
6. Run the full suite twice. One test (`test_migration_during_concurrent_appends_loses_no_row`) is timing-sensitive: it failed in 2 of 7 full-suite runs on 2026-12-05 and passed on re-run.
7. Open a pull request `integration/2026-12 -> main`. Merge only after review.

Conflict risks:
- **Ledger rewrite.** `feature/task-taxonomy` rewrites `data/eval/spend_ledger.csv`:
  - It adds an `event_id` column (3,907 -> 3,937 lines).
  - It adds `data/eval/spend_ledger_key2.csv` and changes `scripts/spend_tracker.py` / `scripts/spend_keys.py`.
  - Anything that appends to the old ledger format on `main` before the merge will conflict, or will write rows without `event_id`.
  - Rule: no paid run on `main` until the merge. After it, check the ledger totals are unchanged (`data/eval/SPEND.md`).
- **Uncommitted edits in `C:\master`** (main worktree): `.gitignore`, `src/env_file.py`, `CLAUDE.md` and `data/eval/LOG.md` are modified but not committed. `feature/task-taxonomy` also changes `.gitignore` and `src/env_file.py`. Commit or stash them first, then compare them with the branch versions.
- **`.gitattributes`** (new on task-taxonomy) marks the frozen files `-text`. Check after the merge that the manifest hashes still verify.
- **Large artifacts** on `feature/skill-stability` (`reports/stability/2026-11-27-sweep/runs/*.npz`): decide whether to keep them in git or move them to the data share before merging to `main`.
