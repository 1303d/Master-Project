# Paper outline: Section B final report (IEEE conference, 6 pages incl. references)

Status: **STEP 1, outline for review.** No LaTeX written yet. Every number below was checked in the repo
(branch `paper` = `main` at 556f350, plus older branches through `git show`). Paths are relative to the repo root.
In `main.tex`, each number will carry a `% src: file:line` comment.

---

## 0. Title options

1. **From Job Postings to Role Requirements: An Evidence-Grounded Skill, Task and Task–Skill Pipeline with Pre-Registered Evaluation**
2. **Stability over Scores: Building a Skill–Task Taxonomy from 2,000 Job Postings with LLM Extraction and O\*NET Anchoring**
3. **Rolesmith: What Survives Resampling When You Turn Job Postings into Skills, Tasks and Role Requirements**

My pick is title 1. It is plain and descriptive, and it names the method (evidence plus pre-registration).

---

## 1. Page budget (IEEEtran conference, 2 columns ≈ 12 columns over 6 pages)

| Part | Columns | Floats |
|---|---|---|
| Title, authors, abstract (~170 words), index terms | 0.8 | — |
| I. Introduction + contributions | 0.8 | — |
| II. Related work | 0.6 | — |
| III. Data and evaluation protocol | 0.8 | Fig. 1 pipeline (1 column, TikZ) ~0.45 |
| IV. Skills | 1.6 | Table I (extraction choices and held-out F1) |
| V. Tasks | 1.2 | Table II (IWA vs consensus) |
| VI. Task–skill map | 1.3 | Table III (failed fixes) |
| VII. Matching typed text | 0.6 | Fig. 2 results chart (all checks vs bars) ~0.5 |
| VIII. Product (Rolesmith) | 1.0 | optional Fig. 3 screenshot ~0.4 (dropped first if over) |
| IX. Limitations, X. Conclusion and future work | 0.7 | — |
| AI-use disclosure + acknowledgment | 0.3 | — |
| References (18 entries, `\footnotesize`) | 1.3 | — |
| **Total** | **≈ 12.0–12.4** | Fig. 3 is the buffer |

---

## 2. Sections, points and numbers

### Abstract (~170 words)
- The problem: turn postings into skills, tasks, a task–skill map, and a product that drafts role requirements.
- The headline numbers: held-out skill F1 0.80 / 0.85; task run-to-run 0.96; IWA role stability 0.87; map 0.725.
- The main finding: the map is **thin, not noisy**. Topics are a browsing aid only.

### I. Introduction (0.8 col)
- Context: the Northeastern "Taxonomy of Work" capstone, Section B (skills). Section A built the task taxonomy.
  Workhuman is the industry partner. Source: `README.md:11-12`, `CLAUDE.md:12`.
- The end goal is an initiative → tasks → skills flow, not an ATS matcher (memory note, and `CLAUDE.md:15`).
- Thesis: **stability over scores**. The professor set this priority (`docs/HANDOFF_2026-12-05.md:49`).
  Every decision rule was written before its result.
- Contributions (4 bullets): (1) an evidence-quoted extraction with a pre-registered model and prompt choice;
  (2) a resampling audit showing that home-made topic and task clusters are unstable; (3) an O\*NET-anchored task
  layer and a within-posting task–skill map with honest null results; (4) a deployed product with no live learning.

### II. Related work (0.6 col, ~8 refs)
- Skill and occupation taxonomies: ESCO, O\*NET, Lightcast Open Skills.
- Skill extraction from postings: SkillSpan, the Khaouja survey, LLM-based extraction (Nguyen et al. 2024).
- Embeddings and clustering: Sentence-BERT, BGE, MiniLM, UMAP, HDBSCAN.
- Cluster stability: Hennig 2007 (the bands we use). Topic interpretability: Chang et al. 2009 (intrusion).
- Association and shrinkage: lift; DuMouchel's Gamma–Poisson shrinker (the EB fix we tried).
- Pre-registration: Nosek et al. 2018. Feedback loops in deployed ML: Sculley et al. 2015.

### III. Data and evaluation protocol (0.8 col) + Fig. 1
Points:
- Corpus: Kaggle `arshkon/linkedin-job-postings`, 123,849 US postings, listed 2024-03-24 to 2024-04-20,
  licence CC BY-SA 4.0. Duplicates and short texts are tagged, not dropped.
