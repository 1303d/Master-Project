# Task families v1 (2026-12-05)

Source of every number: `metrics.json` in this folder (`scripts/task_families_v1.py`). Free, local, no API.
Family labels and member tasks are in `data/processed/tasks_v1/families.csv` (gitignored).

## 1-2. Families and selection

| variant | families | noise share | median Jaccard | stable / pattern / weak / dissolved | median role families |
|---|---|---|---|---|---|
| mcs5 | 993 | 0.3036 | 0.3708 | 0.0463 / 0.1098 / 0.1208 / 0.7231 | 6.0 |
| mcs10 | 422 | 0.3194 | 0.3903 | 0.0664 / 0.1209 / 0.1256 / 0.6872 | 12.0 |

- Chosen: **mcs10**. 422 families hold 11419 unique tasks (0.7043 of task mentions); 5358 one-task families.

## 3. Family O*NET (vote of the members' top-1 IWA)
- Vote share quantiles (0/10/25/50/75/90/100%): 0.12 / 0.2059 / 0.3016 / 0.4147 / 0.5682 / 0.7197 / 1.0.
- Embedding swap, same family IWA: {'minilm_only': 0.7559, 'bge_only': 0.6801} (lower 0.6801); task level {'minilm_only': 0.7514, 'bge_only': 0.6254} (reference 0.6326).

## 4. "Also common" cut-off (provisional): **0.1**

| cut-off | median families per role group | median borderline share |
|---|---|---|
| 0.1 | 12.0 | 0.375 |
| 0.15 | 6.0 | 0.45 |
| 0.25 | 1.0 | 0.625 |

## 5. Seniority fallback
- 28 of 72 role x seniority cells keep their own stats; 342 postings use their role group's stats. Role groups below 30: contracts.
- Skills: before 250 also common, 117 unstable; after 347 also common, 147 unstable (distinct blocks).

## 6. Family x skill
- Pairs shown (support >= 5, lift > 1, stable): 296 for families; families with >= 1 shown skill 139 (0.3294). Task level: 118 pairs.

## 7. GWA check
- 4.A.3.b.2: 1385 unique tasks, median score 0.6414; sectors {'AI/Data': 0.547, 'IT': 0.4261, 'Legal': 0.0269} (all tasks: {'IT': 0.3858, 'AI/Data': 0.3245, 'Legal': 0.2897}). Verdict: plausible at GWA level, weak at task level: the top DWAs are 'Develop ... procedures / policies / systems' (IT and data work, 97% IT + AI/Data mentions); the GWA name is O*NET's broad label. 4 of 10 examples fit their DWA, 6 are loose fits (e.g. generic teamwork or monitoring tasks).
- 4.A.2.b.2: 1273 unique tasks, median score 0.6356; sectors {'AI/Data': 0.5825, 'IT': 0.3894, 'Legal': 0.0281} (all tasks: {'IT': 0.3858, 'AI/Data': 0.3245, 'Legal': 0.2897}). Verdict: plausible: the top DWAs are 'Design software applications' and 'Create databases' (97% IT + AI/Data); 8 of 10 examples fit, 1 is loose, 1 is mis-mapped (a survey-management task).
