# Topic names v2: openai/gpt-oss-120b (Groq, free), 374 HDBSCAN topics, 10 per call

Prompt `prompts/topic_naming_batch_v1.txt` (sha bef3463c8a73); script `src/name_topics.py`; one prompt for all.
AI-generated, unreviewed.

## Flags

| flag        |   topics |
|:------------|---------:|
| ok          |      327 |
| mixed       |       40 |
| not_a_skill |        7 |

## Agreement with Lochan's names (exact / close = cosine >= .80 / different)

| agreement   |   topics |
|:------------|---------:|
| close       |      240 |
| exact       |       90 |
| different   |       44 |

30 biggest disagreements (lowest name cosine): `top30_disagreements.csv`.