- Sample: 2,000 postings in 3 sectors, picked from a pool of 4,143 after removing the eval postings. 13 role groups
  are assigned from the title with regular expressions.
- Eval set: 180 postings = 150 dev + 30 held-out "surprise" postings (10 per sector), hash-frozen.
- Protocol: every decision rule is logged in `data/eval/LOG.md` before its result. Bootstrap CIs. Ties go to the
  cheaper or simpler option.
- **Deviation, stated plainly:** the held-out gold was made by two LLMs (GPT and Claude, rules v5.1), not by humans.

| Number | Value | Source |
|---|---|---|
| Corpus size, dates | 123,849; 2024-03-24 → 2024-04-20 | `docs/sprints/sprint-2/sprint2_final_report.md:20-21` |
| Duplicates / missing / short / usable | 16,320 / 7 / 636 / 106,909 | `docs/HANDOFF.md:654` |
| Licence | CC BY-SA 4.0 | `README.md:102-106` |
| 2,000 = IT 667 · Legal 667 · AI/Data 666, seed 42 | — | `data/eval/LOG.md:139` |
| Pool 4,378 → 4,143 (235 eval overlaps removed) | — | `data/eval/LOG.md:140-142` |
| 13 role groups, regex on title | — | `scripts/sample_gold_3sectors.py:22-62` |
| Role sizes (contracts 10 … attorney 399) | — | `reports/stability/2026-12-03-flip/summary.md:36-48` |
| Eval 180 = 150 dev + 30 surprise | — | `docs/HANDOFF.md:169-170`, `data/eval/FROZEN.txt:4-7` |
| LLM gold deviation; GPT labels primary | — | `data/eval/LOG.md:166-172` |
| GPT vs Claude labeller agreement | strict 0.77, lenient 0.84 (Legal 0.64 / 0.76) | `data/eval/LOG.md:170` |

**Fig. 1 (TikZ, 1 column):** postings → skill extraction (evidence quotes) → entity resolution → embed + cluster →
topics + tool families; postings → task extraction → O\*NET IWA groups; both → within-posting task–skill links →
serving API → Rolesmith UI. A small marker on each box shows its check and pass/fail.

### IV. Skills (1.6 col) + Table I
Points:
1. **Extraction:** Claude Sonnet 5.5, prompt v9a, with one exact evidence quote per skill. No call to an LLM at
   serving time.
2. **Choice by pre-registered rules:** v8 vs v9 came out equal (CI spans 0), so v9 was picked on secondary
   grounds. Haiku was rejected on stability **without** the planned human review. This is a logged deviation.
   Opus vs Sonnet was a tie, so the cheaper model (Sonnet) won. v9 vs v9a: v9a won on the net-benefit rule.
3. **Held-out score, scored once:** F1 0.80 strict / 0.85 lenient against GPT labels (primary). The sensitivity
   golds give 0.79 / 0.84 (Claude) and 0.77 / 0.79 (agreed). Legal is weakest (0.70 / 0.77). Precision is lower
   than recall on the agreed gold (0.67 vs 0.91): the extractor lists more than the labellers.
4. **Production batch:** 2,000 postings, 39,821 skill mentions, $9.42.
5. **Entity resolution:** 12,053 keys → 11,839 canonical → **10,954** after LLM-judged merges (885 merged).
6. **Reference linking:** 41.2% of skills / 65.9% of mentions match ESCO or O\*NET; with the Lightcast names,
   59% / 80%. Only 14 skills (0.1%) are traits.
7. **Embedding and clustering:** bge-small-en-v1.5 (384 dimensions) on "name: evidence"; UMAP 10D + HDBSCAN
   (min size 10) → 343 topics, 23.9% noise; Ward hierarchy. A tool layer → 296 concept topics + 185 tool nodes
   = **481 nodes** (17 vendor sub-families).
8. **Topic stability (the key finding):** 117 resampling runs. With a different seed, 166/343 topics keep
   Jaccard ≥ 0.75. Dropping 20% of skills leaves only 39. Members: 35% core / 43% edge / 22% loose.
   **140 of 343 topics have no core member.** The setting sweep shows no stability peak. So topics are only a browsing
   aid. The product uses per-role skill lists (Core cut-off 0.25, chosen by a 1,000-resample flip test).

