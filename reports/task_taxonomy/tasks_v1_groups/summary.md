# Task groups v1: IWA groups (A) vs consensus families (B) (2026-12-05)

Source of every number: `metrics.json` in this folder (`scripts/task_groups_v1.py`). Free, local, no API.
The task families (`../tasks_v1_families/`) are kept as they are: failed stability.

Reproduced the families' subset runs: full labels identical True, median Jaccard 0.3903.

## Fair comparison

| metric | A: IWA groups | B: consensus families |
|---|---|---|
| 1. median role top-10 overlap | 0.8702 | 0.7353 |
| 2. mentions keeping their group (swap) | 0.6486 | 0.7634 |
| 3. mentions in a group with >= 5 postings | 0.9919 | 0.622 |
| 4. median groups per role with share >= 0.10 | 19.0 | 12.0 |
| groups | 255 | 268 |

Chosen: **Option A** (rule: higher median role top-10 overlap among options with usefulness >= 10; tie within 0.02 -> A; none -> STOP).

Option B detail: 268 consensus groups, 9912 tasks in groups; new subset test (seed 20261206): median Jaccard 0.4629, bands {'stable': 0.1418, 'pattern': 0.1828, 'weak': 0.1306, 'dissolved': 0.5448}.

## "Also common" cut-off (provisional): **0.25**

| cut-off | median groups per role group | median borderline share |
|---|---|---|
| 0.1 | 19.0 | 0.2124 |
| 0.15 | 14.0 | 0.2517 |
| 0.25 | 8.0 | 0.1111 |

## Group x skill
- Pairs shown (support >= 5, lift > 1, stable): 300; groups with >= 1 shown skill 65 of 255 (0.2549).

