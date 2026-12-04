# Task extraction v3.1 — round 2 on E01-E13 (2026-12-03) — TUNING, not a test score

Prompt `prompts/task_extraction_v3_1.txt` (v3 + OUTPUT CHECKLIST), gate_v3.1, Message Batches, effort medium, adaptive
thinking (model default), max_tokens 8,000, temperature not sent. Each model submitted twice (rep 1, rep 2).
Only E01-E13 were sent. E14-E25, the 30 surprise postings and the 2,000 were not run. Nothing is frozen.
Code: `scripts/extract_tasks_v3.py` (round2 / score2 / agreement2 / decide), `src/task_completeness.py`,
`src/task_extraction_v3.py`. No posting text in this folder.

## 1. E07 diagnosis (round 1, run 1; free batch-results fetch)
stop_reason end_turn; input 998 + cache_read 3,019 tokens, output 130 tokens; one text block (321 chars), JSON parsed
fully (no_tasks false, 1 task, a summary-level task); gate: accepted, no flags; run-1 failures.jsonl: 0.
**Why only 1 task: the model chose to stop after one summary-level task. Not cut off, not a gate rejection.**

## 2. Completeness gate + one retry (`src/task_completeness.py`, tests `tests/test_round2.py`)
- Incomplete = tasks < 0.5 x duty_sentences (duty_sentences >= 4), or stop_reason != end_turn, or JSON cut off, or no
  answer (errored / expired). Thresholds as in the brief.
- duty_sentences: sentences in sections tagged duties / summary (from ALL-CAPS or "Heading:" headings), plus verb-first
  bullet lines elsewhere. Most postings lost their line breaks, so untagged sentences count when they start with a verb.
  Caveat: the counter was written while round-1 outputs were visible (tuning set). On round 1 it flags only E07
  run 1 (1 task vs 13 duty sentences); run 2 (13 tasks) passes.
- An incomplete posting is re-sent ONCE (same request, cache key + `"attempt": 2`, run id `..._retry` in the key2
  ledger). Both outputs are kept (`task_statements_all.csv`, column `attempt`). The retry is used if it passes;
  else the posting is `needs_review` (it keeps the answered attempt with more tasks).

## 3. Verb-choice breakdown, round 1 run 1 (`../2026-12-03-tuning/run1_verb_breakdown_TUNING.json`)
17 items (8 misses, 9 extras). Kind comes from the model item (for a miss, its lenient partner):
- (a) model verb not in its evidence (R5): **0**.
- (b) model kept an R19 frame verb: **11**. E.g. E01 `li_3889761039:task:26` "work" vs gold "ensure" (E01:B35);
  E10 `li_3905332247:task:1` "operate" vs gold "provide" (E10:B8).
- (c) another verb from the same evidence: **6**. E.g. E05 `li_3906200102:task:1` "Administration" vs gold
  "Responsible" (E05:B8); E06 `li_3901947061:task:1` "serve (as)" vs gold "prepare" (E06:B8). "Serve as" is
  frame-like but not in R19's list, so it counts as (c).
- New gate_v3.1 flag `verb_not_in_evidence`: first-word lemma not in the evidence and no R19 frame verb there.
  It replaces gate_v3.0's `r11_verb_not_in_evidence`. Tested.

## 4. Prompt v3.1
v3 + `<output_checklist>` right after `</codebook>`, restating R5/R19 with the brief's wording. A test checks that
removing the checklist gives v3 byte for byte, and that R1-R20 are word for word.

## 5. Round 2 results (`{model}_rep{n}_score_TUNING.json`, scorer v3 --include-in-progress)
| | strict P / R / F1 | 95% CI strict F1 | lenient F1 | resp. acc. | section acc. | tasks |
|---|---|---|---|---|---|---|
| Sonnet rep 1 | 0.9167 / 0.8919 / **0.9041** | 0.8493-0.9431 | 0.9452 | 0.9773 | 0.9924 | 144 |
| Sonnet rep 2 | 0.9225 / 0.8851 / **0.9034** | 0.8494-0.9387 | 0.9517 | 0.9695 | 0.9924 | 142 |
| Haiku rep 1 | 0.8824 / 0.7095 / **0.7865** | 0.5560-0.9255 | 0.8090 | 0.9714 | 0.9905 | 119 |
| Haiku rep 2 | 0.8535 / 0.9054 / **0.8787** | 0.8240-0.9225 | 0.9115 | 0.9851 | 0.9925 | 157 |

Round 1 (v3, Sonnet) for reference: strict F1 0.8459 / 0.8997.
- E09 (gold NONE): no_tasks true and 0 rows in Sonnet rep 1, Haiku rep 1 and Haiku rep 2; **Sonnet rep 2 returned
  1 task** (kept).
- Completeness and retries: Sonnet 13/13 complete in both reps (no retry). Haiku rep 2: 13/13 complete.
  **Haiku rep 1, E01 (li_3889761039): stop_reason max_tokens (8,000 output tokens), retried once, cut off again
  -> needs_review, 0 rows.** All 148 gold tasks still count, so E01's 35 gold tasks are all misses for Haiku rep 1.
- `verb_not_in_evidence` flags (rows): Sonnet 0 / 1, Haiku 1 / 4. Other flag counts are in the JSON files.
- Run-to-run (`{model}_agreement_rep2_vs_rep1.json`, rep 2 scored against rep 1): Sonnet strict F1 **0.9650**
  (CI 0.9467-0.9826); Haiku strict F1 **0.8116** (CI 0.5743-0.9747). Haiku's low value is mostly E01 (empty in rep 1).

## 6. Cost (key2 ledger, `data/eval/spend_ledger_key2.csv`)
- Sonnet: rep 1 $0.095262 + rep 2 $0.092901 = $0.188163 (26 posting-runs) = **$0.007237 per posting**.
- Haiku: rep 1 $0.011618 + retry $0.002092 + rep 2 $0.010654 = $0.024364 = **$0.000937 per posting**.
- This prompt's spend: **$0.212527** (cap $1.00). key2 total now $0.390869 (79 rows); key1 ledger unchanged.

## 7. Model rule (`model_decision.json`; rule fixed in the brief)
Strict F1 = mean of rep 1 and rep 2; run-to-run = rep 2 vs rep 1.
- Sonnet 0.9038 (agreement 0.9650); Haiku 0.8326 (agreement 0.8116).
- Haiku within 0.03 of Sonnet's F1: **no** (gap 0.0712). Haiku agreement >= Sonnet's - 0.02: **no**.
- **Decision: Claude Sonnet 5.5.**
- Projected 2,000 postings = cost per posting x 2,000 x length ratio 1.1382 (mean 3,358.2 chars in batch3s_2000
  vs 2,950.5 in E01-E13): **Sonnet $16.47, Haiku $2.13**.

## 8. Flags for you (not changed)
- Haiku's result depends on one cut-off: E01 hit max_tokens 8,000 twice. Without that, Haiku rep 2 (0.8787) is
  0.025 below Sonnet's mean. A larger max_tokens for Haiku might change the decision; the rule was applied as fixed.
- Sonnet rep 2 broke E09 (1 task where gold is NONE).
- The duty-sentence counter was built on the tuning set; check it on new postings before trusting it.
