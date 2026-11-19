# eval180 run log

One line per run (or block). Settings in each run folder's `run.json`.

| date | prompt | model | settings | set | postings | folder / status |
|---|---|---|---|---|---|---|
| 2026-11-15 | v8 | qwen/qwen3.8-27b (Groq) | typed skill/knowledge/tool, temp 0, reasoning hidden, delay 40 | dev_150 (masked) | 17 done | ABANDONED (plan changed to Claude); never compared |
| 2026-11-15 | v9 | qwen/qwen3.8-27b (Groq) | same as above | dev_150 (masked) | 10 done | ABANDONED; never compared |
| 2026-11-15 | v8 | claude-sonnet-5-5 | Batch API, cached system (5m), typed strict JSON, effort medium, thinking adaptive (default), max_tokens 16000, temperature not settable | dev_150 first 10 | block 1: 10/10 done, 0 failed, 243 items, $0.0606 (msgbatch_01MhnHMGoaFoeDhKBRQtS8Er) | runs/v8_claude-sonnet-5-5_2026-11-15 |
| 2026-11-15 | v9 | claude-sonnet-5-5 | same as v8 row | dev_150 first 10 | block 1: 10/10 done, 0 failed, 248 items, $0.0633 (msgbatch_01MqjNCWPDLrTqyFx3S3pVUU) | runs/v9_claude-sonnet-5-5_2026-11-15 |
| 2026-11-15 | v8 | claude-sonnet-5-5 | as block 1 | dev_150 (all) | 150/150 done, 0 failed, 3,555 items, $0.886 total ($0.0059/posting) | runs/v8_claude-sonnet-5-5_2026-11-15 (+ msgbatch_01BEN6s1Qk64uYfCwbEB9tw3) |
| 2026-11-15 | v9 | claude-sonnet-5-5 | as block 1 | dev_150 (all) | 150/150 done, 0 failed, 3,577 items, $0.918 total ($0.0061/posting) | runs/v9_claude-sonnet-5-5_2026-11-15 (+ msgbatch_013b57WVhDone45LjMs8D3iB) |
| 2026-11-15 | v9 (repeat 1, noise check; NOT in the comparison) | claude-sonnet-5-5 | as block 1 + repeat=1 (new cache key) | dev_150 first 10 | 10/10 done, 244 items, $0.060 | runs/v9_repeat1_claude-sonnet-5-5_2026-11-15 (msgbatch_01DXBWbPMypabefHGH2kK7Px) |
| 2026-11-15 | v8 (repeat 1, noise) | claude-sonnet-5-5 | as block 1 + repeat=1 | dev_150 (all) | 150/150 done, 3,574 items, $0.889 | runs/v8_repeat1_claude-sonnet-5-5_2026-11-15 (msgbatch_01TYJKrwFxz3svBQF8vsFPio) |
| 2026-11-15 | v9 (repeat 1, noise; first 10 earlier) | claude-sonnet-5-5 | as block 1 + repeat=1 | dev_150 (all) | 150/150 done, 3,585 items, $0.921 total | runs/v9_repeat1_claude-sonnet-5-5_2026-11-15 (+ msgbatch_01617Jm5Z8Hc1kx1x6uJJoL3) |

## Pre-registered decision rule: v8 vs v9 (written 2026-11-15, before any verdict was filled)

- Review set: `data/eval/review/review_sample_150.xlsx` = random sample (seed 42) of the consistent-difference rows
  (`consistent_v8_vs_v9.xlsx`, rows with an empty `possible_same` only): 25 "v8 only (both runs)" + 25 "v9 only
  (both runs)" per sector (fewer if a cell has fewer rows). Dhanush fills `verdict` (correct / wrong / unsure).
- Metric: per prompt, wrong rate = wrong / (correct + wrong). "unsure" is excluded from the rate and its count is
  reported separately; blank rows are not scored.
- Interval: bootstrap 95% CI (10,000 resamples, seed 42, resampling postings) for D = v9 wrong rate − v8 wrong rate,
  per sector and overall (`scripts/score_review.py`).
- **Decision (overall):** choose **v9** unless the overall CI for D lies entirely above 0 (then choose v8).
  If the CI includes 0 but the point estimate leans toward v8 (D > 0), Dhanush reviews the remaining rows of
  the full sheet before deciding. Per-sector intervals are reported but do not decide.
- 2026-11-15: **Review done blind to prompt.** Dhanush fills `verdict` in `review_sample_150_BLIND.xlsx` (no found_in /
  type columns, rows shuffled with seed 7, `row_id` added). The prompt key (`row_id` → found_in, type) is in
  `review_sample_150_KEY.csv`, which Dhanush does not open; `score_review.py` joins verdicts to it by `row_id`.
- 2026-11-16: **Second human pass:** Dhanush re-judged all 150 rows after Claude's rule-consistency check; verdicts
  entered via an Excel formula listing the rows he judged wrong, then converted to values. Claude changed one verdict
  (R118 'analytical thinking' wrong→correct) for consistency with the 13 'analytical skills' rows; score reported
  with and without it. Final: 115 correct / 34 wrong / 1 unsure. Scored sheet: `review_sample_150_BLIND.xlsx`
  (values); the formula version is kept as `formula_backup_BLIND_1.xlsx` (not scored).

## Prompt decision (2026-11-16)

- **DEVIATION from the pre-registered rule:** the rule asked for reviewing the remaining rows (CI includes 0, leans to
  v8). Not done: D = +0.03 with CI ±0.12; the ~214 remaining non-possible_same rows would shrink the CI to about
  ±0.08, still unlikely to resolve a 3-point difference. Decision: v8 and v9 judged equivalent within measurement
  precision; v9 chosen on secondary grounds (Legal stability 0.83 vs 0.79, 0 real certification leaks in both,
  alignment with rules v5, v9a builds on v9). Final prompt will be tested on the surprise set.

## Pre-registered decision rule: model choice, prompt v9 (written 2026-11-16, before any Haiku/Opus run)

- Haiku vs Sonnet: choose Haiku unless the interval for (Haiku wrong − Sonnet wrong) lies entirely above 0.
- Opus vs Sonnet: choose Opus only if the interval for (Sonnet wrong − Opus wrong) lies entirely above 0.
- Ties go to the cheaper model.
- Review sets: blinded consistent-difference sheets (Haiku vs Sonnet, Opus vs Sonnet), 15 items per side per sector;
  wrong rate and bootstrap 95% CI over postings as in the v8 vs v9 rule.

## Step 4 runs (prompt v9, Batch API, effort medium, cached system prompt; 2026-11-16)

| date | prompt | model | postings | result | run folder |
|---|---|---|---|---|---|
| 2026-11-16 | v9 | claude-haiku-5-5 | dev_150 (all) | 150/150, 3,537 items, $0.100 | runs/v9_claude-haiku-5-5_2026-11-16 (msgbatch_01LA3YpoYYJUZF43HwaFHusr) |
| 2026-11-16 | v9 | claude-opus-5-5 | dev_150 (all) | 150/150, 3,968 items, $1.800 | runs/v9_claude-opus-5-5_2026-11-16 (msgbatch_0124kFX91CmA8h622BSmcZdE) |
| 2026-11-16 | v9 (repeat 1, noise) | claude-haiku-5-5 | 30 (10/sector, seed 3) | 30/30, 707 items, $0.019 | runs/v9_repeat1_claude-haiku-5-5_2026-11-16 (msgbatch_016PqHDwo1QbkmtaNeRJRrRZ) |
| 2026-11-16 | v9 (repeat 1, noise) | claude-opus-5-5 | 30 (10/sector, seed 3) | 30/30, 783 items, $0.358 | runs/v9_repeat1_claude-opus-5-5_2026-11-16 (msgbatch_01K383Wx3oDXg1KhD96cg44X) |

Sonnet noise uses the existing v9_repeat1 Sonnet run (same settings, all 150) restricted to the same 30 postings; no new
Sonnet calls. Blinded sheets: `review_haiku_vs_sonnet_BLIND.xlsx`, `review_opus_vs_sonnet_BLIND.xlsx` (90 rows each,
15 per side per sector, seed 42, shuffled seed 7, near-matches excluded); keys in `*_KEY.csv`, not opened by Dhanush.

## Model decision so far (2026-11-16, before any model review scoring)

- **DEVIATION:** Haiku 5.5 rejected without human review, on stability and evidence grounds added after seeing the noise
  results (Legal noise 0.50 vs Sonnet 0.83; evidence-not-verbatim 8.7 vs 1.3 per 100 postings). The pre-registered
  rule covered wrong rates only. Haiku review sheet not filled.

