# Dev diagnosis: latest Haiku run (v8 + duties pass) vs Haiku v8, 2026-11-02

Read-only. Dev half only (50 postings); test half not opened. Scoring = `src/evaluate.py`, unchanged.

## 1. The run

| item | value |
|---|---|
| run | `claude-haiku-5-5_v8+duties` = `claude-haiku-5-5_v8` merged with `claude-haiku-5-5_v8_duties` (`scripts/merge_runs.py`, norm() dedupe) |
| newest Haiku run? | yes: no Haiku API call after 2026-10-30T19:43Z (`reports/token_usage.csv`) |
| prompts | `prompts/skill_extraction_v8.txt` (pass 1) + `prompts/skill_extraction_v8_duties.txt` (pass 2) |
| commit | runs made at `768d388`; duties prompt + merge committed in `cc5c789` (prompt hash in cache = file hash) |
| date | pass 1 2026-10-30 05:22-05:29Z; pass 2 19:35-19:43Z; merged 19:58Z |
| gold | `data/gold/gold_labels_v3_dev_proposed.csv` (sha 47496d96...) |
| cache key | new format: sha256(model + prompt sha + call settings + text); 0 keys shared with v8: fresh outputs |
| settings | typed, types skill/knowledge/tool, temperature None (Anthropic default) |

**Rules-version mismatch (flag):** `LABELING_RULES.md` has rules A-E only, still headed "PROPOSED 2026-10-18"; rules F-G exist only in `data/gold/rules_F_G_proposal.md` (not adopted). The v3-proposed gold audit cites F1/F1b/F2 (139 of 152 findings depend on a proposed rule). Prompt v8 carries F-style context rules (13-16) but not G (sector examples). So prompt and gold both follow A-F *proposed*; neither follows an adopted A-G.

## 2. Scores vs the previous run

Previous = `reports/v8_dev_evaluation_2026-10-30.md` Haiku v8 (P .759, R .718, F1 .738 strict); reproduced exactly below.

| run | predicted | gold | matched_strict | FP_strict | misses_strict | P_strict | R_strict | F1_strict | P_lenient | R_lenient | F1_lenient |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Haiku v8 (previous) | 671 | 709 | 509 | 162 | 200 | 0.759 | 0.718 | 0.738 | 0.841 | 0.795 | 0.817 |
| Haiku v8+duties (latest) | 867 | 709 | 527 | 340 | 182 | 0.608 | 0.743 | 0.669 | 0.678 | 0.829 | 0.746 |

Paired bootstrap (2,000 draws, seed 0, same 50 postings):

| metric | F1_prev | F1_latest | diff | ci95_low | ci95_high | contains_0 |
|---|---|---|---|---|---|---|
| strict | 0.738 | 0.669 | -0.069 | -0.088 | -0.051 | no |
| lenient | 0.817 | 0.746 | -0.071 | -0.090 | -0.053 | no |

## 3. False positives (strict), latest run

340 strict FPs; 178 come from the duties pass. Categories are checked in this order: wording only, trait, split/group, generic word, setting, duty object, REVIEW item, rewording, plausible skill. Keyword heuristics: check the examples.

| category | count | share | from_duties_pass | examples |
|---|---|---|---|---|
| rewording / near-duplicate of a gold label | 109 | 0.321 | 85 | #69 accounts receivable management; #10 virtual ECU simulation; #64 process improvement |
| plausible skill missing from gold (unreviewed) | 100 | 0.294 | 52 | #24 price marking; #83 technology implementation; #6 quality standards |
| wording only (lenient match) | 66 | 0.194 | 10 | #71 trial experience; #44 key performance indicator definition; #46 respiratory medications |
| plausible skill missing from gold (audit REVIEW item) | 28 | 0.082 | 6 | #6 coaching; #94 dispositive motions; #41 CAO |
| split/group mismatch | 14 | 0.041 | 11 | #44 legal and regulatory compliance; #44 risk identification and mitigation planning; #26 intake and output |
| generic word | 10 | 0.029 | 6 | #42 deployment; #79 testing; #64 compliance |
| duty object, not a skill | 9 | 0.026 | 6 | #89 lab report review; #30 less-than-truckload shipment packing; #30 order selection |
| setting/context, not a skill | 3 | 0.009 | 2 | #74 market trend research; #41 product labeling; #24 product knowledge |
| trait / soft quality the rules exclude | 1 | 0.003 | 0 | #49 adaptability |