| Number | Value | Source |
|---|---|---|
| v8 vs v9: D +0.03, CI −0.093…0.148 → equal | — | `reports/eval180/score_review_review_sample_150_BLIND.md:10`, `data/eval/LOG.md:40-44` |
| Model rule text | — | `data/eval/LOG.md:48-50` |
| Haiku rejected: Legal repeat agreement 0.50 vs 0.83 | — | `data/eval/LOG.md:69-71` |
| Repeat-run agreement Haiku / Sonnet / Opus | 0.688 / 0.85 / 0.908 | `reports/eval180/model_compare_v9.md:23` |
| Cost per posting H / S / O | $0.00067 / $0.00612 / $0.012 | `reports/eval180/model_compare_v9.md:7-11` |
| Opus vs Sonnet wrong 0.414 vs 0.297, CI −0.379…0.146 | — | `reports/eval180/score_review_review_opus_vs_sonnet_PRIMARY_BLIND.md:10,14` |
| v9 vs v9a net benefit +200.0 (CI +21.0…+379.2) | — | `data/eval/LOG.md:106-109,127-128` |
| Lock v9a + Sonnet; repeat Jaccard 0.846 | — | `data/eval/LOG.md:132-135` |
| Held-out F1 0.80/0.85 (P 0.78, R 0.81), 30 postings, 573 gold | — | `reports/eval180/surprise_score_…__gold_gpt.md:11`, `data/eval/LOG.md:178` |
| Per sector AI/Data 0.82/0.87, IT 0.83/0.88, Legal 0.70/0.77 | — | same file:17-19 |
| Claude gold 0.79/0.84; agreed gold 0.77/0.79 (P 0.67, R 0.91) | — | `…__gold_claude.md:11`, `…__gold_agreed_strict.md:11` |
| Batch 39,821 items, $9.42 | — | `data/eval/LOG.md:154` |
| 12,053 → 11,839 → 10,954 (885 merged, 727 groups) | — | `data/eval/LOG.md:183,337-340` |
| ESCO+O\*NET 41.2% / 65.9%; trait 14; with Lightcast 59% / 80% | — | `data/eval/LOG.md:195-208` |
| bge-small-en-v1.5, 384 dims | — | `docs/skill_stability_decisions.md:7` |
| 343 topics, noise 23.9% | — | `data/eval/LOG.md:341-343` |
| 296 + 185 = 481 nodes; 17 sub-families | — | `data/eval/LOG.md:420,423`, `reports/sprint4_3s_er_final/tools_v2_report.md:5` |
| Seed 166/343 ≥ 0.75; 80% subset 39 (median 0.51); null 0.13 vs 0.69 | — | `reports/stability/2026-11-27/summary.md:5,12-15,50` |
| Core/edge/loose 2,906 / 3,621 / 1,815 of 8,342; 140/343 no core | — | `reports/stability/2026-11-27-membership/summary.md:5,11,17` |
| No stability peak in the sweep | — | `reports/stability/2026-11-27-sweep/summary.md:7-8` |
| Core cut-off 0.25 (1,000 resamples) | — | `reports/stability/2026-12-03-flip/summary.md:6,17-18` |

**Table I:** the decision chain. Columns: comparison | pre-registered rule | result (CI) | decision. Rows:
v8 vs v9, Haiku vs Sonnet, Opus vs Sonnet, v9 vs v9a, then a final row with the held-out F1 by sector.

### V. Tasks (1.2 col) + Table II
Points:
1. **Extraction:** Sonnet 5.5 under codebook R1–R20. The 2,000 run used prompt v3.1. v3.1.1 is the same prompt
   with the completeness retry off. The paper will say "v3.1 (v3.1.1 for future runs)".
   Haiku lost under a fixed rule. Tuning F1 is 0.904 (tuning set only; the test set E14–E25 is sealed and not
   scored). Run-to-run strict F1 is **0.96** on 100 postings. The output is 24,737 task rows, 22,337 usable rows
   and 16,777 unique tasks.
2. **Home-made task families fail:** HDBSCAN gives 422 families. Over 20 subsets of 80%, the median Jaccard is
   0.39, and **68.7% dissolve** (Hennig band < 0.50).
3. **O\*NET anchoring:** each task is mapped to one of 332 IWAs (O\*NET 31.0) by a bge + MiniLM ensemble.
   255 distinct IWAs are used.