## Opus vs Sonnet review (logged 2026-11-17, before scoring)

- Sheet: `data/eval/review/Dashboards Review Updated.csv` = the filled `review_opus_vs_sonnet_BLIND.xlsx` (90 rows).
  Reviewers (all human, own label words): rows 1–19 Dhanush, 20–80 Priyanka, 81–90 Lochan.
- Mapping (trim, ignore case): skill → correct, not a skill → wrong, unsure / confused → unsure. Reviewers judged
  skill vs not-skill; label fidelity (rule D) was not separately judged.
- The 24 unsure rows were adjudicated by majority vote of three LLMs (Claude, Gemini, GPT), blind to model, no key
  access (`opus_sonnet_verdicts_adjudicated.csv`): 14 unanimous, 6 by majority, 4 tied → unresolved (excluded).
  Human verdicts remain PRIMARY; the vote is SECONDARY only.
- Checked before scoring: row_ids match `review_opus_vs_sonnet_KEY.csv` exactly (90, no duplicates); items and
  sectors match the blind sheet; final_verdict differs from verdict_mapped only on the 24 unsure rows.

## Prompt v9a (2026-11-17)

- `prompts/skill_extraction_v9a.txt` = merged version (renamed from `skill_extraction_v9a_merged.txt` on Dhanush's
  confirmation; contains "coach and train new analysts", not "eager listener"). Changes: `prompts/v9a_CHANGES.md`.
- Leakage check (mechanical; no surprise text displayed): all 183 quoted phrases and 1,775 five-word sequences of the
  prompt vs dev_150 and surprise_30. 0 five-word matches; quoted matches only generic labels (1–2 words) or phrases
  already in v9 / rules v5. Passed.
- Rules v5.1 written as `data/gold/LABELING_RULES_v5.1.md` (v5 kept), incl. the G3 document rule.
- Run plan: v9a + v9a_repeat on dev_150, claude-sonnet-5-5, same settings as v9 (Batch API, effort medium, cached
  system prompt). Worst-case projection $1.74 per run; v9a submitted first, repeat only if total stays under $3.

| date | prompt | model | settings | postings | result | run folder |
|---|---|---|---|---|---|---|
| 2026-11-17 | v9a | claude-sonnet-5-5 | as v9 | dev_150 (all) | 150/150, 3,281 items, $0.774 | runs/v9a_claude-sonnet-5-5_2026-11-17 (msgbatch_01KRZdkVbsZfByGK9gLy3CM8) |
| 2026-11-17 | v9a (repeat 1, noise) | claude-sonnet-5-5 | as v9 + repeat=1 | dev_150 (all) | 150/150, 3,258 items, $0.760 | runs/v9a_repeat1_claude-sonnet-5-5_2026-11-17 (msgbatch_016WeCcaJvxVUBmZe4DTjLSM) |

Blind sheet `review_v9_vs_v9a_BLIND.xlsx` (90 rows: 15 per side per sector from the consistent differences, near-matches
excluded, seed 42, shuffled seed 7); key `review_v9_vs_v9a_KEY.csv` (not opened by Dhanush).

## Pre-registered decision rule: v9 vs v9a (written 2026-11-17, before any verdict on review_v9_vs_v9a_BLIND.xlsx)

Pre-registered v9 vs v9a rule: from the blind review, estimate w1 = wrong share of v9-only items, w2 = wrong share of
v9a-only items (unsure excluded). Net benefit of v9a = 535·(2·w1 − 1) + 346·(1 − 2·w2) (wrong items removed and correct
items gained count +1; correct items lost and wrong items added count −1). Bootstrap 95% CI over postings. Choose v9a
unless the CI lies entirely below 0. Ties go to v9a.
(535 / 346 = consistent-difference rows "v9 only (both runs)" / "v9a only (both runs)", reports/eval180/consistency_v9_vs_v9a.md.)

## v9 vs v9a review (logged 2026-11-17, before scoring)

- **DEVIATION from a fully human review.** Both review files are AI reviews, not human reviews:
  - `review_v9_vs_v9a_natural_notes.xlsx` (sheet "Review") = AI-assisted: GPT proposed verdict options per row,
    Dhanush chose each one; notes written by GPT. 46 correct / 23 wrong / 21 unsure.
  - `review_v9_vs_v9a_CLAUDE.xlsx` = independent Claude review, blind to prompt, judged under v9a / rules v5.1.
    44 correct / 46 wrong / 0 unsure.
- Checked before scoring: both files have the 90 row_ids of `review_v9_vs_v9a_KEY.csv` exactly (no duplicates, no
  prompt column); posting_id, item and sector match the blind sheet.
- Scoring: `score_review.py`, pre-registered net-benefit rule (above), each file separately.

## v9 vs v9a scored, and LOCK (2026-11-17)

| Review (AI, see deviation above) | w1 v9-only wrong | w2 v9a-only wrong | unsure v9 / v9a | net benefit of v9a | 95% CI | pre-registered decision |
|---|---|---|---|---|---|---|
| natural_notes (GPT options, Dhanush chose) | 0.400 | 0.265 | 10 / 11 | +55.8 | −162.2 to +277.9 | v9a (tie rule) |
| CLAUDE (independent, blind) | 0.622 | 0.400 | 0 / 0 | +200.0 | +21.0 to +379.2 | v9a |

Reports: `reports/eval180/score_review_review_v9_vs_v9a_natural_notes.md`, `..._CLAUDE.md`.

**LOCKED: prompt v9a (`prompts/skill_extraction_v9a.txt`) + claude-sonnet-5-5**, Batch API, effort medium, cached system
prompt, thinking default. Grounds: equal stability (Jaccard with own repeat 0.846 for v9 and v9a), 0 evidence-not-verbatim
and 0 generic-duty-word violations (v9: 1.3 and 0.7 per 100), the 11 v9 bugs fixed, the pre-registered tie rule, and both
AI reviews choosing v9a. Caveat: no fully human review of v9 vs v9a; the surprise set (human labels) is the final check.

## Sprint 5 production batch: batch3s (logged 2026-11-17, before submitting)

- Sample: 2,000 postings from the 3-sector pool (`scripts/make_batch3s.py`): IT 667, Legal 667, AI/Data 666, seed 42;
  same filters and classifier as the eval set (800–8,000 chars, mostly English, duplicate texts dropped); pool 4,378 →
  4,143 after excluding every eval180 posting (dev + surprise + spares) and the old gold, by job ID and identical text
  (235 removed). Rows shuffled (seed 42); contacts masked with gold_tool.hide_contacts. Overlap with eval180 / gold: 0.
  IDs: `data/batch/batch3s_2000_ids.csv` (committed); text: `data/batch/batch3s_2000.csv` (gitignored).
- Run: prompt v9a + claude-sonnet-5-5, Batch API, effort medium, cached system prompt (same settings as the eval
  runs), 4 chunks of 500 in file order (chunk sectors: 1 IT 182 / AI 172 / Legal 146; 2 169/162/169; 3 167/142/191;
  4 156/183/161). Outputs: `data/batch/runs/batch3s_v9a_claude-sonnet-5-5_<date>/`.
- **Cost rule (replaces "projected ≤ $12"):** submit chunk 1; when it returns, compare its actual cost per posting with
  the measured v9a dev cost ($0.0052). Continue automatically only if within +30% (≤ $0.00676/posting) and cumulative
  actual spend stays under $25 (each next chunk also needs cumulative actual + its worst-case projection < $25);
  otherwise stop and report. (Applied after every chunk, not only chunk 1.)

| date | prompt | model | postings | result | run folder |
|---|---|---|---|---|---|
| 2026-11-17 | v9a (production, batch3s) | claude-sonnet-5-5 | batch3s_2000, 4 chunks | 2,000/2,000 done, 0 failed, 39,821 items (5 postings with 0 items), $9.42 ($0.00471/posting; chunks $0.00479 / 0.00470 / 0.00472 / 0.00464, all within the cost rule); cumulative $16.85 | data/batch/runs/batch3s_v9a_claude-sonnet-5-5_2026-11-17 (msgbatch_01WeyDkiMQ37CpirJVLkjgU2, _01M2akWpfH5TEfh57TgaCFMP, _016tS5DPqTt5utxderjRmgUA, _01AQF3LWizi934WzoVc9fmaw) |