Hand check (Claude Code, 2026-11-02) of 30 random items from the catch-all bucket before the 'rewording' category existed: about 8 were rewordings of a gold label that lenient matching misses ('patient triage' ~ 'triaging patients', 'Amazon S3' ~ 'S3', 'Sarbanes-Oxley (SOX) compliance' ~ 'SOX'), about 16 looked like real skills the gold lacks ('solution architecture', 'mentoring', 'injection administration', 'sales tax compliance'), about 6 were duties or settings ('inventory receiving', 'customer fitting', 'supply chain'). So 'plausible skill' counts are an upper bound.

## 4. Misses (strict), latest run

182 strict misses. Order: wording only, named law/standard, soft skill, duty sentence, list item, other (duty / list from `scripts/miss_zones.py`; its duty tags undercount, see the v8 report).

| category | count | share | examples |
|---|---|---|---|
| wording only (lenient match) | 62 | 0.341 | #47 Microsoft Outlook; #47 federal rules of civil procedure; #49 accounting |
| list item | 41 | 0.225 | #46 respiratory care therapies; #80 auditing; #62 ingestion patterns |
| soft skill | 28 | 0.154 | #21 leadership; #74 vendor relationships; #55 collaboration |
| in a duty sentence | 27 | 0.148 | #6 construction documents; #95 Administrative management; #64 performance monitoring |
| other | 18 | 0.099 | #8 litigation; #21 audit scope development; #45 scheduling |
| named law/standard | 6 | 0.033 | #76 compliance standards; #45 policy and procedure improvement; #35 safety policies and procedures |

## 5. Where it changed

| sector | postings | F1_strict_v8 | F1_strict_latest | diff | note |
|---|---|---|---|---|---|
| Admin / HR / Customer Service | 4 | 0.767 | 0.707 | -0.060 | fewer than 5 postings |
| Engineering | 3 | 0.790 | 0.695 | -0.095 | fewer than 5 postings |
| Finance + Accounting | 6 | 0.736 | 0.655 | -0.081 |  |
| Health Care | 8 | 0.603 | 0.558 | -0.045 |  |
| IT | 9 | 0.798 | 0.758 | -0.041 |  |
| Legal | 4 | 0.610 | 0.571 | -0.038 | fewer than 5 postings |
| Management | 5 | 0.680 | 0.581 | -0.099 |  |
| Mixed | 5 | 0.698 | 0.594 | -0.104 |  |
| Sales + Marketing | 6 | 0.777 | 0.696 | -0.081 |  |

Top 10 postings by strict F1 drop:

| n | sector | gold | pred_v8 | pred_latest | F1_v8 | F1_latest | F1_drop | main_reason |
|---|---|---|---|---|---|---|---|---|
| 30 | Management | 8 | 8 | 13 | 1.000 | 0.762 | 0.238 | +5 items from duties pass, +0 matched; most new FPs: rewording / near-duplicate of a gold label (2) |
| 26 | Health Care | 4 | 6 | 11 | 0.600 | 0.400 | 0.200 | +5 items from duties pass, +0 matched; most new FPs: rewording / near-duplicate of a gold label (2) |
| 64 | Management | 12 | 8 | 21 | 0.600 | 0.424 | 0.176 | +13 items from duties pass, +1 matched; most new FPs: plausible skill missing from gold (unreviewed) (6) |
| 76 | Finance + Accounting | 15 | 10 | 18 | 0.720 | 0.545 | 0.175 | +8 items from duties pass, +0 matched; most new FPs: rewording / near-duplicate of a gold label (3) |
| 97 | Management | 3 | 3 | 5 | 0.667 | 0.500 | 0.167 | +2 items from duties pass, +0 matched; most new FPs: plausible skill missing from gold (audit REVIEW item) (1) |
| 82 | Admin / HR / Customer Service | 22 | 23 | 34 | 0.800 | 0.643 | 0.157 | +11 items from duties pass, +0 matched; most new FPs: plausible skill missing from gold (unreviewed) (6) |
| 44 | Mixed | 26 | 15 | 26 | 0.634 | 0.500 | 0.134 | +11 items from duties pass, +0 matched; most new FPs: split/group mismatch (4) |
| 2 | Sales + Marketing | 11 | 9 | 13 | 0.800 | 0.667 | 0.133 | +4 items from duties pass, +0 matched; most new FPs: rewording / near-duplicate of a gold label (2) |
| 24 | Sales + Marketing | 10 | 14 | 21 | 0.583 | 0.452 | 0.132 | +7 items from duties pass, +0 matched; most new FPs: plausible skill missing from gold (unreviewed) (4) |
| 41 | Sales + Marketing | 9 | 13 | 17 | 0.818 | 0.692 | 0.126 | +4 items from duties pass, +0 matched; most new FPs: plausible skill missing from gold (audit REVIEW item) (2) |

