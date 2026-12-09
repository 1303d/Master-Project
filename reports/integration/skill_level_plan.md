# Skill-level experiment: plan (written and committed 2026-12-06, BEFORE any result was computed)

Report only, for the first release after the demo. Rules: no paid calls; the serving DB, the API and the display
rules do not change; the link rule and every threshold stay as they are. Script: `scripts/skill_level_experiment.py`.
Output: `reports/integration/skill_level_results.json`.

## 1. Question

The task group → skill map links individual skills. Many are near-duplicates (several Microsoft products, several
kinds of "communication"), which splits support and makes the top 5 unstable (E19). Does a coarser skill unit give a
more stable map without losing coverage?

## 2. Three levels

- **(a) Individual skills** (current): the canonical skill IDs of the serving DB.
- **(b) Vendor-family tools layer:** a tool skill is replaced by its vendor family from tool layer v2
  (`sprint4_er_final/skill_membership.csv`, rows with `L2 = "Tools: vendor family"`; for example the Microsoft
  family). Tools in an O\*NET tool category (not a vendor family) and all concept skills stay as themselves.
- **(c) ESCO skill hierarchy, level 3:** a skill with an ESCO link (`esco_id`, ESCO v1.2) goes up the ESCO broader
  relations to its nearest skill group, then to that group's level-3 group.

**Which ESCO level, and why (chosen before any result):** ESCO groups skills at levels 0–3; level 3 is the most
specific grouping level. Mapping coverage is an input fact, not a result, and it decides the level:

| level | our skills (10,905 in the 1,988 open postings) that map | units |
|---|---|---|
| ESCO level 3 | 7,252 (66.5%; 96.5% of the 7,518 ESCO-linked skills) | 322 |
| ESCO level 2 | 7,384 (67.7%) | not counted (coarser) |
| (b) vendor families | 1,477 (13.5%) | 115 |

Level 3 holds most of our skills (96.5% of the ESCO-linked ones; only 132 skills stop at a level-2 group), so level 3
is the most specific level where most of our skills map. **Chosen: ESCO level 3.**

- **Unmapped skills stay as themselves** at (b) and (c): 86.5% of skills at (b), 33.5% at (c).
- Units replace skill IDs in the skill mentions and the task-skill links before the statistics; within one posting
  (and one task) a unit counts once.

## 3. Same link rule for all three levels

Support ≥ 5, lift > 1, stable in ≥ 90% of 200 bootstraps, role-level links first, then cross-role links for units
found in ≥ 3 postings of the role group (`app/rules.py` `needed_for_tasks`, `src/task_taxonomy/task_skill.py`,
`role_links.py`). The code is `scripts/map_stability.py`'s, unchanged; only the IDs differ.

## 4. Metrics (per level)

1. **Stability:** median over (role group × IWA group) units of the mean top-5 Jaccard (resample vs full data) over
   20 resamples of 80% without replacement (seeds 20261210–20261229, as `map_stability.py`). Reported for **all
   groups** with a non-empty full-data list, and for **displayed groups only** ("displayed" = the group passes the
   0.25 common cut-off on the role page, seniority "all", as `scripts/map_followups.py`).
2. **Coverage:** the number of displayed task groups with at least one link (full data).
3. **Links per displayed group:** the median number of links per displayed group (full data, uncapped; 0 counts).
4. **Paraphrase skill Jaccard:** the 200 duty paraphrase pairs of `scripts/serving_checks.py` (seed 20261206); each
   side's top-1 IWA group from the API (unchanged); each side's list = the level's full-data links for that group
   ∪ the API's "common for this role" skills mapped to the level's units; mean Jaccard over the pairs.

Sanity check, reported: level (a) all-groups stability must equal `map_stability.json` (0.725).

## 5. Decision rule (fixed now)

**The level with the highest displayed-group stability wins, provided its coverage (metric 2) drops by no more than
10% against (a).** A level whose coverage drops by more than 10% is not eligible. A tie keeps (a). The winner is
shipped in the first release after the demo (checklist E23), with the same evaluation re-run on that release.

Also reported: 3 real examples per level for the demo roles (each demo role's most common displayed group with a
level-(a) list; top 5 at each level).