- 2026-11-17: the 5 batch3s postings with 0 items (li_3898177418, li_3894285308, li_3901341715, li_3894284415,
  li_3891247863; all Legal) are **correctly empty**: pitch-style attorney ads; practice-area experience is excluded by
  the v9a / rules v5.1 "broad occupational experience" rule. li_3891247863: title "Paralegal" but the text hires a
  first-year attorney (title/role mismatch noted). No rerun.
- 2026-11-17: surprise labelling workbooks built (`scripts/make_surprise_split.py`, seed 21, stratified round-robin):
  Dhanush AI/Data 4 · IT 3 · Legal 3; Priyanka IT 4 · AI/Data 3 · Legal 3; Lochan Legal 4 · AI/Data 3 · IT 3
  (`data/eval/surprise_assignment.csv`, local). Row 1 note: "Label by hand from the posting text only. No AI tools, no
  model output." Surprise hash checked unchanged before building. `src/evaluate.py --allow-surprise --run` built and
  tested on dev postings with made-up labels (the surprise set was not scored).

## 2026-11-17: surprise set, final run (DEVIATION: LLM gold, no human gold)
- **DEVIATION.** The surprise labels are not human. Gold file: `data/eval/review/surprise_gold_GPT_and_CLAUDE.csv`
  (local, gitignored), columns `gold_gpt`, `gold_claude`, `gold_agreed_strict`. No human gold: two LLM labellers
  under rules v5.1. This replaces the plan "humans label only, no AI tools" (workbook note above).
- Inter-labeller agreement (GPT vs Claude, as reported by Dhanush): strict 0.77, lenient 0.84; Legal 0.64 / 0.76.
- Scoring (fixed before the run): **PRIMARY = `gold_gpt`** (a different model family from the extractor).
  Sensitivity: `gold_claude` and `gold_agreed_strict`. Metrics: strict, lenient, strict+alias F1, overall and per
  sector, with miss/extra lists. One run only, then stop; nothing is tuned on the result.
- Run: prompt v9a + claude-sonnet-5-5 (the locked setup, same settings as batch3s), 30 surprise postings, text masked
  with gold_tool.hide_contacts (the text the labellers saw). `scripts/claude_batch_eval.py --allow-surprise` (new).

| date | prompt | model | postings | result | run folder |
|---|---|---|---|---|---|
| 2026-11-17 | v9a (FINAL, surprise) | claude-sonnet-5-5 | surprise_30 (masked) | 30/30 done, 0 failed, 598 items, $0.148; cumulative $17.00. F1 strict / lenient / alias: **PRIMARY gold_gpt 0.80 / 0.85 / 0.80** (AI/Data 0.82/0.87, IT 0.83/0.88, Legal 0.70/0.77); gold_claude 0.79 / 0.84 / 0.79 (Legal 0.78/0.82); gold_agreed_strict 0.77 / 0.79 / 0.77 (P 0.67, R 0.91; Legal 0.71/0.71). Alias mapping changed nothing. Scored once; reports `reports/eval180/surprise_score_surprise_v9a_*__<gold>.md` | data/eval/runs/surprise_v9a_claude-sonnet-5-5_2026-11-17 (msgbatch_01CEhSZMyCCJq3nmqMKALyPS) |

## 2026-11-18: Sprint 3 rerun on batch3s + 3-sector library rule (fixed before running build_library)
- Sprint 3 rerun (same settings as Sprint 3: bge-small-en-v1.5 @5c38ec7, HDBSCAN min size 10, min_samples 1, UMAP 10D,
  seed 42; empty evidence-corrections file): 39,821 mentions → 12,053 keys → 11,839 canonical skills; 406 topics,
  noise 22.0% of skills / 19.4% of mentions; stability subsample AMI 0.860, median topic Jaccard 0.530, 46% of
  topics dissolve. Folder `data/processed/sprint3_batch3s_2026-11-18/` (gitignored).
- **Library rule `library-3s` (replaces library-v2 for the 3-sector data):** a skill is **cross-sector** if it
  appears in **≥ 2 of the 3 sectors (AI/Data, IT, Legal) with ≥ 3 postings in each** of those sectors. Sector =
  the batch3s sample sector (`data/batch/batch3s_2000_ids.csv`). No other filter (the old ≥ 5 postings, ≥ 4/8
  sectors and top-share ≤ 50% rules are not used). Status, entropy (now over 3 sectors), templates, transversal
  groups and links stay as in library-v2.
- Result (library-3s, `canonical/library_3s/`): **254 cross-sector skills** (57 in all 3 sectors, 197 in 2; 222
  confirmed ≥ 10 postings; 45 were HDBSCAN noise); 57 transversal groups flagged; 1,270 links kept (669 strong);
  1,995 postings with items (5 empty Legal postings).
- 2026-11-18: NightlyGreenhouse removed from the pipeline (task disabled, run script exits); see docs/HANDOFF.md.
- 2026-11-18: reference linking of the 11,839 rerun skills (`src/link_reference.py --skills/--out`, ESCO v1.2 + O*NET
  31.0, thresholds 0.85 / trait 0.88, unchanged): known_skill 41.2% of skills / 65.9% of mentions (626 exact, 4,249
  meaning; ESCO 3,464, O*NET 1,411), trait 0.1% (14 skills), new_candidate 58.7% / 34.1%. Per sector (skills /
  mentions known): AI/Data 48% / 72%, IT 42% / 62%, Legal 41% / 63%. Lightcast not read.
- 2026-11-18: **Lightcast added as a third reference (rule change by Dhanush; replaces "Lightcast files are never
  read").** Libraries: `sprint-5/lightcast_reference_library_{AI_Data,IT,Legal}.xlsx` = **selected sub-categories,
  hand-copied** (8,286 unique names). Only `skill_name` is read (sheet Library); the decision columns
  (counts_under_our_rules, rule, lightcast_type, note) are never read and never accept or reject a skill. Matching:
  exact → normalised → bge-small cosine ≥ 0.85 (same bar as ESCO). Combined verdict: ESCO/O*NET first (a trait stays a
  trait); Lightcast fills only new_candidate items. Output (private, gitignored): `canonical/skill_links_3ref.csv`
  (link_source esco / onet / lightcast, match type). Lightcast names stay out of public outputs.
  Known share, unique / mentions: ESCO 29% / 46%, O*NET 12% / 20%, ESCO+O*NET 41% / 66%, Lightcast 40% / 54%,
  **combined 59% / 80%** (AI/Data 67% / 86%, IT 62% / 79%, Legal 51% / 72%). Lightcast covers **2,136 of the 6,953**
  previously unmatched skills (383 exact, 78 normalised, 1,675 meaning); 4,817 remain unmatched.
- 2026-11-18: `review_unmatched_sample.xlsx` (local, gitignored, in the rerun folder): 283 still-unmatched skills =
  100 random (seed 42) + 188 in ≥ 5 postings (5 overlap); sector, postings, 2 evidence phrases, verdict dropdown
  (real skill / noise / unsure).
- 2026-11-18: Sprint 4 on the 406 topics: naming with claude-sonnet-5-5 (prompt topic_naming_batch_v1 unchanged,
  10 topics/request, Batch API, effort medium), projected $0.77 (go rule < $3). Hierarchy: Ward on topic centroids,
  cut chosen by the pre-set rule (L2 40–80, top 8–15) among the Sprint 4 v1 candidate cuts A–D.
- Result (Sprint 4 on batch3s): 406/406 topics named (msgbatch_012SooR8XPoJteU4cof4jiQg, $0.263; cumulative $17.26).
  Flags: ok 255, mixed 125, vague 24, not_a_skill 2 → 151 topics to review. Cut **B** (L2 80 / L3 25 / L4 8) is the
  only candidate cut inside the pre-set rule. Stability AMI L2 0.74 / L3 0.66 / L4 0.63. Cross-sector branch: 254
  skills (209 in topics, 45 HDBSCAN noise); 57 transversal topics. Outputs: `<run>/sprint4/` (gitignored),
  `reports/sprint4_3s/` (summary.md, topics_hierarchy.csv; no posting text, no Lightcast).

## 2026-11-18: Sprint 3–4 embedding fix (rule fixed before rerunning)
- Sprint 3–4 embedding fix: embed 'skill name: most frequent evidence phrase' instead of the bare name (no LLM). Keep
  the new run only if flagged-topic share (now 37%) drops and subsample AMI does not fall by more than 0.02. Same
  HDBSCAN/UMAP/Ward settings and cut rule.
- Baseline (bare name, run of 2026-11-18): 406 topics, flagged 151/406 = 37.2% (mixed 125, vague 24, not_a_skill 2),
  subsample AMI 0.860 → the new run must have flagged share < 37.2% and subsample AMI ≥ 0.840.
- Details: same canonical skills (11,839), same model bge-small-en-v1.5 @5c38ec7, L2-normalised; evidence phrase =
  the most frequent evidence string among the skill's mentions (canonical key, all alias members; ties → first in
  file order). Renaming: claude-sonnet-5-5, same prompt and payload (payload shows skill names only), go if < $1.
