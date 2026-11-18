# Pre-registered rule: free model vs Haiku v8 (written 2026-11-04T16:51:58Z, before any run)

Models: gemini-3.8-flash (Google AI Studio free tier), openai/gpt-oss-120b (Groq free tier); prompt v8,
--typed --types skill,knowledge,tool, temperature 0, 50 dev postings.

1. Score each on gold v4 without model hints; paired bootstrap (2,000 draws) against Haiku v8.
2. A free model whose (model - Haiku v8) strict-F1 interval contains 0 counts as "as good as Haiku".
   If both qualify, pick the higher strict F1. If neither, pick the best free model (Qwen v8 included),
   unless the professor approves Haiku.
3. Project the 2,000-posting runtime from measured tokens and each model's limits; a model needing weeks
   is reported as not practical whatever its score.
Not to be changed after results.

## Addition 2026-11-04T17:38:35Z, before the Mistral run
Model: mistral-large-4-0 (Mistral La Plateforme free "Experiment" tier; pinned ID; Large 3 no longer listed).
Settings: prompt v8, --typed --types skill,knowledge,tool, temperature 0 + top_p 1 (Mistral requires top_p 1 for
greedy sampling), delay 40 s. Same rule as above: v4 without model hints, strict, paired bootstrap vs Haiku v8;
interval containing 0 = as good as Haiku -> batch model, if its 2,000-posting runtime is practical.
