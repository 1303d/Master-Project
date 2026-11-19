# Skills side for the JD builder — guide for deployment (Priyanka)

The skills side is loaded into Supabase (2026-11-18). This page lists what is there, how to read it, and the rules to
keep. Background: [data_model.md](data_model.md) (ER diagram) and [HANDOFF.md](HANDOFF.md).

## Connection
- Postgres on Supabase. The connection string is `SUPABASE_DB_URL` in the secrets file
  (`%USERPROFILE%\secrets\taxonomy.env`, loaded by `src/env_file.py`). In Docker, pass it as an environment variable
  or a secret. **Never put it in the image, the repo or logs.**
- Schema **`public`** = the current data (schema v2). Schema **`archive_v1`** = the old Sprint 3–4 v1 tables (moved,
  not dropped). Do not build on archive_v1.
- **Row-level security is ON for every table, with no policies.** The DB URL (service role) can read everything; the
  Supabase anon / authenticated API keys can read nothing. If the app must use the REST API with the anon key, add
  read-only policies for the views it needs (ask first). All views are `security_invoker`.

## Tables (public)
| table | rows | what it is |
|---|---|---|
| `postings` | 2,000 | posting_id, sector (AI/Data, IT, Legal), role_group (13), task_role_group, title. No description, no company. |
| `skills` | 10,954 | canonical_skill_id (stable), display_label, mention_count, posting_count, kind (tool / concept), tree (Concept / Tools / Noise), cross_sector |
| `skill_statements` | 39,821 | one extracted skill per posting with `evidence_masked`; links posting → skill |
| `entity_resolution` | 12,053 | raw skill name → canonical_skill_id (how names were merged) |
| `reference_links` | 10,954 | ESCO / O*NET link per skill (verdict known_skill / trait / new_candidate) |
| `topics` | 481 | 296 concept topics + 185 tool nodes (vendor families, reference categories, Other tools) |
| `topic_membership` | 10,151 | skill → topic; `low_confidence = true` for 911 "noise" skills shown in their nearest topic |
| `hierarchy` | 481 | topic → l2 / l3 / l4 (concept tree, or Tools: route / parent family / Tools) |
| `skill_relations` | 25,021 | same_as, product_of, related_to, is_a — **status `draft`** (two design decisions still open) |

## Views for the JD builder
| view | rows | columns | use |
|---|---|---|---|
| `v_title_to_role` | 1,270 | title_norm, sector, role_group, task_role_group, n_postings | normalise a job title to a role (lower-cased, spaces collapsed; most common role per title) |
| `v_role_skill_frequency` | 15,352 | sector, role_group, canonical_skill_id, display_label, kind, tree, cross_sector, n_postings, n_role_postings, share | "skills for this role", with n |
| `v_skill_evidence` | 39,821 | canonical_skill_id, display_label, sector, role_group, posting_id, snippet | example phrases from postings (≤ 240 chars) |
| `v_related_suggestions` | 7,416 | source_skill_id, source_label, sector, target_skill_id, target_label, score, rank | "also consider" (≤ 5 per skill and sector, one hop) |
| `v_vendor_families` | 1,487 | family_id, family_name, parent_family_id, parent_family_name, canonical_skill_id, display_label, mention_count | group tools by vendor (e.g. Microsoft → Azure, Excel, Power BI) |

Example queries:
```sql
-- top 15 skills for a role, with n
select display_label, kind, n_postings, n_role_postings, share
from v_role_skill_frequency where sector = 'IT' and role_group = 'security'
order by n_postings desc limit 15;

-- 3 evidence snippets for one skill in one sector
select snippet from v_skill_evidence
where canonical_skill_id = 'SK...' and sector = 'IT' limit 3;

-- suggestions for one skill
select target_label, score from v_related_suggestions
where source_skill_id = 'SK...' and sector = 'IT' order by rank;
```

## Rules the app must keep
1. **Privacy:** snippets have contacts masked and the posting's company name replaced by "[company]". Do not join
   back to raw posting text or company names, and do not show posting_id to end users.
2. **No Lightcast names:** none are in the database; do not add them.
3. **Low-confidence rows:** `topic_membership.low_confidence = true` rows are display hints only. Label them as
   uncertain in the UI.
4. **Relations are drafts:** use `v_related_suggestions` as suggestions, never as facts. Keep the guards (one hop,
   ≤ 5, same sector).
5. **Generic skills rank high** in `v_role_skill_frequency` (communication, collaboration). For a JD, show tools and
   role-specific concepts first (filter `kind`, or sort by share relative to all roles), or show soft skills apart.

## Reload (if the data changes)
`python scripts/load_supabase_v2.py --dry-run` (local checks), then without `--dry-run` into an **empty** `public`;
then run `sql/views_v2.sql`. The loader refuses to write into a non-empty `public`.

## Open items that may change the data
- skill_relations decisions (ESCO broader → is_a? related_to hub filter) — see `docs/skill_relations_plan.md`.
- The initiative → tasks → skills path is paused until after Friday's meeting (not in the database yet).