4. **Fair test (A = IWA vs B = consensus clusters):** role top-10 overlap **0.87 vs 0.74**, coverage **0.99 vs
   0.62**. B wins on one metric: 0.76 vs 0.65 of mentions keep their group. The paper reports this honestly.
5. **The weak step is single-task assignment:** top-1 IWA agreement is **0.63** when one embedding model is dropped.
   There are also word-sense errors: pipelines → plumbing, containers → watercraft, client → patients.
   These are 39 role × IWA pairs and 65 mentions (0.3%). None of them is displayed.

| Number | Value | Source |
|---|---|---|
| v3.1 run / v3.1.1 definition | — | `reports/task_extraction_v3/full2000/summary.md:4`, `scripts/extract_full_v3_1.py:46` |
| Run-to-run strict F1 0.9586 (CI 0.9449–0.9711), 100 postings | — | `reports/task_extraction_v3/full2000/summary.md:45-46` |
| Sonnet vs Haiku F1 0.9038 vs 0.8326 | — | `reports/task_extraction_v3/2026-12-03-round2/summary.md:64-67` |
| Tuning P/R/F1 0.9167/0.8919/0.9041 (148 gold tasks) | — | same, `:41-44` |
| Test set sealed | — | `docs/task_extraction_eval_plan.md:141-146` |
| Codebook R1–R20 | — | `docs/task_codebook_R1_R20.md:1-2` |
| 24,737 rows; 22,337 usable; 16,777 unique | — | `full2000/summary.md:15-28`, `reports/task_taxonomy/tasks_v1/summary.md:8,11` |
| Extraction cost $16.91 | — | `full2000/summary.md:9-10` |
| 422 families, median J 0.3903, 68.7% dissolved | — | `reports/task_taxonomy/tasks_v1_families/summary.md:11` |
| 332 IWAs / 2,087 DWAs available; 255 used | — | `reports/task_taxonomy/2026-12-04-onet-v3/summary.md:113`, `tasks_v1/summary.md:20` |
| A vs B 0.8702 / 0.7353; 0.9919 / 0.622; keep-group 0.6486 / 0.7634 | — | `reports/task_taxonomy/tasks_v1_groups/summary.md:12-20` |
| Swap agreement 0.6326 (chance-corrected 0.6315) | — | `reports/task_taxonomy/tasks_v1/summary.md:126` |
| Out-of-domain 39 pairs, 65 mentions, 0 displayed | — | `PROJECT_CHECKLIST.md:82`, `reports/integration/iwa_out_of_domain.csv` |

**Table II:** A vs B across the 4 pre-registered metrics, with the winner of each.

### VI. Task–skill map (1.3 col) + Table III
Points:
1. **Linking rule:** a skill links to a task only when its evidence overlaps the sentence that holds the task,
   in the same posting. A link never crosses postings.
2. **Score and keep rule:** lift = P(skill | group) / P(skill). A link needs support ≥ 5, lift > 1, and lift > 1
   in ≥ 90% of **200 bootstrap resamples**.
3. **Serving rule:** role-level links first, then cross-role links for skills seen in ≥ 3 of the role's postings.
   Top-10 coverage rises from **0.2 to 0.7**.
4. **Stability:** this is a *separate* test (20 subsamples of 80%, top-5 Jaccard). The paper keeps the two
   procedures apart. Combined median **0.725** (role 0.729, cross-role 0.738; bar 0.70, pass). On displayed groups
   only it is 0.68 (secondary, no bar).
5. **Finding: thin, not noisy.** There is a median of 1 link per displayed group, and **34 of 100** displayed groups
   have no link. All 15 links that O\*NET can check agree with it.
6. **Failed fixes (rules fixed before the results):** ESCO level 3 was more stable (0.73) but lost 21% of coverage
   (limit 10%). Vendor families changed nothing (only 13.5% of skills map). Hyper-lift lost 44% of coverage.
   Empirical-Bayes Gamma–Poisson lost 47%. Why: shrinkage plus the 90% bootstrap rule counts uncertainty twice,
   so these fixes discard thin links and add no evidence. A rerun without the bootstrap rule (E27) is still open.
7. **Future work:** LLM linking with an evidence quote and a stated/inferred label (planned pilot E24, not run).

