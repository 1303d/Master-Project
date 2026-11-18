# Sprint 4 review applied (2026-11-06)

Inputs: `final_review_decisions.csv` (156 rows) and `mixed_topics_final_decisions.csv` (51 topics; it wins for
those topics). No conflicts were found between the two files. Dev data only; no gold or test postings were read.

**Provenance and limits.** All review decisions were AI-assisted (Gemini, GPT, Claude); Dhanush approved them as
the delegated reviewer. The human agreement check on the 10 shared rows was **not done**, so reviewer agreement is
not measured. Two choices after the review were Dhanush's: T0282's name and the library branch.

Scripts: `src/apply_review.py` (steps 1–3), `src/rebuild_hierarchy.py` (steps 4–5), `src/load_sprint4_taxonomy.py`
(step 7), and the new schema `sql/taxonomy_versions_schema.sql`.

## 1. Decisions applied

| Topic action | Topics |
|---|---:|
| KEEP (no member change) | 33 |
| RENAME / KEEP_RENAME | 3 / 8 (+ T0282) |
| SPLIT_COMPLETED_FOR_REVIEWED_MEMBERS | 8 |
| DISSOLVE_AND_REDISTRIBUTE | 10 |
| RESCUE_AND_REDISTRIBUTE | 2 |
| REMOVE_FROM_HIERARCHY (T0328, T0299, T0301, T0172; T0026 as not_a_skill) | 5 |
| REMOVE_PARENT_PENDING_MEMBER_REASSIGNMENT (T0313) | 1 |
| REINSTATE (T0293) | 1 |
| EXCLUDED_MEMBER_REVIEW_PENDING (look-alikes, stay out) | 22 |
| NO_CHANGE (T0057 stays excluded) | 1 |

Groups: 29 keep, 4 rename. Misfits: 30 move_to.

**Leaf set:** 335 → 330. Removed T0026, T0172, T0299, T0301, T0313 and T0328; reinstated T0293 "Sewing Techniques".

**Renames:** 20 applied (list in `step1_3_summary.json`). The two pending renames:
- **T0070** → "Construction, Safety and Environmental Regulations": **applied**. The full member list supports it:
  8 of 32 members are environmental (EPA permits, EPA regulations, environmental permits, water treatment
  regulations, regulated and non-regulated waste, EPA, Pasteurized Milk Ordinance).
- **T0282**: "Quality Management Standards" was **not supported**. Its members include ISO 14001/14000
  (environmental), 17025 (labs), 10993 (biocompatibility) and 11783 (tractor electronics). Dhanush chose
  **"Management System Standards"** instead. ISO 10993 (→ T0116) and ISO11783 (→ T0343) are DESTINATION_CANDIDATE,
  noted as technical standards, not management systems.

## 2. Member status table (`skill_member_review.csv`, 3,859 rows, 116 topics; nothing deleted)

| Status | From a review decision | From the full-membership check | Total |
|---|---:|---:|---:|
| STAYS | 25 | 2,082 | 2,107 |
| MOVE_CONFIRMED | 123 | 0 | 123 |
| DESTINATION_CANDIDATE | 65 | 695 | 760 |
| KNOWN_SKILL_OR_TOOL | 13 | 0 | 13 |
| NOT_A_SKILL_CANDIDATE | 8 | 0 | 8 |
| EXTRACTION_ERROR_CANDIDATE | 1 | 0 | 1 |
| MANUAL_REVIEW | 847 | 0 | 847 |

How the routing notes were read: a target with no qualifier = MOVE_CONFIRMED. "conditional", "candidate", "if",
"or", "provisional", "after" or "check" = DESTINATION_CANDIDATE. "candidate pool" = KNOWN_SKILL_OR_TOOL. "misfit
list", "held", "context check" or "manual review" = MANUAL_REVIEW. All members of the 22 look-alike topics are
MANUAL_REVIEW (member status is Sprint 5 work). Every sentence and its reading is in `parse_log.csv`; all member
names matched. Each row keeps the skill's posting IDs (`posting_ids`, `n_postings`). Nothing was rejected.

## 3. Full-membership check (`membership_check.csv`)

The review saw 10 members per topic. The 116 touched topics have 3,859 members, and 2,777 of them were not seen in
the review. For the 2,228 unseen members of topics that stay in the hierarchy:
- 146 are closer to another topic's centroid. They are DESTINATION_CANDIDATE, with the nearest topic as target.
  None were moved.
- 1,218 have their own topic's (new) name as their closest topic name. Names are embedded with bge-small, the same
  model as the skills.

