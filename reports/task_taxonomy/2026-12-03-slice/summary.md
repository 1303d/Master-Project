# Task taxonomy thin slice on the E01-E13 gold tasks (2026-12-03)

Run: `python scripts/task_taxonomy_slice.py` (offline; local models; no API). All numbers come from `metrics.json`
in this folder unless another file is named. Thresholds were fixed in the modules before the run and were **not**
changed after seeing results; the ones that look wrong are flagged below.

## Inputs (all paths and sha256 in `metrics.json` → `inputs`)
- Gold: `data/eval/task_gold/task_gold_E01_E13_R1_R20_template.xlsx` (gitignored), read by the scorer v3 loader with
  in_progress sheets: **148 tasks** in 13 postings; E09 = NONE (0 tasks); E14-E25 skipped (not_started).
- Skill pipeline (read-only, `C:\master\data\processed\sprint3_batch3s_2026-11-18\`): `prepared_mentions.csv`
  (mentions + evidence), `canonical_er/aliases.csv` + `entity_resolution.csv` (resolved skill IDs),
  `canonical_er/unique_skills.csv` (names), `canonical_er/skill_links.csv` (ESCO IDs).
- O*NET 31.0 text files in `data/external/onet/31.0/` (gitignored; manifest `data/external/onet/onet_31.0_manifest.json`;
  attribution `docs/onet_attribution.md`). 31.0 has no "DWA/IWA Reference" files; `GWAs to IWAs to DWAs.txt` and
  `GWAs to IWAs.txt` hold the same IDs and titles.
- Models (local cache): bge-small-en-v1.5 @ 5c38ec7c (main), all-MiniLM-L6-v2 @ 1110a243 (stability only).
- Role → O*NET occupations: `config/role_onet_map.csv` (all 13 role groups mapped).

## Verdict per stage

| stage | verdict | why |
|---|---|---|
| c. canonical | **works** (with caveats) | Deterministic; every task gets a verb; 89.9% of tasks have a verb that starts an O*NET task statement. Some objects are too long or empty (below). |
| d. dedup | **works, little to do** | 148 tasks → 146 keys → 145 groups. Within 13 postings there are few true repeats. |
| f. O*NET map | **weak** | Scores are high, but only 22.3% of tasks pass the margin rule; MiniLM agrees on the top-1 DWA for only 30.4%; some matches are wrong. |
| e. emerging | **broken as a signal** | 115 "unmatched" tasks are all margin failures, not low scores, so the list does not show new work. |
| g. task → skill | **works** | 71.6% of tasks have ≥ 1 explicit link; 0 links leave their posting. Support/lift all "Pending" (as designed for 13 postings). |

## c. Canonical form (`tasks.csv`, `verbs_top20.csv`)
- 80 distinct verbs; 0 tasks without a verb. Lemmatiser run twice: identical (`lemmatiser_run_twice_identical` = true).
- Top verbs (rule keys): provid 8, develop 7, maintain 6, assist 6, manag 6, support 5, perform 4, implement 4,
  prepar 4, improv 4, work 4, handl 3, then 8 verbs with 2 each (`verbs_top20.csv`).
- Verb found as the first verb of an O*NET task statement: **89.86% of tasks, 81.25% of distinct verbs**. Not in O*NET:
  aggregat, architect, defend, escalat, format, hav, liais, prosecut, query, remot, responsibl, simplify, sit, sourc, sustain.
- Caveats: frame verbs give an empty object (`work|` ×3, `collaborat|`); "e.g." is not a cut marker
  (`configur|various network devices and services e.g`); "Responsible for …" (R18) gives the verb `responsibl`;
  `hav` / `remot` are rule keys of "have" / "remote".

## d. Dedup (`dedup_near_merges.csv`)
- 148 tasks, 146 distinct canonical keys (2 exact duplicate rows: `work|` in E01:B33, E01:B34, E02:B8), 145 groups.
- 1 near merge (same verb, object cosine ≥ 0.90): `manag|regulatory calendars` + `manag|regulatory calendars and filing
  processes` (0.9106). Correct.
- The exact `work|` merge is an artefact of empty objects, not a real duplicate.

## f. O*NET mapping (`tasks.csv`, `onet_top10.csv`)
- 2,087 DWAs; 18,838 O*NET task statements linked to DWAs.
- **Matched 33 / 148 = 22.3%** (AI/Data 15.0%, IT 32.8%, Legal 16.7%). 26 distinct DWAs, 24 IWAs, 15 GWAs.
- Unmatched: 0 below the 0.60 score floor, **115 by margin < 0.02**.
- Top-1 score quartiles: min 0.674, Q1 0.771, median 0.798, Q3 0.830, max 0.939. Margin quartiles: 0.000, 0.002,
  0.007, 0.018, 0.104.
- Occupation consistency (matched DWA links to an occupation of the posting's role group): **14 consistent,
  19 not**, 0 missing role mappings.
- Examples: good — `configur|network hardware and software` → "Configure computer networks." (0.911);
  `develop|disaster recovery procedures` → "Maintain contingency plans for disaster recovery." (0.939).
  Wrong — `review|contracts` → "Approve expenditures." (0.862); `address|user needs` → "Obtain personal or financial
  information about customers or applicants." (0.809).
- Stability (MiniLM re-run): same top-1 DWA **30.4%**; mean top-5 overlap **40.1%**; MiniLM coverage 28.4%;
  same final assignment (incl. "unmatched") 68.2%.

## e. Emerging (`emerging.csv`)
115 unmatched tasks listed with their top-1 DWA, score, margin and reason (all `small_margin`). No clustering yet.

## g. Task → skill, within the posting (`task_skill_links.csv`, `task_skill_pair_stats.csv`)
- 208 skill mentions in the 12 postings with tasks. 3,076 task-skill links: **375 explicit**, 2,701 posting (weak).
- Explicit by: sentence overlap 306, sentence + name 65, name only 4.
- **71.6% of tasks have ≥ 1 explicit link**; explicit links per task: mean 2.53, median 1; posting links per task: mean 18.25.
- 71.7% of explicit links carry an ESCO ID.
- **Links leaving their posting: 0** (each link's mention `statement_id` is checked against the task's posting;
  test `test_explicit_and_posting_links_and_no_cross_posting`).
- Support / lift / stable: 375 pairs, max support 1, so **all 375 show "Pending"** (needs support ≥ 5).

## End to end (`end_to_end.csv`; 5 tasks, ≥ 1 per sector)
| task | sector | canonical | DWA → IWA → GWA | explicit skills (ESCO) |
|---|---|---|---|---|
| E13:B15 | AI/Data | stay\|abreast of industry trends … | Analyze industry trends → Analyze market or industry conditions → Analyzing Data or Information | BI tools (no ESCO) |
| E01:B38 | IT | configur\|various network devices and services e.g | Configure computer networks → Set up computer systems … → Working with Computers | firewalls, load balancers (ESCO), VPN (ESCO), routers, switches (ESCO), QoS |
| E06:B10 | Legal | review\|contracts | Approve expenditures → Authorize business activities … → Making Decisions … | contract review, contract negotiation, contract preparation, contract lifecycle management, risk analysis, collaboration (all ESCO) |
| E03:B19 | AI/Data | collaborat\| | Collaborate with others to determine production details → Communicate with others … → Communicating with Supervisors, Peers, or Subordinates | data pipelines, data management, collaboration, technical leadership, search model training (ESCO); 2 without |
| E01:B29 | IT | develop\|disaster recovery procedures | Maintain contingency plans for disaster recovery → Develop contingency or emergency response plans → Thinking Creatively | disaster recovery procedures (ESCO) |

The chain runs end to end for all 5, but one of the 5 DWAs is wrong (E06:B10).

## Review workbooks (gitignored here; copied to `C:\Users\dhanu\Downloads\`)
- `onet_review.xlsx`: 40 random tasks (seed 20261203), task + evidence, top-3 DWAs with scores, empty "human verdict",
  "better_choice" and "reason".
- `task_skill_review.xlsx`: 40 links (20 explicit + 20 posting, seed 20261203), empty "human verdict" and "reason".
- No cell looks like an e-mail or phone number (checked by the script).

## Thresholds that look wrong (flagged, NOT changed)
1. **O*NET margin 0.02** is too strict for "max of title and 18,838 statements" scoring: the median margin is 0.007, so
   near-ties between similar DWAs are the norm. It turns most tasks into "unmatched" and makes stage e meaningless.
   Options for a later, pre-registered version: margin on IWA level, or top-k candidates for human choice.
2. **O*NET min score 0.60** never binds (lowest top-1 = 0.674). bge-small cosines are high in general; the floor
   should be set from a reviewed sample (onet_review.xlsx), not guessed.
3. Canonical **object cut**: add "e.g." / "such as" / "as well as" as markers, and use the R19 concrete activity for
   frame verbs (work with, collaborate with) so the object is not empty.
4. Task embedding uses the task text without bge's query instruction; worth testing against the review sample.