- Result (name + evidence, `canonical_ev/`, `sprint4_ev/`): 378 topics, noise 24.7% of skills / 18.9% of mentions,
  subsample AMI 0.856, median topic Jaccard 0.523; renamed 378/378 (msgbatch_01Tgu9HtkY48WZ4kgpdHqNv9, $0.249;
  cumulative $17.51); flags ok 264, mixed 106, vague 8, not_a_skill 0 → **flagged 114/378 = 30.2%**. Cut B again
  (only cut in the rule); hierarchy AMI L2 0.73 / L3 0.69 / L4 0.64; Cross-sector 254 skills (203 in topics, 51 noise).
  Note: for 6,162 skills the most frequent evidence equals the name ("python: python").
- **Rule applied: flagged 30.2% < 37.2% and AMI 0.856 ≥ 0.840 → KEEP the name + evidence run.** The bare-name run
  stays on disk for comparison.

## 2026-11-18: Embedding fix 2 (rule fixed before running)
- Embedding fix 2: for skills whose most frequent evidence equals the skill name, embed 'name: surrounding sentence of
  that evidence' (from the posting text); others keep 'name: evidence'. Keep the new run only if flagged share drops
  below 30.2% by at least 3 points and subsample AMI does not fall by more than 0.02. Same settings and cut rule. This
  is the last embedding iteration; after it, the kept run goes to review.
- Thresholds against the kept name + evidence run: flagged share ≤ 27.2% and subsample AMI ≥ 0.836.
- Details: "equals" = lowercase/trimmed evidence == skill_key (6,162 skills). Sentence = the sentence of the posting
  description (masked text in data/batch/batch3s_2000.csv) that contains the first occurrence of that evidence, in
  the first posting (file order) where it occurs; split on . ! ? ; and line breaks, trimmed, max 40 words around the
  evidence; if not found, keep 'name: evidence'. Same bge-small model, HDBSCAN/UMAP, naming prompt, Ward cut rule.
- Result (name + sentence, `canonical_sent/`, `sprint4_sent/`): 6,081 of 6,162 name-equal skills got a sentence (81
  fallback). 342 topics, noise 29.2% / 24.4%, subsample AMI 0.844, median topic Jaccard 0.444 (61% dissolve);
  renamed 342/342 ($0.233; cumulative $17.74); flags ok 221, mixed 107, vague 12, not_a_skill 2 → **flagged 121/342 =
  35.4%**. Cut B; hierarchy AMI L2 0.77 / L3 0.75 / L4 0.65.
- **Rule applied: flagged 35.4% is not ≤ 27.2% → REJECT. Kept run = name + evidence (`canonical_ev/`, `sprint4_ev/`).**
  Last embedding iteration; the kept run goes to review: `review_flagged_topics_ev.xlsx` (114 flagged topics: mixed
  106, vague 8; local, gitignored; verdict keep / split / merge-into / rename).

## 2026-11-18: LLM reviews of the kept run (name + evidence), logged before applying
- **Unmatched skills (AI-assisted review, not human):** `review_unmatched_sample_FINAL.xlsx`, column `final`. GPT and
  Claude reviewed independently; 96% agreement on definite rows; disagreements → unsure. **Random-100 result: 79 real
  / 11 noise / 10 unsure = the noise estimate for unmatched skills** (~11%, up to 21% if every unsure is noise). All
  283 rows: 253 real / 16 noise / 14 unsure. **No skill is dropped (rule E);** the 16 "noise" skills are only recorded
  in a flag column (`review_noise_flag`).
- **Flagged topics (LLM review, not human):** `review_flagged_topics_FINAL.xlsx`, columns `final_verdict` + `new_name`.
  GPT marked 113/114 as split (blanket); final verdicts are Claude's: 81 split, 31 keep, 2 rename, 0 merge.
- **How verdicts are applied (`scripts/apply_topic_review.py`, fixed before running):** keep → unchanged; rename →
  `new_name`; split → k-means on the topic's member vectors (canonical_ev embeddings, seed 42, n_init 10), k ∈ {2, 3,
  4} with the best cosine silhouette among k whose every part has ≥ 5 skills (none → topic kept, noted). Only the
  split parts are renamed (claude-sonnet-5-5, same prompt and payload, go if < $1); other topics keep their names.
  Hierarchy: same Ward cut rule and Cross-sector branch; transversal flags recomputed (build_library, library-3s).
- Result (`sprint4_ev_reviewed/`, `reports/sprint4_3s_ev_reviewed/`): split 50 of 81 split-verdict topics into 112 parts;
  31 could not be split (no k with all parts ≥ 5) and stay as they were. Topics 378 → 440. Renamed the 112 parts
  ($0.071; cumulative $17.81): ok 31, mixed 77, vague 4. Model flags overall 145/440 = 33.0% (before 114/378 = 30.2%);
  counting keep/rename verdicts as resolved: 112/440 = 25.5%. Cut B; hierarchy AMI L2 0.75 / L3 0.67 / L4 0.63.
  Cross-sector 254 skills; 59 transversal topics. Noise flags: 16 skills (`review_noise_flag`), none dropped.
  Finding: splitting in the same embedding space does not fix spelling-grouped topics (69% of the parts are still mixed).

## 2026-11-18: Final Sprint 3–4 iteration (all rules fixed before running; last Sprint 3–4 iteration)
- **Archive:** the 440-topic review run (`sprint4_ev_reviewed/`, `canonical_ev/clusters/reviewed/`,
  `canonical_ev/library_3s_reviewed/`) moves to `<run>/archive/review_440/`; its report to
  `reports/archive/sprint4_3s_ev_reviewed/`. Why: k-means splits left 77 of 112 parts mixed. Not used further.
- **Entity resolution (ER), `scripts/entity_resolution.py`, on the 11,839 canonical skills of `canonical_ev/`:**
  - Normalised form: lowercase; every character except a-z, 0-9, `+`, `#` → space; spaces collapsed; plural per
    token (> 3 letters): `ies`→`y`, `ches/shes/xes/sses`→drop `es`, else drop a final `s` unless the token ends in
    `ss/us/is`.
  - Candidate pairs: same normalised form; OR rapidfuzz `ratio` ≥ 90 on the normalised forms; OR bge cosine ≥ 0.92
    on the name + evidence vectors (`canonical_ev/embeddings`); OR acronym ↔ full name: a skill name or any mention
    evidence contains `Full Name (ACR)`, the initials of the full name (ignoring and/of/for/the/&/in/to) equal ACR,
    and both `acr` and `full name` are skills.
  - Version guard: a pair whose digit sequences differ (e.g. oracle 11g vs oracle 12c; python vs python 3) is never
    merged and never sent.
  - Short / ambiguous acronyms: a name with ≤ 3 letters+digits, or in {ad, mdm, cas, san, epic}, or whose mention
    evidence shows ≥ 2 different parenthesised expansions. Pairs with such a name are never auto-merged.
  - Auto-merge: same normalised form (not short/ambiguous). All other candidates → claude-sonnet-5-5 (Batch API,
    effort medium, strict JSON, 25 pairs/request, cached in `cache/anthropic/entity_resolution/`; key = model +
    prompt sha + settings + payload): both names + one evidence each (the longest distinct evidence string among the
    skill's mentions) → `same` / `different` / `unsure` + stated meaning. Merge only `same` (never related / broader /
    narrower / different versions); for short/ambiguous acronyms also only if a meaning is stated.
  - Groups = connected components of merge edges. A group with > 5 names, or with any pair inside at bge cosine
    < 0.85, is **not merged** and is listed for review (`er_held_groups.csv`).
  - Canonical name of a group = the member with the most mentions (ties → shorter, then alphabetical).
    `canonical_skill_id` = `SK` + first 10 hex of sha1(canonical name).
  - Outputs (local, gitignored): `<run>/canonical_er/entity_resolution.csv` (one row per raw skill key: raw_name →
    alias canonical → canonical_name, canonical_skill_id, method, llm_verdict, stated_meaning), `er_held_groups.csv`,
    `er_check_50.xlsx` (50 random merges, seed 42, correct / wrong). Raw statements are never overwritten.
  - Go rule: projected LLM cost < $2.
