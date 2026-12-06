# Task group → skill map: evaluation plan (written and committed 2026-12-05, BEFORE any number was computed)

Rules: no paid calls. The link rule and every threshold stay as they are, whatever the results. Bars do not move.

## 0. How the links are built now (serving v1)

- **Source: explicit links inside one posting.** A skill mention links to a task when its evidence overlaps the
  sentence holding the task's evidence, or when the skill name appears in that sentence (`src/task_taxonomy/task_skill.py`).
  A mention from another posting can never link. This is not plain posting-level co-occurrence ("posting" links exist
  but are not used for the map).
- **Count = support:** the number of postings (job IDs) where a task of the IWA group has an explicit link to the skill.
- **Score = lift:** P(skill | group) / P(skill) inside the posting set (postings with ≥ 1 usable task).
  **Stable** = lift > 1 in ≥ 90% of 200 bootstrap resamples of that set (seed 20261203).
- **Shown** when support ≥ 5, lift > 1 and stable (`task_skill.py` MIN_SUPPORT / STABLE_SHARE).
- **Role level** (`src/task_taxonomy/role_links.py`): the same statistics inside one role group's postings (or a
  role × seniority cell with ≥ 30 postings; else the role's rows). Also needs the group in ≥ 5 of the role's postings.
- **Cross-role** (`group_skill_stats.csv`, `scripts/task_groups_v1.py`): the same statistics over all 1,988 open
  postings.
- **Final rule on a role page** (`app/rules.py` `needed_for_tasks`): role-level links first, then cross-role links for
  skills found in ≥ 3 postings of the role group, minus pairs already given at role level. Within one IWA group, the
  order is role-level before cross-role, then support (desc), lift (desc), skill_id.
- Inputs: 1,988 open postings (`data/processed/tasks_v1/postings.csv`). The E14–E25 sealed set is not used.

## 1. Stability (automatic) — `scripts/map_stability.py`

- **Resamples:** 20 subsamples of the 1,988 postings, 80% **without** replacement, seeds 20261210 + i (i = 0..19).
  In each, rebuild both link types with the unchanged code (`role_links.stats_for` per role group, seniority "all";
  `full_v1.pair_stats_fast` + the shown rule for cross-role; `rules.needed_for_tasks` with role counts from the
  subsample).
- **Reference ("full data"):** the same code on all 1,988 postings, seniority "all". Sanity check, reported: the
  shown pairs must equal the serving DB (role level, seniority "all") and `group_skill_stats.csv` (cross-role).
- **Unit:** role group × IWA group, where the full-data list for that group is not empty.
- **Measure:** Jaccard of the top-5 skills (resample vs full), averaged over the 20 resamples per unit. A unit whose
  resample list is empty scores 0.
- Three lists per unit:
  - (a) **combined:** what the role page shows (`needed_for_tasks`, top 5);
  - (b) **role-level only:** top 5 of the role-scope links;
  - (c) **cross-role only:** top 5 of the cross-role links after the role filter, before removing role-level pairs.
- **Bar: median over units ≥ 0.70, checked separately for (b) role-level and (c) cross-role.** (a) is reported against
  the same 0.70 as the screen's number.
- Also reported:
  - the 10 least stable units (lowest mean Jaccard on (a); ties: fewer full-data postings first);
  - with no bar, for every skill in a full-data top 5 of (a): the share of resamples in which it stays in that group's
    top 5 (distribution + CSV).
- Outputs: `reports/integration/map_stability.json`, `reports/integration/map_stability_skills.csv` (IDs, IWA titles,
  skill names, numbers only).

## 2. Correctness (labelled by Dhanush) — `scripts/make_map_label_sheet.py`, `scripts/score_map_labels.py`

- **Sheet** `reports/integration/map_label_sheet.csv`, about 100 rows. Columns: `row_id, role, task_group, skill, label`
  (`label` empty; 1 = relevant, 0 = not relevant). Nothing in the sheet shows the link type, the rank or decoys.
- **Real rows (~85):** sampled from the full-data top-5 lists (a), seed 20261211. Sampled across the role groups,
  with rank positions 1–5 balanced, and role-level vs cross-role balanced as far as the data allows (role-level pairs
  are fewer).
- **Decoys (~15):** for a sampled (role, IWA group), a random skill mentioned in ≥ 3 postings of the role group that
  has **no** explicit link to that IWA group in that role. Rows are shuffled (seed 20261211).
- **Answer key** `reports/integration/map_label_key.csv` (row_id, real/decoy, link scope, rank, IDs, support, lift).
  It is a separate file. Do not open it while labelling.
- **Labelling question:** "Would someone doing tasks of this task group, in this role, need this skill for them?"
  1 = yes, 0 = no. Unsure → 0.
- **Scoring** (`python scripts/score_map_labels.py`, after all labels are filled; it refuses partial sheets):
  - precision of real links: overall, by link type (role-level / cross-role), by rank 1–5;
  - decoy "relevant" rate.
- **Bars:**
  - precision of **role-level** links ≥ **0.80**;
  - **cross-role** precision: reported, **no bar**;
  - decoy relevant rate ≤ **0.20**. Above that, the labels are too lenient to trust, and the precision verdict is void.

## 2b. Extension for ranks 3–5 (added 2026-12-06, BEFORE any label was given)

- The v1 sheet had too few rows at ranks 4–5 to judge them (16 + 16). Added with
  `python scripts/make_map_label_sheet.py --extend` (seed 20261206):
  - **30 more real links**, 10 per rank 3, 4 and 5. Per rank: every unused role-level link first (only 3 exist, all
    at rank 3), then cross-role links: up to 2 per demo role (systems / network admin, paralegal / legal assistant,
    data scientist), then the other roles round-robin.
  - **5 more decoys** (same rule as section 2), one per role, demo roles first.
  - Every row (old and new) reshuffled and renumbered; the sheet stays blinded. The key has a `batch` column
    (`v1`, `ext_2026-12-06`).
- Sheet now: 135 rows = 115 real + 20 decoys. Real by rank: 1: 29, 2: 19, 3: 23, 4: 22, 5: 22.
- **Top-3 rule (fixed now):** if the precision of real links at **ranks 4–5** (both link types, 44 rows) is
  **below 0.70**, the next release shows only the **top 3** skills per task group. It is void if the decoy rate is
  above 0.20, like the other verdicts. `score_map_labels.py` reports it as `top3_rule`.

Nothing in sections 1–2b changes the link rule or a threshold, whatever the result.
