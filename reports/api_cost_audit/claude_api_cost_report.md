# Anthropic Claude API — historical usage and cost audit

Generated 2026-11-06 from local logs only. **No Anthropic API calls were made.** No extraction results, frozen
artifacts or API configuration were changed. Regenerate the CSV/JSON files with:

```
.venv/bin/python reports/api_cost_audit/build_claude_cost_audit.py
```

> **This is a usage-based estimate, not an invoice total.** The repository has no Anthropic billing or Console
> usage export, and the Messages API returns token usage but no charge. Every dollar figure below is
> *logged tokens × published (or recorded) per-token rates*.

## 1. Headline

| | Value |
|---|---|
| **Total estimated Claude API cost** | **$3.37** ($3.373594) |
| Requests (paid API calls) | 2,663 — 2,663 successful, 0 failed recorded |
| Input tokens | 6,350,293 |
| Output tokens | 3,339,620 (includes thinking tokens, which are billed as output) |
| Cache creation / cache read tokens | 0 / 0 (no prompt caching used) |
| Average cost per request | $0.00127 |
| Average cost per extracted statement (Haiku) | $0.0000627, i.e. about $0.06 per 1,000 statements (34,046 statements, $2.13 of the Haiku cost) |
| Average cost per named topic (Sonnet) | $0.00528 |

## 2. Cost by sprint

| Sprint | Requests | Input tok | Output tok | Est. cost | Share |
|---|---|---|---|---|---|
| Sprint 1 | 0 | – | – | $0.00 | – |
| Sprint 2 | 2,100 | 4,977,448 | 2,657,978 | **$1.826735** | 54.2% |
| Sprint 3 | 0 | – | – | $0.00 | – |
| Sprint 4 | 563 | 1,372,845 | 681,642 | **$1.546859** | 45.8% |
| **Total** | **2,663** | **6,350,293** | **3,339,620** | **$3.373594** | 100% |

Sprint 1 and Sprint 3 have no recorded Claude API calls. Sprint 3 extraction and embedding used free Groq Qwen and
a local model. Sprint 4 has two parts: Haiku prompt tests ($0.421883) and Sonnet topic naming ($1.124976).

**Sprint attribution.** Sprint 2 = the Haiku runs listed in the token table of `reports/sprint2_final_report.md`
(2026-10-20/21; the 2,100 calls and token totals match exactly). The Haiku runs on 2026-10-30 have no sprint field.
They are put in **Sprint 4 by date**, because they come after the Sprint 3 freeze on 2026-10-27
(`docs/HANDOFF.md`). Topic naming is in Sprint 4 because it lives under `reports/sprint4_naming/`.

## 3. Cost by model

| Model | Requests | Input tok | Output tok | Est. cost | Rate used ($/MTok in / out) |
|---|---|---|---|---|---|
| `claude-haiku-5-5` | 2,450 | 5,983,330 | 3,300,515 | $2.248618 | 0.10 / 0.50 |
| `claude-sonnet-5-5` | 213 | 366,963 | 39,105 | $1.124976 | 2.00 / 10.00 |

## 4. Cost by task

| Task | Sprint | Requests | Est. cost |
|---|---|---|---|
| Skill extraction, prompt v3: 1-posting pilot, dev 49, test 50, 2,000-posting research benchmark | 2 | 2,100 | $1.826735 |
| — of which the 2,000-posting benchmark | 2 | 2,000 | $1.739658 |
| Skill extraction, prompt revision tests v5, v6, v7, v8, v8a | 4 | 300 | $0.388757 |
| Skill extraction, duties two-pass test (v8_duties) | 4 | 50 | $0.033126 |
| Topic naming v1 (pilot 20 + all 193) | 4 | 213 | $1.124976 |

Claude was a **research benchmark only**. The pipeline extractor (Groq Qwen3.8 27B), Gemini, gpt-oss, Nemotron and
Groq topic naming were all on other providers or free tiers. None of their tokens are counted here.

## 5. Confirmed vs estimated vs unknown