- **New base (`canonical_er/`, `sprint4_er/`):** unique skills rebuilt from `prepared_mentions.csv` through
  aliases (R1–R4) + ER; embed text = 'name: most frequent evidence' (as canonical_ev); same bge-small @5c38ec7, UMAP
  10D, HDBSCAN 10 / min_samples 1, seed 42; stability with `src/cluster_stability.py`; library-3s; ESCO/O*NET hints =
  `canonical_ev/skill_links.csv` rows of the canonical names. Full naming with claude-sonnet-5-5 (same prompt and
  payload, go if < $1); Ward cut rule unchanged; Cross-sector branch. The 2 reviewed renames (T0335, T0248 of
  canonical_ev) are applied to the new topic whose members have the best Jaccard with the old topic, if ≥ 0.5.
- **Comparison (on the resolved set), target set** = members of new-base topics flagged `mixed` whose skill key has ≤ 6
  characters or whose display label is an acronym (≥ 2 capitals, no lowercase letters). "Non-mixed topic" = topic
  flag ≠ mixed.
  - **A (co-occurrence):** score(s, t) = postings of s that contain a member of t / postings of s. Move s to the
    non-mixed t with the best score if shared ≥ 3 and score ≥ 0.3 (ties → more shared, lower topic id); else to the
    bucket "Unsorted named tools (<sector>)", sector = the sector with most of the skill's postings.
  - **B (definitions):** claude-sonnet-5-5 writes one sentence per target skill from its 2 most frequent distinct
    evidence strings, or `unknown` (→ bucket). Embed 'name: definition' with bge-small; assign to the nearest
    non-mixed topic centroid (new-base vectors) if cosine ≥ 0.5, else bucket. 25 skills/request, cached.
  - **C (combined, all skills):** binary skill × posting matrix over the 2,000 postings → skill co-occurrence counts
    (diagonal 0) → PPMI → TruncatedSVD 64 dims (seed 42) → L2-normalise. Combined vector = [√(1−w)·bge, √w·cooc],
    L2-normalised (so cosine = (1−w)·bge cosine + w·cooc cosine); skills with no co-occurrence keep bge only.
    w = 0.3 and 0.5. Same UMAP/HDBSCAN settings, stability, library-3s; Ward on that run's vectors.
  - Buckets are topics with a fixed name and count as **flagged**. For A and B the subsample AMI and noise are the
    new base's (same clustering). Every run: changed/new topics renamed with claude-sonnet-5-5 (others keep the
    new-base names), Ward cut rule, Cross-sector branch, the 2 renames as above.
  - Flagged share = topics flagged vague / mixed / not_a_skill (+ buckets) / topics. Hierarchy AMI = mean of L2/L3/L4.
  - **Winner rule:** lowest flagged share among runs whose flagged share is ≥ 3 points below the new base AND whose
    hierarchy AMI is ≥ new base − 0.02. If none qualifies, keep the new base. Go rule: B + all renaming < $3.
- Supabase is not changed.
- **ER cost change (Dhanush, 2026-11-18, after the dry run):** dry run = 4,210 candidate pairs (auto 299, version guard
  99, LLM 3,812 = 153 requests); projection at 3,000 output tokens/request = $2.75 > $2 → stopped. New projection uses
  the ledger (past Sonnet batches ≈ 720 output tokens/request; **1,500 used as the conservative figure**); go if < $2.
  Submit a first chunk of 20 requests, measure the actual cost per request, and submit the rest only if
  (actual first chunk + remaining requests × measured cost/request) stays < $2; otherwise stop.
- **ER result:** first chunk 20 requests, actual $0.170 ($0.0085/request) → projected total $1.30 < $2 → rest
  submitted (msgbatch_011DrhzrH6JJaqgMNK6GnHMw, msgbatch_013cRQ7eDEMkybsfUv18oPP1); ER total **$1.278**. LLM verdicts
  on 3,812 pairs: same 1,046 / different 2,689 / unsure 77. **Skills 11,839 → 10,954** (885 merged away) in 727
  merge groups (601 of 2, 100 of 3, 20 of 4, 6 of 5); **176 groups (486 names) held for review** (> 5 names or a pair
  < 0.85 cosine; e.g. health care / healthcare). `er_check_50.xlsx` written for review.
- **New base result (`canonical_er/`, `sprint4_er/`):** 10,954 skills → 343 topics, noise 23.9% of skills / 18.1% of
  mentions, subsample AMI 0.845, median topic Jaccard 0.507; named 343/343 (msgbatch_01NZdBYF5RNYRsA8B8JcFfXj,
  projected $0.65 < $1); flags ok 228, mixed 101, vague 14 → **flagged 115/343 = 33.5%**. Cut B; hierarchy AMI L2 0.72
  / L3 0.70 / L4 0.67. Cross-sector 257 skills (208 in topics, 49 noise); 56 transversal topics. Renames: T0248 →
  T0243 (Jaccard 0.80, applied); T0335 best match T0311 Jaccard 0.45 → not applied (rule ≥ 0.5).
- **Comparison result (`reports/sprint34_final/comparison.md`):** target set 670 skills in 75 of 101 mixed topics.
  A co-occurrence: 152 reassigned / 518 bucketed, flagged 97/342 = 28.4%, hierarchy AMI 0.72 / 0.68 / 0.61 (mean
  0.670). B definitions: 547 reassigned / 123 bucketed (all 123 = unknown), flagged 108/342 = 31.6%, AMI mean 0.673.
  C-0.3: 362 topics, noise 22.9%, flagged 184/362 = 50.8%, subsample AMI 0.870, AMI mean 0.780. C-0.5: 418 topics,
  noise 18.9%, flagged 231/418 = 55.3%, subsample AMI 0.890, AMI mean 0.807. Step 4 spend $0.973 (projected $2.77 <
  $3). New base: flagged 33.5%, AMI mean 0.697 → bar: flagged ≤ 30.5% and AMI mean ≥ 0.677.
- **Rule applied: no run qualifies** (A meets the flagged bar but its AMI mean 0.670 < 0.677; B misses the flagged
  bar by 1.1 points; C-0.3 / C-0.5 are far worse on flags) → **final run = new base (ER)**, `FINAL_RUN.json` in the
  run folder. Last Sprint 3–4 iteration. Note: the new base is flagged more often than the old base (33.5% vs 30.2%)
  with fewer topics (343 vs 378); the old base is not a candidate under this rule.

## 2026-11-18: Tool layer reorganisation (post-Sprint-4 presentation layer; fixed before running)
- **Scope:** a presentation layer on top of the final run (new base after ER, `canonical_er/`, `sprint4_er/`). The
  clustering run itself is unchanged. Script `scripts/tool_layer.py`; outputs `<run>/sprint4_er_tools/`,
  `reports/sprint4_3s_er_tools/`.
- **Tool vs concept:** per canonical skill, the extraction `type` of its mentions
  (`typed_claude-sonnet-5-5_batch3s_v9a.csv`, joined by statement_id → raw key → ER canonical). Tool if tool
  mentions > 50% (majority vote); tie or less → concept. All tools are reorganised (also those that HDBSCAN left as noise).
- **Routes, in order:** (1) the tool has a `product_of` edge (`relations_draft/`, vendor name pattern; the LLM
  product_of step has not run) → family node of the target platform; a platform skill that is a tool joins its own
  family. (2) else an ESCO link (known_skill) → the ESCO skill group above the linked concept
  (`broaderRelationsSkillPillar`, first broader that is a SkillGroup, walking up through skills). (3) else an O*NET
  software link → the O*NET technology category (`Element Name`). **Deviation:** Lightcast has no category under the
  names-only rule (its other columns are decision columns), so O*NET software categories stand in for "Lightcast
  category". (4) else → "Other tools (<sector>)", sector = the sector with most of the skill's postings.
- **Topics:** reorganised tools leave their clustered topics; a topic left with < 5 members is dissolved and its
  remaining members go through the same routes (logged and counted). Concept topics otherwise stay as they are.
- **Names:** changed concept topics (lost members) and all new family / category nodes are named with
  claude-sonnet-5-5 (same prompt and payload as Sprint 4; unchanged topics keep their names); go if projected < $0.50.