## 6. Summary

1. Precision fell 0.759 -> 0.608: the duties pass added 196 items, of which 18 match gold strictly; 178 of the 340 strict FPs come from that pass.
2. Recall rose only 0.718 -> 0.743; the gain is too small to pay for the new FPs (strict F1 -0.069, 95% interval [-0.088, -0.051]).
3. The largest FP group is `rewording / near-duplicate of a gold label` (109); see section 3.
4. Cause = the prompt (second pass). Gold and scoring are identical for both runs (same gold file, same evaluate.py), and the v8 numbers reproduce exactly.
5. Rules note: prompt and gold follow proposed rules A-F; adopt F-G in LABELING_RULES.md before the next gold freeze.

### Candidate gold errors (not changed; for human review)

128 strict FPs look like plausible skills that the gold lacks (all in `candidate_gold_errors.csv`); 28 of them match an open audit REVIEW item. First 20:

| n | item | from_pass | category |
|---|---|---|---|
| 2 | teamwork | v8 | plausible skill missing from gold (audit REVIEW item) |
| 2 | business development | duties | plausible skill missing from gold (unreviewed) |
| 3 | diagnosis | v8 | plausible skill missing from gold (audit REVIEW item) |
| 6 | procurement rules | v8 | plausible skill missing from gold (unreviewed) |
| 6 | quality standards | v8 | plausible skill missing from gold (unreviewed) |
| 6 | safety processes | v8 | plausible skill missing from gold (unreviewed) |
| 6 | coaching | v8 | plausible skill missing from gold (audit REVIEW item) |
| 6 | supervision | v8 | plausible skill missing from gold (unreviewed) |
| 6 | continuous improvement | v8 | plausible skill missing from gold (unreviewed) |
| 6 | project scoping | duties | plausible skill missing from gold (unreviewed) |
| 6 | performance reviews | duties | plausible skill missing from gold (unreviewed) |
| 6 | stakeholder communication | duties | plausible skill missing from gold (unreviewed) |
| 6 | safety process monitoring | duties | plausible skill missing from gold (unreviewed) |
| 6 | procurement | duties | plausible skill missing from gold (unreviewed) |
| 8 | client service | v8 | plausible skill missing from gold (audit REVIEW item) |
| 10 | requirements gathering | v8 | plausible skill missing from gold (unreviewed) |
| 10 | simulation | v8 | plausible skill missing from gold (unreviewed) |
| 10 | design migration | duties | plausible skill missing from gold (unreviewed) |
| 10 | packaging specification | duties | plausible skill missing from gold (unreviewed) |
| 10 | interface specification | duties | plausible skill missing from gold (unreviewed) |

## Files

- `reports/dev_diagnosis_2026-11-02.md`
- `reports/dev_diagnosis_2026-11-02/` (scores, paired_bootstrap, false_positives, misses, fp_categories, miss_categories, per_sector, top10_drops, candidate_gold_errors)
- `scripts/dev_diagnosis.py`