| Number | Value | Source |
|---|---|---|
| Link definition | — | `src/task_taxonomy/task_skill.py:3-5` |
| Lift formula | — | `src/task_taxonomy/full_v1.py:74` |
| 5 / 0.90 / 200 / seed 20261203 | — | `src/task_taxonomy/task_skill.py:22` |
| Stability protocol 20 × 80% | — | `reports/integration/map_eval_plan.md:26,33` |
| Coverage 0.2 → 0.7 | — | `reports/integration/link_rule_metrics.json:3-4` |
| 0.725 / 0.7292 / 0.7375; bar | — | `reports/integration/map_stability.json:19,27,35`, `map_eval_plan.md:39` |
| Displayed 0.6846 | — | `reports/integration/map_followups.json` (displayed_only) |
| Median 1.0 link; 66/100 linked | — | `reports/integration/shrinkage_results.json:15-16` |
| O\*NET check 15/15 | — | `reports/integration/shrinkage_results.json` (a.onet_check) |
| ESCO L3 0.7304, coverage −21.2% | — | `reports/integration/skill_level_results.json` (c) |
| Vendor 13.5% mapped, no change | — | same (b) |
| Hyper-lift −43.9%; EB −47.0% | — | `reports/integration/shrinkage_results.json` (b, c) |
| "Uncertainty counted twice"; E27 open | — | `PROJECT_CHECKLIST.md:91-92` |
| LLM linking pilot E24 | — | `PROJECT_CHECKLIST.md:89` |
| Plans written before results | — | `map_eval_plan.md:1`, `shrinkage_plan.md:1`, `skill_level_plan.md:1` |

**Table III:** fix | stability (displayed) | groups linked /100 | coverage drop | eligible? Rows: baseline, ESCO L3,
vendor, hyper-lift, EB.

### VII. Matching typed text (0.6 col) + Fig. 2
Points:
- Title → role: **0.91** (0.9077 on 65 paraphrased titles; bar 0.90, pass).
- Duty → IWA top-1: **0.43 → 0.55** with a cosine-weighted 10-NN vote. Bar 0.70, so it **fails**. Top-3 is 0.74.
  The UI does not use this step.
- "Not covered" cut-off τ = 0.7953 (5th percentile of in-scope scores). It keeps 95.0% of in-scope titles and
  catches 91.2% of out-of-scope titles. It was never tuned on the hard cases.
- Hard-case suite, rules fixed before any run: the API passes **57/65** (out-of-scope 10/10, duty 5/11).
  The UI passes 48/51 (in-scope 19/22).

| Number | Source |
|---|---|
| 0.9077, n 65, bar 0.9 | `reports/integration/serving_checks.json:3-6` |
| 0.43 / 0.55 / top-3 0.74 (0.70 before) | `reports/integration/duty_r0_test.json:6-7`, `duty_rule_test.json:6-7` |
| τ 0.7953; 0.9498 / 0.912 | `reports/integration/title_scope_threshold.json:2-7` |
| 65 cases, rules dated 2026-12-06 | `tests/e2e/hard_cases.yaml:1-18` |
| API 57/65; UI 48/51 | `reports/integration/hard_cases_results.json:740-745,1272-1276` |

**Fig. 2 (pgfplots, 1 column):** a dot chart of every pre-registered check against its bar (pass = filled,
fail = hollow). Checks: skill F1, task run-to-run, IWA role stability, map stability, title → role,
duty top-1, latency p95 (normalised to its bar).

### VIII. Product: Rolesmith (1.0 col) + optional Fig. 3
Points:
- Flow: a hiring manager drafts a role, HR reviews it, then the role is posted. Screens show **reasons, never
  percentages**.
- Four requirement sections: *Needed for your tasks* · *Also common for this role* · *Company standard* (5
  ESCO-mapped communication skills) · *Added by you*.
- Privacy: only employees who opt in are named. People and data are fictional (Northbeam Systems,
  `provenance='sample'`).
- **No live learning:** data ships in versioned releases (taxonomy `v1`, tag `demo-2026-12-11`). Each requisition
  pins its taxonomy version. The feedback-loop argument (see the gap list) is given as design reasoning, citing
  Sculley et al.
- Stack: FastAPI + PostgreSQL on Azure (Flexible Server B1MS) + a Netlify UI. Embeddings run locally (bge-small).
  A local SQLite fallback exists.