Unseen members of topics that leave the hierarchy are DESTINATION_CANDIDATE (nearest leaf):
- **T0172** (58 members, 48 unseen): most are noise (adjustment, After Effects, ambulation, Intune, …). None is
  nearest to T0202, so none qualifies under "T0202 if manufacturing"; each one's cosine to T0202 is in the note.
- **T0313** (20 members, 10 unseen): there is **no coherent IT-installation subgroup**. Only hardware and software
  installation are IT, and both are already routed. The unseen members are trade installations (drywall, flooring,
  fixture, handhole, vault, auto glass, …). So T0313 was removed as decided. A "Trade Installation" topic is a
  possible Sprint 5 item.
- **T0026** (100 members, 95 unseen): the nearest topic is mostly T0070 (49). The state/federal variants are
  MANUAL_REVIEW, as the decision says.

Kept cores, with all members (members / unseen / unseen closer to another topic / unseen fitting the new name):

| Topic | Members | Unseen | Closer elsewhere | Fit name | Finding |
|---|---:|---:|---:|---:|---|
| T0268 Cycle Time Analysis | 12 | 2 | 0 | 1 | core holds |
| T0183 Production Planning | 27 | 17 | 1 | 13 | core holds |
| T0205 Subcontractor Management | 25 | 21 | 1 | 14 | core holds, but ~12 "line/connect" look-alikes remain (AnyConnect, mooring lines, radiocontrast administration, routing) |
| T0315 Authentication Systems | 15 | 5 | 0 | 4 | core holds (insurance / return-merchandise authorizations remain) |
| T0353 Commercial Food Equipment Operation | 17 | 8 | 0 | 3 | core is small; home appliances remain (lawn mower, weed eater, microwaves, stoves) |
| T0090 Reading and Literacy | 29 | 19 | 3 | 6 | mixed with writing and spelling (proofreading, punctuation, spellcheck, Goodreads, XLOOKUP) |
| T0308 Medical Coding Guidelines | 14 | 4 | 0 | 0 | core holds; the 4 unseen members are other "requirements" strays |
| T0342 Learning Strategies | 15 | 5 | 0 | 3 | core holds |

## 4. New hierarchy (`hierarchy_library_separate/`)

Membership after the review: confirmed moves join their target. Other reviewed members leave their topic, except
"context check" members and the members of excluded topics. Unseen members do not move. In total, 246 reviewed
members left their topic and 123 joined a new one. Centroids were rebuilt from the post-review members.

The method is the same as before: Ward linkage over the normalised centroids, cuts A–D. Following Dhanush's library
decision, the 37 transversal topics form a 9th top-level branch, **"Cross-sector Skills"** (one group at each
level). The tree is built on the 293 domain leaves.

**Cut rule** (fixed in the instructions before the run): about 40–80 L2 parents and 8–15 top-level groups. Only
**cut B** meets it: 80 L2 / 25 L3 / 8 L4, plus the branch, so 9 top-level groups. Alternatives (`cuts_summary.csv`):

| Cut | L2 / L3 / L4 | Single-topic L2 | AMI skill resample L2 / L3 / L4 | AMI topic subset L2 / L3 / L4 |
|---|---|---:|---|---|
| A | 100 / 30 / 10 | 16 | .730 / .705 / .677 | .758 / .688 / .703 |
| **B** | 80 / 25 / 8 | 8 | .734 / .692 / .641 | .750 / .699 / .677 |
| C | 60 / 20 / 6 | 2 | .718 / .700 / .566 | .734 / .715 / .597 |
| D | 40 / 12 / 5 | 0 | .713 / .673 / .546 | .713 / .704 / .578 |

Before the review, cut B's stability was .719 / .704 / .624 (skill resample) and .710 / .656 / .543 (topic subset).

The 8 single-topic L2 groups (`single_topic_L2.csv`): T0298 Litigation Practice, T0339 Underwriting Guidelines,
T0311 RFI/RFP Response Management, T0373 Aruba Networking Solutions, T0288 Digital Storytelling, T0294 Cultural
Competence, T0358 Onboarding Processes, T0180 Lead Generation and Management.

**Group names:** 2 groups have the same children as before, so they keep their old names. The other 31 changed and
were re-named with gpt-oss-120b (same prompt, `group_naming_batch_v1`, cached). gpt-oss flagged 4 of them as mixed:
L4_008 "Business Operations and Management", L3_007 "Mixed Technical and Creative Skills", L3_011 "Building
Mechanical and Fluid Systems" and L3_021 "Strategic Marketing and Sales". The review renamed 4 old groups (BL4_004,
BL4_007, BL4_008, BL3_018); all four changed children, so their review names were not carried over. The closest old
group of each new group is in `group_names.csv`.

