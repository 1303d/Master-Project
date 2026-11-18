# Skill relationships — plan (2026-11-18, not run yet)

Input = the final Sprint 3–4 run (new base after entity resolution, `data/processed/sprint3_batch3s_2026-11-18/FINAL_RUN.json`):
10,954 skills, 343 topics, 2,000 postings (AI/Data, IT, Legal). Script: `scripts/skill_relations.py --dry-run` (free
parts only; the LLM step is only projected). Draft outputs (local, gitignored): `<run>/relations_draft/`.

## Relation types

| type | meaning | direction | source | score |
|---|---|---|---|---|
| `same_as` | two names, one skill | name → canonical | entity resolution (`canonical_er/entity_resolution.csv`) | 1.0 |
| `product_of` | weak → strong: a product/feature of a platform (EKS → AWS) | part → platform | 1. vendor name pattern, 2. LLM for the rest | 1.0 (pattern) / LLM |
| `related_to` | used together in the same postings | A → B (directed) | within-sector co-occurrence | P(B \| A) |
| `is_a` | skill belongs to a topic; topic to L2 → L3 → L4 | child → parent | HDBSCAN topics + Ward hierarchy (+ ESCO broader, see below) | 1.0 |

## Rules
- **same_as:** every merged name → its canonical skill (885 edges). Held groups (176) get no edge until reviewed.
- **product_of, free sources first:**
  - Name pattern: the skill starts with a vendor prefix and the vendor platform is itself a skill ("azure ad" → azure,
    "aws lambda" → aws, "amazon redshift" → aws). Vendor list in the script (aws/amazon, azure, google cloud/gcp, sap,
    oracle, salesforce, ibm, cisco, vmware, adobe, apache, atlassian, servicenow, snowflake, databricks, red hat, palo alto).
  - Reference broader/narrower: ESCO `broaderRelationsSkillPillar` between two skills linked exactly / normalised.
    **Dry-run finding:** these are *is_a* (category) links, not product_of (c# → computer programming), and some are
    wrong (microsoft access → sql). **Proposal: store them as `is_a` with evidence_source `esco_broader`, not product_of.**
  - LLM (claude-sonnet-5-5, Batch, cached) only for the remaining **tool-type** skills (linked to O\*NET software, or an
    acronym label) that no free edge covers: name + 2 evidence quotes → parent product/platform or `none` if unsure.
    The answer must match an existing skill (exact / normalised), else no edge.
- **related_to:** per sector, binary skill × posting; edge A → B if **≥ 3 shared postings and P(B|A) ≥ 0.3**; store
  direction, score = P(B|A), sector, shared count in evidence_source.
  **Dry-run finding:** generic hub skills dominate the targets (communication, collaboration, problem solving).
  **Proposal (decide before running):** also require lift = P(B|A) / P(B) ≥ 1.5, or exclude library-3s
  cross-sector skills as targets.
- **Guards when the product uses the graph** (query time, not storage): one hop only; max 5 suggestions per skill;
  same sector / role only.
- Method C clusters (`canonical_er_c03/`, `c05/`) = stable but type-mixed → candidate **skill bundles** for suggestions;
  not part of the taxonomy.

## Output table
`skill_relations(source_skill_id, target_skill_id, relation_type, score, sector, evidence_source)`.
IDs = `canonical_skill_id` (SK + sha1(name)[:10]); for `is_a` the target is a topic / hierarchy ID (T0123, L2_019 …).

## Dry-run counts (free parts, 2026-11-18)

| type | edges |
|---|---|
| same_as | 885 |
| product_of (name pattern) | 363 |
| product_of → is_a (ESCO broader) | 96 |
| related_to (all) | 13,868 (AI/Data 6,619 / IT 5,154 / Legal 2,095) |
| related_to after max-5 per skill and sector | 7,416 |
| is_a (skill → topic, topic → L2 → L3 → L4) | 8,790 |

Shared postings in related_to edges: median 4, 75% ≤ 6 (thin evidence; the ≥ 3 bar is the binding filter).

**LLM product_of (projected, not submitted):** 1,974 tool-type skills, 1,867 not covered by free edges → 75 requests
(25 skills each), **projected $0.68** at 1,500 output tokens/request (ledger-based, as for ER). Spend now ~$20.29 of $25.

## Review
`<run>/relations_draft/relations_sample_50.xlsx`: 50 random edges (seed 42; 10 same_as, 15 product_of, 25 related_to),
column `check` = correct / wrong.

## Open decisions before running
1. ESCO broader → `is_a` (proposed) or drop.
2. related_to hub filter: lift ≥ 1.5, exclude cross-sector targets, or keep as is.
3. Go for the LLM product_of step (~$0.68)?