- Move from Supabase: it used 6.8 GB of the 5 GB free egress, because every API start pulled about 97 MB. Its load
  p95 was 2.9 s against a 1 s bar.
- Live checks on Azure: p95 **359 ms** client / 261 ms server, over 35,140 requests with 20 users for 300 s and
  0 errors. This used keep-alive connections. Without them, p95 is 1,635 ms and fails the bar; the paper says so.
  Tests: 554 pass on Postgres, and UI e2e passes 16/16.

| Number | Source |
|---|---|
| Reasons, no percentages | `README.md:20`, `docs/HANDOFF_2026-12-05.md:55` |
| Four sections | `docs/ui_integration_notes.md:80`, `PROJECT_CHECKLIST.md:85` |
| Opt-in naming; fictional | `README.md:12,21-22`, `docs/write_side_plan.md:255-258` |
| No live learning; releases | `docs/HANDOFF_2026-12-05.md:56`, `docs/releases/demo-2026-12-11.md:3,15-18`, `docs/write_side_plan.md:29` |
| Stack | `README.md:91-92`, `docs/demo_runbook.md:225-230` |
| Supabase 6.8/5 GB; 97 MB/start | `docs/HANDOFF.md:28`, `docs/demo_runbook.md:154-156` |
| Supabase p95 2.9 s | `docs/HANDOFF_2026-12-05.md:306` |
| p95 359.1 / 261.3 ms; 35,140 req; 0 errors | `reports/integration/azure_live_checks.json:68-77` |
| No keep-alive p95 1,635 ms | `reports/integration/azure_live_checks.json:31-38` |
| 554 tests pass; UI e2e 16/16 | `reports/integration/azure_live_checks.json:4-15,161` |

**Fig. 3 (optional):** a cropped screenshot of the four-section requirements page, from the sample data only.
It must show no posting text, no e-mails and no news strip. If the page goes over 6, this figure is dropped first.

### IX. Limitations (0.4 col)
- Thin evidence per link: the median is 1, and 34 of 100 displayed groups are empty.
- All eval labels are LLM-made: the held-out skill gold, the initiative gold, and the AI-assisted task gold.
  The task test set is sealed and not scored. No precision check of the map exists (135 rows unlabelled).
- Legal is the weakest sector everywhere: F1 0.70; contracts has only 10 postings and stability 0.49.
- Only 54.7% of the shown skills stay in the top 5 in ≥ 80% of resamples.
- The sample people are fictional, so consent is simulated.
- The postings come from one month of 2024 (see the gap list on "2023–24"), US only, LinkedIn only.

### X. Conclusion and future work (0.3 col)
- What holds: evidence-quoted extraction, O\*NET anchoring, and role-level lists.
- What does not hold: home-made clusters as the product's backbone, and duty matching.
- Next: LLM linking with evidence (E24), human gold for the sealed task test, real consented data with Workhuman.

### Back matter (0.3 col)
- AI-use disclosure: Claude Code helped write code and drafts, and Claude, GPT and Haiku models did the labelling
  and reviews. All decisions were made by the authors, and all numbers were checked against the repo.
- Acknowledgment: `[Instructor name]`, and Workhuman as industry partner ("not a Workhuman product").

---

## 3. Planned references (18; each is verified by web search in Step 2, and unverifiable ones are dropped)

1. le Vrang et al. 2014, ESCO, *IEEE Computer*.
2. Peterson et al. 2001, O\*NET, *Personnel Psychology*.
3. O\*NET 31.0 database (web, USDOL/ETA).
4. Lightcast Open Skills (web).
5. Zhang et al. 2022, SkillSpan, NAACL.
6. Khaouja et al. 2021, skill identification survey, *IEEE Access*.
7. Nguyen et al. 2024, LLMs for skill extraction (NLP4HR workshop).
8. Reimers & Gurevych 2019, Sentence-BERT, EMNLP.
9. Xiao et al. 2024, C-Pack / BGE, SIGIR.
10. Wang et al. 2020, MiniLM, NeurIPS.
11. McInnes et al. 2018, UMAP, arXiv.
12. Campello et al. 2013, HDBSCAN, PAKDD.
13. Hennig 2007, cluster-wise stability, *CSDA*.
14. Chang et al. 2009, "Reading tea leaves", NeurIPS.
15. Brin et al. 1997, lift ("interest"), SIGMOD.
16. DuMouchel 1999, Gamma–Poisson shrinker, *Am. Statistician*.
17. Nosek et al. 2018, pre-registration, *PNAS*.
18. Sculley et al. 2015, hidden technical debt (feedback loops), NeurIPS.
19. (optional) The Kaggle dataset (Koneru), as a data citation.