**Wrong-parent notes** (`wrong_parent_check.csv`): none is fixed by the rebuild.
- T0090 moved from Creative Design to L3_007 "Mixed Technical and Creative Skills", under "Design and Documentation
  Tools".
- T0205 is still under "Electrical Design and Systems".
- T0353 is under "Industrial Equipment Engineering".

The leftover noise members above (section 3) are the likely cause. Moving them is Sprint 5 work.

## 5. Evaluation (cut B, 293-leaf domain tree; `evaluation.csv`)

The ESCO files are Lochan's v1.2.1 set. 106 of 4,305 ESCO-linked skills have URIs that are missing from it and
cannot be scored (version mismatch, checklist B10).

| Level | Groups | Purity − baseline (ESCO level 1 / 2 / 3) | ESCO coverage | NN agreement (random) |
|---|---:|---|---:|---|
| L1 leaves | 293 | .240 / .250 / .259 | .969 | – |
| L2 | 80 | .211 / .194 / .189 | .975 | .662 (.010) |
| L3 | 25 | .156 / .138 / .108 | 1.000 | .785 (.050) |
| L4 | 8 | .146 / .132 / .071 | 1.000 | .846 (.134) |

Before the review (335 leaves, cut B), purity − baseline was .188/.187/.182 (L2), .153/.130/.103 (L3) and
.149/.127/.071 (L4). Coverage = the share of groups with at least one ESCO-linked member. NN agreement = the share
of leaves whose nearest other leaf is in the same group; the random baseline shuffles the group labels. The
Cross-sector branch is not scored, because it is one group per level.

## 6. Skill library (Dhanush's decision: separate branch)

Two options were offered, with these numbers:
- **Option 1, chosen:** the 37 transversal topics become a 9th top-level branch. This gives the numbers above.
- **Option 2:** keep all 330 leaves in the tree. L2 purity − baseline was .183 / .171 / .179, L4 .142 / .124 /
  .062, L4 stability .58 / .62, and 4 single-topic L2 groups (`hierarchy/`).

The 196 library skills keep their co-occurrence links to the domain topics: 908 links (`library_links_domain.csv`).
2 of the 39 transversal topics are not leaves (`transversal_not_in_leaves.csv`). T0040 "Container and Flexibility
Concepts" is a look-alike, EXCLUDED_MEMBER_REVIEW_PENDING. T0161 "RPA and Jira Tools" was dissolved and its members
redistributed. Lochan's audit had marked both as hold_split_candidate / INVESTIGATE_CLUSTER.

## 7. Supabase (taxonomy_version = 'sprint4_v1')

The load created new versioned tables next to the old ones (`sql/taxonomy_versions_schema.sql`). The Sprint 3
tables were not changed (topics 374, skill_topics 11,093, library_links 980).

| Table | Rows |
|---|---:|
| taxonomy_topics (id, name, description = gpt-oss reason, size, centroid vector(384), in_hierarchy, is_transversal, review_action) | 374 |
| taxonomy_topic_membership (skill, topic, state assigned/weak, strength = cosine to centroid) | 10,968 |
| taxonomy_topic_hierarchy (parent–child, L1→L2→L3→L4) | 437 |
| skill_member_review | 3,859 |
| taxonomy_library_links | 908 |

T0372 has size 0, because every member was rescued to other topics.

## 8. Tokens

All calls used Groq `openai/gpt-oss-120b` and are logged in `reports/token_calls.csv`. The rebuilt group names took
8 calls: 11,810 tokens in and 5,432 out. These cover both option runs; the final run used the cache. No other API
calls were made in this step.

## Open items

1. Human agreement on the 10 shared rows was not measured. This is a limitation for the Sprint 4 report.
2. 760 DESTINATION_CANDIDATE and 847 MANUAL_REVIEW members need posting checks (Sprint 5). This includes the 22
   look-alike topics (D5) and the possible new topics (D6), plus Trade Installation.
3. Leftover noise in T0205, T0353 and T0090. These topics are why the wrong-parent notes are not fixed.
4. 4 rebuilt groups are flagged mixed. The 4 review group names were lost because their children changed. Review
   the 33 new group names.
5. The 8 single-topic L2 groups.
6. The Cross-sector branch is flat (one group per level). It could be clustered on its own.
7. ESCO version mismatch (106 unscorable skills, B10).
8. Over- and under-merges (A7): the review's mixed and look-alike topics (51) are documented over-merges. Possible
   under-merges are the HMI variants, T0057 vs T0018 and the D6 candidates. The team still needs to write them up.