- **Hierarchy:** Ward with the same cut rule on the concept topics only; a **Tools branch** (route → family/category
  node → tools) next to the concept hierarchy; Cross-sector branch kept as a flag (library-3s) on every skill.
- **Report:** tools moved by route, topics before/after, flagged share before/after (concept topics only and overall),
  10 example families with members.
- **Dry run 1 (2026-11-18):** tools 2,885 of 10,954 skills (898 HDBSCAN noise); 248 topics lose tools, 47 dissolve (88
  concept members routed too); routes: other tools 1,781 / O*NET 596 / vendor 344 / ESCO 252; 176 nodes. Naming
  projection $0.69 (3,000 tokens/request) > $0.50 → **stopped**; Dhanush: fix the buckets first.
- **Correction:** the Lightcast Library sheets DO have `lightcast_category` and `lightcast_subcategory` (descriptive,
  not decision columns; decision columns stay `counts_under_our_rules`, `rule`, `lightcast_type`, `note` and are never
  read). The "no category" deviation above was wrong.
- **Rule change (Dhanush, 2026-11-18): Lightcast sub-category priority.** Tool routes become: (1) vendor family
  (product_of: name pattern + LLM, below) → (2) **Lightcast sub-category** of the matched Lightcast name
  (`canonical/skill_links_3ref.csv` lc match exact / normalised / meaning ≥ 0.85; the sub-category from the library
  of the skill's main sector if the name is there, else the first library listing it) → (3) ESCO group → (4) O*NET
  category → (5) Other tools (<sector>). Lightcast labels stay out of public outputs (reports show "Lightcast
  sub-category" without the label; node names come from the LLM naming).
- **LLM product_of step (approved plan, `scripts/product_of_llm.py`):** tool-type skills (extraction type majority
  tool, or linked to O*NET software, or an acronym label) without a name-pattern product_of edge →
  claude-sonnet-5-5 (Batch, effort medium, strict JSON, 25 skills/request, cached in `cache/anthropic/product_of/`,
  prompt `prompts/product_of_v1.txt`): name + 2 most frequent distinct evidence → parent product / platform / vendor,
  or `none` if unsure. Edge kept if the parent matches an existing skill (exact / normalised) → `product_of`
  (evidence_source `llm`). **For the tool layer only**, a parent that is not a skill still forms a vendor family node
  if ≥ 3 tools name it (e.g. Microsoft). Go rule: projected ≤ $1 at 1,500 output tokens/request; submit a first
  chunk of 10 requests, measure, submit the rest only if actual + remaining × measured stays ≤ $1.
- **Naming afterwards:** re-projected at 1,500 output tokens/request (ledger-based, as for ER); go if < $0.50; first
  chunk of 20 requests, measured cost check.
- **product_of dry run:** union definition = 3,760 tool-type skills, 3,434 without an edge → 138 requests, projected
  $1.28 > $1 → not submitted. **Definition narrowed (before any spend) to the tool layer's own tool definition**
  (extraction type majority tool, step 1 of the tool layer): these are the skills that land in the buckets.
- **product_of result:** first chunk 10 requests $0.038 ($0.0038/request) → projected total $0.39 ≤ $1 → rest submitted
  (msgbatch_016WTWGVe64GTNexAKav95wj, msgbatch_01DsehPo3S7bD7VdF3mSg8nK); total **$0.384**. 2,565 tools: parent named
  1,303 (none 1,262), matched to a skill 1,019. Top parents: Microsoft 217, AWS 72, Cisco 53, Azure 48, IBM 46.
  Output `relations_draft/product_of_llm.csv` (local).
- **Tool layer dry run 2 (Lightcast sub-category priority applied):** routes vendor family 1,645 / Lightcast 441 /
  O*NET 128 / ESCO 69 / other tools 690 (IT 374, AI/Data 240, Legal 76; 647 of them tools; was 1,781). Nodes 371
  (vendor 210, Lightcast 62, O*NET 54, ESCO 42, other 3); node sizes: 1 → 91, 2 → 95, 3–4 → 77, ≥ 5 → 108. Naming
  572 topics, projected $0.61 at 1,500 tokens/request ≥ $0.50 → **stopped, not named**.
- **Rule (Dhanush, 2026-11-18, before applying): small tool nodes merge.** A tool node (vendor family or reference
  category) with < 3 members is merged away: its members move to their next available route (Lightcast sub-category
  → ESCO group → O*NET category), else to "Other tools (<sector>)"; repeated until every non-bucket node has ≥ 3
  members. **Vendor family nodes are named by the vendor itself** (display label of the vendor skill, else the most
  frequent LLM parent spelling; no LLM, flag `vendor`). Only changed concept topics and reference-category nodes are
  LLM-named (claude-sonnet-5-5, 1,500 tokens/request projection, go if < $0.50, first chunk of 20, measured check).
  "Other tools (<sector>)" keep fixed names and count as flagged (flag `bucket`, as in the comparison).
- **Tool layer result (`sprint4_er_tools/`, `reports/sprint4_3s_er_tools/tools_report.md`):** tool nodes 371 → **185**
  after the < 3 merge (vendor 116, Lightcast 49, O*NET 13, ESCO 4, buckets 3). Moved skills: vendor 1,487 / Lightcast
  468 / O*NET 86 / ESCO 26 / Other tools 906 (**AI/Data 313, IT 488, Legal 105**). Naming: first chunk 20 requests
  $0.127 → projected $0.17 < $0.50 → rest (msgbatch_011FpWcwm3BibFPHoyHSmCXJ, msgbatch_01NxX2AkbCDYYsdAR3iMQaCY);
  naming $0.168; with product_of total **$0.552**. Topics 343 → 296 concept topics + 185 tool nodes = 481. Flagged:
  concept topics only 84/296 = 28.4% (base names) → **82/296 = 27.7%**; overall 115/343 = 33.5% → **117/481 = 24.3%**
  (vendor nodes unflagged, buckets flagged). Concept hierarchy cut B, AMI L2 0.73 / L3 0.70 / L4 0.64. Cross-sector
  flag 231 skills (93 in Tools). Caveats: Azure is both a member of Microsoft (LLM parent) and its own family; some
  "tools" by extraction type are documents/actions (NDAs, redlining, email in Other tools (Legal)).

## 2026-11-18: Tool layer v2 — nested families + bucket cleanup (fixed before running; `scripts/tool_layer_v2.py`)
- **Nested families:** a vendor family F whose platform skill F has a product_of edge (name pattern, else LLM
  product_of matched / vendor key, as in `tool_layer.vendor_map`) to another vendor family P becomes a **sub-family
  of P** (max 2 levels: if P is itself a sub-family, F stays top-level). The skill named like the platform (e.g.
  "azure") joins its own sub-family, not the parent.
- **Bucket cleanup:** every skill in the 3 "Other tools (<sector>)" buckets → claude-sonnet-5-5 (Batch, effort
  medium, strict JSON, cached `cache/anthropic/bucket_check/`, prompt `prompts/named_product_v1.txt`; **50 skills per
  request** because each answer is one word) with the name + its most frequent evidence: "named software / platform /
  product: yes / no". **yes** → stays in Other tools. **no** → the nearest concept-topic centroid (name + evidence
  bge vectors, `canonical_er/embeddings`) if cosine ≥ 0.5, else an "Other skills (<sector>)" bucket (concept side,
  L4 "Unsorted skills", flag bucket). Go if projected < $0.20 (1,500 output tokens/request).
- Concept topics that gain members keep their names (no renaming in this step). Hierarchy: Ward + cut rule on the
  concept topics; Tools branch (vendor families with sub-families, reference categories, Other tools); Cross-sector
  flag. Flagged share: concept topics only (buckets excluded) and overall (all nodes; buckets flagged, vendor not).
  Outputs `<run>/sprint4_er_final/`, `reports/sprint4_3s_er_final/`.
- **v2 result (`sprint4_er_final/`, `reports/sprint4_3s_er_final/tools_v2_report.md`):** 17 sub-families (Microsoft →
  Azure, SQL Server, Power BI, Excel, Exchange, Power Query, Microsoft 365, Dynamics, Office, SharePoint; IBM → IBM
  MQ; Apache → Spark; Cisco → Meraki; Google → Google Workspace; HPE → Aruba; Oracle → Peoplesoft; Salesforce →
  Tableau); 17 platform skills moved into their own family; none skipped. Bucket check 906 skills
  (msgbatch_01XHZjX8DAo8QRC39pUekeLs, projected $0.19 < $0.20, actual **$0.125**): yes 554, no 352 → **all 352 to
  concept topics** (every one had cosine ≥ 0.5; Other skills buckets empty). Other tools now IT 262 / AI/Data 220 /
  Legal 72 (554). Flagged unchanged (no renaming in this step): concept 82/296 = 27.7%, overall 117/481 = 24.3%.
  Concept hierarchy cut B, AMI L2 0.76 / L3 0.75 / L4 0.65. Caveat: many "no" skills went into mixed acronym topics
  and some moves are wrong (CASB → Molecular Biology and Genomics); the 0.5 cosine bar is too low for bge.
- **Sprint 3–4 CLOSED (2026-11-18).** Final layout = `sprint4_er_final/`: concept hierarchy (296 topics, Ward cut B)
  + Tools branch (185 nodes: vendor families with 17 sub-families, Lightcast / ESCO / O*NET categories, Other tools per
  sector) + Cross-sector flag (231 skills).

## 2026-11-18: Task side (fallback A) + noise display — decisions (Dhanush), logged before building
- **Role → O*NET mapping approved** (`docs/task_skill_map_plan.md`; file `config/role_onet_map.csv`). **contracts is
  merged into the Legal compliance role group** for the task map (compliance → 13-1041.00 Compliance Officers).
- **Limitation (documented):** O*NET has no DevOps/SRE or ML-engineer occupation. Nearest occupations used:
  cloud / devops / SRE → 15-1241.00 Computer Network Architects + 15-1252.00 Software Developers; ML / AI engineer →
  15-2051.00 Data Scientists + 15-1221.00 Computer and Information Research Scientists.
- **Tasks table (drop-in format)** `<run>/tasks/tasks.csv`: task_id (`onet:<Task ID>`), task_text, source (`onet`),
  role_or_occupation (SOC code + title), sector, role_groups, task_type (Core / Supplemental), soc. One row per O*NET
  task and sector. Section A's tasks later use the same columns (source = `section_a`). Built by `scripts/task_side.py`.
- **Noise display approved:** each concept-noise skill (in no node of `sprint4_er_final/`) gets `display_topic_id` =
  the nearest concept-topic centroid (name + evidence bge) if cosine ≥ that topic's 10th-percentile member-to-centroid
  cosine, else Unassigned; always `low_confidence = true`, with assign_cos and margin. Display only: never used in
  metrics, hierarchy, flagged share or the task join. File `sprint4_er_final/noise_display.csv`.
- **Fallback B on hold** until fallback A is scored on the 10 dev initiatives.
- **Result:** `tasks.csv` 352 O*NET tasks (300 Core), 19 occupations; IT 178 / AI/Data 110 / Legal 64.
  `noise_display.csv`: 1,714 noise skills → 911 assigned (low confidence), 803 Unassigned; median margin 0.012.
  Gold template `data/gold/initiatives_30.csv` (I01–I30; dev 10 = AI/Data 4, IT 3, Legal 3; labels empty) +
  `data/gold/INITIATIVES_LABELING.md` + lookups `data/gold/lookups/` (tasks, skills incl. noise, topics). Cost $0.

## 2026-11-18: Initiative texts (gold set, 30)
- `data/gold/initiatives_30_texts_reviewed.csv` = **final initiative texts**: drafted by Claude; 4 texts reworded by
  GPT for precision (**I19, I21, I24, I30**); all reviewed by Dhanush. Merged into `data/gold/initiatives_30.csv` by
  initiative_id (dev split unchanged: AI/Data I01–I04, IT I11–I13, Legal I21–I23). Labels still empty.
- Note for the report: the initiatives are LLM-drafted and human-reviewed (not written from scratch by people, as the
  plan proposed).
- Labelling split into 3 local files of 10 (balanced by sector, dev and test mixed): `_Dhanush`, `_Priyanka`, `_Lochan`
  (outside git).
- **Task → topic join + query path (no paid calls, weights PROVISIONAL, untuned):** `scripts/task_map.py` →
  `tasks/task_topic_map.csv` (352 tasks × 481 nodes, top 10 each; components sim / role_prior / onet_prior kept);
  weights `config/task_map_weights.json` (w_sim 1.0, w_role 0.3, w_onet 0.1, untuned). `scripts/query_initiative.py`
  (bge query prefix → top 10 tasks → topics → skills by role-group postings → supporting postings with ≥ 2 skills).
  Smoke test on 2 initiatives written ad hoc. **Contamination note:** one of them ("Roll out multi-factor
  authentication … retire the old VPN", IT) turned out to be close to gold **I14** (test split). No weights were set
  or changed from it; I14's labeller (Priyanka) should label without seeing that output. No gold initiative was run.
  Finding (not acted on): generic hub topics/skills (Microsoft, communication, collaboration) rank high for most
  queries via the role prior and posting counts → to be handled when weights are set on the 10 dev initiatives.
- **Labelling change (Dhanush, 2026-11-18):** the team will not label; **Dhanush labels all 30 initiatives alone →
  single labeller, no inter-annotator agreement (limitation for the report).** The 3 per-person packs are merged into
  `data/gold/labelling/Dhanush_all/` (local): `initiatives_dev_10.csv`, `initiatives_test_20.csv`, lookups,
  INITIATIVES_LABELING.md. The I14 contamination note above now applies to Dhanush (label I14 without the test output).
- **Role-specificity feature (untuned, provisional weights):** topic level in `task_map.py`: role_spec(t, k) =
  log((role_prior + 0.01) / (overall_prior + 0.01)), overall_prior = share of all 2,000 postings with a member of k;
  added to the task→topic score with `w_spec`. Skill level in `query_initiative.py`: lift = P(skill | role groups) /
  P(skill | all postings); skills ranked by role_postings × lift^`w_spec_skill`. Weights are provisional, set on the
  dev initiatives only once labelled.
  Smoke test (non-gold vendor-contract initiative): generic skills (communication, collaboration) leave the top 15;
  but contract skills also drop in favour of litigation skills — to be checked on dev labels, not tuned now.

## 2026-11-18: Initiative gold (LLM labels) + scorer + weight tuning (rules fixed before scoring)
- **Test gold (20):** `initiatives_test_20_FINAL_comparison.xlsx`, sheet "Final gold" → `data/gold/initiatives_test_20_final.csv`.
  Provenance: Claude draft (316 items) → GPT review (32 edits = **10% edit rate**) → Claude adjudication (30 accepted,
  2 kept at grade 2). **LLM labels, not human.** GPT saw the draft (not blind), so only the edit rate is reported,
  **not an agreement score.** 110 task items + 189 skill items; grades 2: 130, 1: 169; no topic ids.
- **Dev gold (10):** GPT draft labels `initiatives_dev_10_AI_DRAFT.csv` (from Downloads; labeller "GPT-6 (AI draft; not
  human gold)", notes "UNVERIFIED") → `data/gold/initiatives_dev_10_gpt.csv`. **LLM labels, unverified, single model.**
  70 task items + 75 skill items. Used only to choose weights.
- **Scorer (`scripts/score_initiatives.py`):** per initiative, ranked tasks (top 10) and ranked skills (top 10) vs
  gold; gain = grade (2 / 1); each gold item counts once; **nDCG@10** (ideal = gold grades sorted) and **Recall@10**
  (gold items found / gold items). A returned skill hits a gold skill if it is the same canonical_skill_id or in the
  same **equivalence group**: (a) sheet "Alias groups" (10 pairs, used as given); (b) added: other unmerged duplicates
  of a gold skill in the lookup with the same normalised name (`entity_resolution.norm`), the same name without
  spaces, or an acronym ↔ initials match (≥ 2 content words) — listed for review in `reports/initiatives/alias_candidates.csv`.
- **Tuning (dev only):** grid w_sim = 1; w_role ∈ {0, 0.15, 0.3, 0.6}; w_onet ∈ {0, 0.1, 0.3}; w_spec ∈ {0, 0.1, 0.3};
  w_spec_skill ∈ {0, 0.5, 1, 2} (144 configs). Task ranking does not depend on these weights (task retrieval = cosine
  only). Objective: mean skill nDCG@10 over the 10 dev initiatives; ties → mean skill Recall@10 → fewer non-zero
  weights. The chosen weights are logged, then the **test set is scored once** (the scorer refuses a second test run).
- **Dev tuning result (`reports/initiatives/dev_tuning.csv`):** chosen **w_sim 1.0, w_role 0.15, w_onet 0, w_spec 0.1,
  w_spec_skill 2.0** → dev skill nDCG@10 0.221 / Recall@10 0.238; task nDCG@10 0.309 / Recall@10 0.282 (tasks do not
  depend on the weights). Best without role specificity (w_spec = w_spec_skill = 0): skill nDCG 0.174. w_spec_skill = 2
  is the edge of the grid (not extended: no more dev tuning). Written to `config/task_map_weights.json`.
- **Equivalence check (before the test run):** 72 pairs (alias sheet 10, acronym 48, no-space 7, norm 7). The acronym
  rule adds false pairs (automated reporting ↔ ar, privacy compliance ↔ pc, lan ↔ license agreement negotiation, it
  asset management ↔ iam). The logged rule stays the **primary** score; the single test run also reports a **strict
  sensitivity score = alias sheet only** (no automatic pairs). Pairs listed for review in `alias_candidates.csv`.
- **TEST RESULT (scored once, `reports/initiatives/test_score.md`, `test_per_initiative.csv`):** overall task nDCG@10
  **0.254** / Recall@10 **0.299**; skill nDCG@10 **0.051** / Recall@10 **0.057** (strict = identical). Per sector, task
  nDCG / skill nDCG: AI/Data 0.210 / 0.103, IT 0.310 / 0.057, Legal 0.235 / **0.000**. Gold = LLM labels; dev weights
  on unverified GPT labels.
- **Diagnosis (after scoring; nothing re-tuned):** skills reach the answer only through the O*NET tasks, which are
  generic, so the topics are off-target (MLOps → ETL / warehouse topics; patent protection → compliance / pleadings
  topics). Only **31 of 189** test gold skills lie inside the 8 returned topics; 29 gold skills are HDBSCAN noise (in no
  topic, unreachable). Implication for the next design: add a direct initiative → topic / skill similarity path next
  to the task hop, and let noise skills be retrieved directly. Any such change must be chosen on dev; this test set is
  now used.

## 2026-11-18: Test v1 closed; direct path (dev only); test v2 prepared — rules fixed before running
- **Test v1 is used.** Task-mediated path: task nDCG@10 **0.254**, skill nDCG@10 **0.051** (20 LLM-labelled initiatives).
  Reported as the **baseline**; no further scoring on v1 (I05–I10, I14–I20, I24–I30).
- **Alias rule change (Dhanush):** the automatic acronym / norm / no-space equivalence pairs are dropped; only the
  reviewed sheet "Alias groups" (10 pairs) counts. Applies to all scoring from now on.
- **Direct path (`scripts/direct_path.py`, dev only, no test scoring):**
  - a. Direct skills: bge cosine between the initiative (query prefix) and all 10,954 skill vectors (name + evidence;
    includes noise skills); score = cos + β · log1p(mentions in the initiative's sector) / log1p(max), β ∈ {0, 0.05,
    0.1, 0.2}; top 50.
  - b. Direct topics: cosine to the 481 topic / tool-node centroids; top T ∈ {3, 5, 8} topics, each expanded to its 5
    members with the most mentions in the sector; ranked topic by topic.
  - c. Fusion: reciprocal rank fusion, score = Σ w_l / (60 + rank_l), lists = task path skills (top 50, tuned v1 weights),
    a, b; w_task, w_ds, w_dt ∈ {0, 0.5, 1} (not all 0). Methods: **task-only** (w_ds = w_dt = 0), **direct-only**
    (w_task = 0), **fusion** (w_task > 0 and w_ds or w_dt > 0); each method's best config on dev.
  - d. **fusion + re-rank:** claude-sonnet-5-5 (Batch, effort medium, strict JSON, cached `cache/anthropic/skill_rerank/`,
    prompt `prompts/skill_rerank_v1.txt`) re-orders the top 50 candidates of the best fusion config, one request per
    initiative; ids not returned keep their fused order after the re-ranked ones. Go if projected < $0.50.
  - **Choice rule (pre-registered): highest dev skill nDCG@10; tie → the simpler method (task-only < direct-only <
    fusion < fusion + re-rank).** Caveat: many settings tuned on 10 GPT-labelled dev initiatives → overfitting risk;
    an LLM re-ranker may share the LLM labellers' bias.
- **Test v2 (prepared, not scored):** `data/gold/initiatives_test_v2_15.csv`, I31–I45, 5 per sector, split `test_v2`;
  texts and labels from Dhanush. Scored once with the chosen method.
- **Dev comparison so far (`reports/initiatives/direct_dev_compare.md`):** task-only skill nDCG@10 0.221 / Recall 0.237;
  **direct-only 0.490 / 0.390** (β 0.2 = grid edge, direct skills only); fusion 0.389 / 0.349. Fusion + re-rank:
  submitted (10 requests, projected $0.11 < $0.50); result to be logged.

## 2026-11-18: PAUSE (Dhanush) — finish the skills side this week
- **Paused until after Friday's meeting:** the Section A assessment, the direct initiative path (no choice applied
  yet), and test v2 (template `data/gold/initiatives_test_v2_15.csv` stays empty).
- This week: finish the skills side so Priyanka can start Docker / deployment: restructure into `old/`, final data
  model, Supabase reload (drop needs confirmation), JD-builder views, plan to move the repo out of Google Drive.
- **Fusion + re-rank (dev):** skill nDCG@10 0.442 / Recall 0.377 (msgbatch_01XfWjkyvBdPaWeiSKGijFaF, ~$0.1). The
  pre-registered rule would pick **direct-only (0.490)**; the choice is **not applied** (direct path paused until after
  Friday). Caveat stands: 10 GPT-labelled dev initiatives only.
- **Supabase inventory before the drop (2026-11-18, read-only):** schema `public` has 20 tables + 3 views, all OLD
  (Sprint 3–4 v1 / Greenhouse pipeline): cluster_runs 1, library_links 980, pipeline_events 487, pipeline_runs 50,
  postings 2,652, review_decisions 279, run_clusters 374, skill_aliases 11,449, skill_embeddings 11,093, skill_library
  196, skill_links 12,710, skill_member_review 3,859, skill_relations 33,279, skill_statements 35,561, skill_topics
  11,093, taxonomy_library_links 908, taxonomy_topic_hierarchy 437, taxonomy_topic_membership 10,968, taxonomy_topics
  374, topics 374; views active_skill_topics, current_statements, statements. Live counts = the backup export
  (`C:\Users\dhanu\taxonomy_backup\supabase_export_2026-11-18\row_counts.csv`, all match). **Drop waits for Dhanush's
  confirmation.** Supabase system schemas (auth, storage, realtime, vault, extensions) are not touched.
- **Supabase decision (Dhanush, 2026-11-18): do NOT drop.** All 20 old tables and 3 old views move from `public` to a
  new schema **`archive_v1`** (`ALTER TABLE/VIEW … SET SCHEMA`; indexes, constraints, owned sequences move with them;
  views keep pointing at the moved tables). Row counts in archive_v1 are verified against the backup. Then the new
  schema (docs/data_model.md, `sql/schema_v2.sql`) is created in `public` and 9 tables are loaded by
  `scripts/load_supabase_v2.py`. New tables get row-level security enabled (no policies: no anon API access); views
  are `security_invoker`. Evidence is stored with contacts masked (`gold_tool.hide_contacts`) and the posting's
  company name replaced by "[company]"; no descriptions, company names or Lightcast labels enter the database.
- **Result:** 20 tables + 3 views moved to `archive_v1`; all 23 row counts match the backup; `public` was empty.
  Schema v2 created (`sql/schema_v2.sql`, RLS on, no policies) and loaded (`scripts/load_supabase_v2.py`; built = loaded):
  postings 2,000; skills 10,954; skill_statements 39,821 (35 evidence quotes had the company name replaced; no
  e-mails / phones found); entity_resolution 12,053; reference_links 10,954 (ESCO / O*NET only); topics 481;
  topic_membership 10,151 (9,240 + 911 low-confidence); hierarchy 481; skill_relations 25,021 (status draft:
  related_to 13,868, is_a 8,790, product_of 1,478 incl. 1,019 LLM, same_as 885). JD-builder views (`sql/views_v2.sql`,
  security_invoker): v_title_to_role 1,270; v_role_skill_frequency 15,352; v_skill_evidence 39,821;
  v_related_suggestions 7,416 (≤ 5 per skill and sector); v_vendor_families 1,487. Guide: `docs/for_priyanka.md`.
  Plan to leave Google Drive: `docs/move_out_of_drive_plan.md` (not executed).