---

## 4. Story vs repo: gaps and corrections

**In the story, but not found or different in the repo:**
1. **The "feedback-loop argument" for no live learning is not written anywhere.** The repo only says "No live
   learning. Data ships in versioned releases" (`docs/HANDOFF_2026-12-05.md:56`). The session logs have the same
   line and no argument. The plan: write it as design reasoning with a citation, not as a result.
2. **"2023–24 postings":** the dataset is *named* "2023-2024", but the postings were listed between 2024-03-24 and
   2024-04-20. The paper will say "listed March–April 2024".
3. **"Task extraction v3.1.1":** the 2,000-posting run used v3.1. v3.1.1 is v3.1 with the retry off.
4. **"0.96"** is the strict F1 of one run against another (100 postings), not a percentage agreement.
   No independent test score exists, because E14–E25 are sealed.
5. **"Most fell apart when 20% removed":** the precise figure is 68.7% dissolved (Jaccard < 0.50).
6. **"200 bootstraps"** is the keep rule for a link. The 0.725 stability comes from a different test
   (20 × 80% subsamples). The paper keeps them apart.
7. **"Hard-case suite 19/22":** that is only the UI's in-scope category. The full suite is API 57/65 and
   UI 48/51.
8. **"Live p95 359 ms"** holds only with keep-alive connections. Without them it is 1,635 ms (fails).
9. **"Many topics have no stable core":** 140 of 343 are counted on the 343-topic run, not on the 481 nodes.
10. **Licence:** the README says CC BY-SA 4.0, and an old Sprint 2 slide draft says CC0. I'll use CC BY-SA 4.0
    (from the Kaggle metadata). **Please confirm on the Kaggle page.**
11. **Instructor name:** not in the repo, so it stays a placeholder (as you planned).
12. **Who did what** per person is only partly recorded. Is a contributions line needed?

**In the repo, but missing from the story (my suggestion for each):**
1. **The initiative test (the brief's end goal!):** 30 LLM-labelled initiatives, scored once on 20:
   task nDCG@10 0.254 and skill nDCG@10 **0.051** (Legal 0.000), `reports/initiatives/test_score.md:13`.
   Test v2 was never scored. → **Include it in VII as an honest weak result.** Leaving it out would hide the brief's
   main use case.
2. Logged deviations: Haiku rejected without human review, and LLM gold instead of human gold. → Include them
   (they are already in III/IV).
3. Sprint 1–2 history: a human gold set of 100 postings, human–human F1 0.63, and Qwen on Groq F1 0.66 / 0.74.
   → One sentence: it shows why the project moved to LLM gold and pre-registration.
4. Rank instability: only 54.7% of shown skills stay in the top 5 (`reports/integration/map_stability.json:158-172`).
   → Add to the limitations.
5. Costs: skills batch $9.42, tasks $16.91, total about $38.50 (`README.md:59`). → One line; cost is part of
   reproducibility.
6. The intrusion test: no result exists for the final clustering (the answer column is empty). An older
   single-reviewer test on the Oct-23 clustering got 15/24 = 0.625 (chance 0.20), on branch
   `feature/sprint4-gold-validation-intrusion-v2`. → Leave it out, or add one hedged sentence. It is not the
   final model.
7. Lochan's eval25 task F1 0.874 (branch `feature/task-extraction-validation`). The plan says not to report it as
   final. → Leave it out.

**Session-log fallback:** I used it only for item 1 (the feedback-loop argument). It added nothing beyond the repo.
I quote nothing from it.

---

## 5. Open questions for Step 2
1. **No LaTeX compiler is installed** on this machine (no `pdflatex` or `latexmk`). The options are to install
   MiKTeX, or to use Tectonic, a single exe with no admin rights needed. Either way, I'll ask you first.
2. Include the initiative test (gap item 1)? My recommendation is yes.
3. Is the screenshot (Fig. 3) worth the space? My recommendation is to keep it optional.