| Category | What it covers | Amount |
|---|---|---|
| **Confirmed usage** (tokens logged from API `usage` at call time) | all 2,663 requests above | 6.35M in / 3.34M out |
| **Estimated cost** (confirmed tokens × rates) | everything | $3.373594 |
| — rate from a recorded pricing snapshot | Sonnet topic naming (my recalculation matches the run's own recorded estimate to the 8th decimal) | $1.124976 |
| — rate assumed from published price list | Haiku extraction (no Haiku pricing file in `config/pricing/`) | $2.248618 |
| **Verified billed cost** | none available | unknown |
| **Unknown / unrecorded usage** | see §8 | not quantifiable |

## 6. Pricing assumptions and sources

- **Claude Haiku 5.5:** $0.10 input / $0.50 output per MTok for prompts up to 100K tokens. Source: the Anthropic
  price table in the `claude-api` reference (cached 2026-10-06, before the runs). There is no recorded snapshot in the
  repo. Cross-check: `docs/HANDOFF.md` recorded "≈ $1.74" for the 2,000 run (4.74M in / 2.53M out), and that equals
  these rates ($1.739658). The >100K long-context rate is not applied. The largest logged per-call input is 4,182
  tokens, and Sprint 2 run averages are about 2.4K tokens per call.
- **Claude Sonnet 5.5:** $2.00 / $10.00 per MTok, cache write 5m $2.50, cache read $0.10. Source:
  `config/pricing/anthropic_claude-sonnet-5-5.json` (version `anthropic_claude-sonnet-5-5_2026-11-03`, verified
  against platform.claude.com the day before the runs). Note: the current reference table lists Sonnet 5.5 cache
  reads at $0.20/MTok, not $0.10. This has no effect here because 0 cache tokens were used.
- **Assumed conditions:**
  - First-party Claude API, synchronous `messages.create`, standard tier, global inference (`inference_geo` is
    not sent, so there is no 1.1× US multiplier).
  - **No Batch API.** Neither code path uses `messages.batches`, so the 50% batch discount does not apply.
  - Thinking tokens are part of `usage.output_tokens`.

## 7. Methodology and de-duplication

Sources (Claude rows only; SHA-256 of each file is in the manifest):

| # | File | Level | Used for |
|---|---|---|---|
| A | `reports/token_usage.csv` | one row per extraction run | Sprint 2 Haiku runs (before the per-call log existed) |
| B | `reports/token_calls.csv` | one row per paid extraction call | all Haiku calls from 2026-10-21T18:23Z on (all 2026-10-30) |
| C | `reports/sprint4_naming/hdbscan_10_umap10_ms1_2026-10-23/topic_naming_v1_claude-sonnet-5-5_{pilot,all}_*/cost_report.csv` (+ `cost_summary.json`, `pricing_snapshot.json`) | one row per request attempt | Sonnet topic naming |

Rules applied:
1. **Run log vs call log.** A run already covered by the per-call log (B) is taken from B only. Run log A is
   only used as a cross-check for those runs. Run log A is used directly only for the 4 Sprint 2 runs, which
   have no per-call rows. That is why the detail CSV has `record_level = run_aggregate` for those 4 rows and
   `request` for the other 563.
2. **Cross-checks.** B and A agree exactly for v5, v7, v8, v8a and v8_duties.
   - **v6 does not match:** B has 100 calls and A only 50. The per-call log shows two v6 runs at the same time
     (2026-10-30 00:44–00:54Z). One was the 50 dev postings: a 2-posting pilot plus 48 calls, both with run rows.
     The other was 50 postings outside the gold split, and its run summary row was never written.
   - The call log (B) is written at once per paid call, so it is the more complete record. All 100 calls are counted.
   - Sprint 2 totals match `reports/sprint2_final_report.md` exactly (2,100 calls, 4,977,448 in, 2,657,978 out).
3. **Cache hits are not requests.** 20 local-cache-hit rows in the Sonnet "all" run (`api_call = false`, reused from
   the pilot) are excluded. Runs that only rebuilt from the local cache (e.g. Haiku v3 at 2026-10-30T05:22Z, 0 calls)
   cost $0.
4. **Duplicate copies.** The Sonnet cost reports also exist under `data/processed/sprint4_naming_*`. They are
   byte-identical (same SHA-1) and are not read, so nothing is counted twice. No duplicate call rows were found.
5. **Retries.** The Sonnet runs recorded 0 retries and 0 error attempts. Extraction retries are not logged (see §8).
6. **Cost per statement.** A statement is a scored skill item ("Predicted" in each
   `reports/sprint2_extraction_quality_claude-haiku-5-5_*.md`; 28,834 for the 2,000 run). For v8/v8a the count
   covers only the scored types (skill/knowledge/tool). Two Haiku groups have no statement count, so they are left
   out of this average: the v6 non-gold 50 ($0.080697) and v8_duties ($0.033126).

## 8. Coverage limitations (unknown or unrecorded usage)

- **Billed-but-failed extraction attempts are not logged.** In `src/extract_skills.py`, `AnthropicBackend.extract`
  raises an error *before* `log_call` when `stop_reason != end_turn` or the JSON is invalid. Those responses are
  billed but leave no token record. Every Claude quality report shows 50/50 postings scored, and the 2,000 run
  recorded 0 failures. Still, a posting that failed once and succeeded on a re-run would have an unlogged first attempt.
- **HTTP 429/5xx retries** inside `call_with_retry` are not logged. Such errors are normally not billed.
- **Cache tokens for extraction** are not logged (only `input_tokens` / `output_tokens`). The code sends no
  `cache_control`, so they should be 0, and **no cache savings can be measured.**
- **Per-call max input for Sprint 2 runs is unknown** (run-level totals only), so the Haiku >100K long-context rate
  cannot be ruled out per call. It is very unlikely: the average is about 2,370 tokens per call.
- **Out of scope:** Claude usage outside this repo's logs, for example Claude Code sessions, the Console
  workbench, chat-drafted gold-label suggestions, or teammates' machines (the original Windows project folder and
  its gitignored caches are not on this machine).
- **Shared course key.** HANDOFF says the Haiku runs used the class Anthropic key. Any invoice for that key would
  also include other students' usage, so this project's share cannot be read from a key-level bill.

## 9. Billing reconciliation

Not possible: there is no billing or usage export in the repository, and no billing account was accessed. The
only other reference figure is the in-repo note "≈ $1.74" (HANDOFF) for the 2,000-posting run. That note is itself
an estimate, and it matches this audit's $1.739658. To verify, compare against the Claude Console → Usage /
Cost pages for the key used, filtered to 2026-10-20…21, 2026-10-30 and 2026-11-04 (UTC).

## 10. Files

| File | Content |
|---|---|
| `claude_api_usage_detail.csv` | 567 rows: 563 per-request + 4 run-aggregate rows, with tokens, rate version, cost and source path |
| `claude_api_cost_by_sprint.csv` / `_by_model.csv` / `_by_task.csv` | aggregates |
| `claude_api_cost_manifest.json` | pricing, source hashes, de-dup decisions, cross-checks, per-statement groups, summary |
| `build_claude_cost_audit.py` | the reproducible calculation (reads logs only; no network) |
