# Mistral v8 2,000-posting batch: status (paused, 2026-11-05)

Setup (unchanged, reference commit `c37101f`): Mistral Large 4 (`mistral-large-4-0`), prompt v8, typed
(skill, knowledge, tool), 3 interleaved shards from `reports/batch_v8_mistral_manifest.json` (seed 20261105).
Started 2026-11-05 04:27 with `scripts/mistral_batch.cmd`; workers stopped by hand at about 09:50.

| | Postings |
|---|---|
| Done (responses cached in `cache/`) | 433 (shard 0: 149, shard 1: 145, shard 2: 139) |
| Failed with 402 "API budget exhausted" (nothing cached; will be retried) | 143 |
| Not started | 1,424 |
| Total | 2,000 |

- Other errors: 0 cut-off answers, 0 non-402 failures. 529 rate-limit retries (429), all recovered.
- Cause: the Mistral free tier on Dhanush's account is a **$10 monthly API allowance** (Mistral console), not a
  token cap. It ran out after 433 postings (about $0.017-0.023 per posting). It resets on **2026-12-01**.
- Finishing on pay-as-you-go would cost about $25-30; the course brief allows only free-tier or student-credit
  providers, so that needs the professor's approval. Not done.
- **Decision: no extra Mistral accounts, no teammate keys, no pay-as-you-go.** Multiplying free accounts would likely
  break the provider's terms.
- Everything stays as it is: the 433 cached postings are kept; the 143 failed and 1,424 unstarted postings stay
  queued. Re-running `scripts/mistral_batch.cmd` resumes from the cache.
- Options being checked by Dhanush: Google Cloud student credits for Gemini Flash (needs a 50-posting dev run first,
  under the same rule as the other models); Haiku with the professor's permission (about $2.30 for all 2,000);
  Northeastern GPU access for an open model. **Whichever is used, all 2,000 postings run on that one model.** The
  433 Mistral postings are not combined with another model's output.
- The 433 finished postings are a random subset (interleaved shards), so they may be used as a labelled pilot
  ("pilot, 433 of 2,000"), never as the batch result.
