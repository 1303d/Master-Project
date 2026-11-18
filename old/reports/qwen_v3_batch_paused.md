# Qwen v3 2,000-posting batch: paused (2026-11-05)

- What: Task Scheduler `SkillPipeline\QwenBatch` (daily 02:20, `scripts/qwen_batch.cmd`): Groq `qwen/qwen3.8-27b`,
  prompt **v3**, `data/processed/extraction_sample_2000.csv`, tag `sample2000`. Left over from Sprint 3.
- Paused on 2026-11-05 about 16:10 (task ended and **disabled**, worker process stopped; nothing deleted). Its cache keeps every
  finished posting, so `schtasks /Change /TN "SkillPipeline\QwenBatch" /ENABLE` resumes it later.
- Why: prompt v3 is superseded by v8 (the 2,000-posting v8 extraction replaces this run), and Sprint 4 uses the
  Sprint 3 data, so the run produced nothing in use. It used the Groq free-tier daily limit for this model
  (200,000 tokens/day; 199,226 used when checked), which topic naming (`src/name_topics.py`) needs.
- `SkillPipeline\LoadQwen` (hourly copy of results to Supabase) is unchanged.
