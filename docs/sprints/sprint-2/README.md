# Sprint 2: Extraction

**Goal:** extract atomic skill statements from postings with an LLM and measure quality against the gold set.

**What was built**
- Extraction prompt (v1 → v3, frozen), a provider-agnostic extractor with a disk cache and a token log.
- Strict and lenient scoring per sector, split into 50 dev / 50 test postings.
- ESCO v1.2 + O\*NET 31.0 as the rule book for skill vs trait (rule E).

**Key numbers:** Qwen3.8 27B (Groq, free), test F1 **0.66 strict / 0.74 lenient**; Claude Haiku 5.5 benchmark
0.66 / 0.75. Human-vs-human lenient agreement 0.73 (3 postings). 100% of evidence quotes are verbatim.

**Code:** [extract_skills.py](../../../src/extract_skills.py) · [evaluate.py](../../../src/evaluate.py) ·
[link_reference.py](../../../src/link_reference.py) · [bias_check.py](../../../src/bias_check.py) ·
v1 pipeline and UI in [old/src](../../../old/src/) and [old/app](../../../old/app/)

**Reports:** [sprint2_final_report.md](sprint2_final_report.md) · [slides](sprint2_slides_content.pdf) ·
[slides draft](sprint2_slides_draft.md) · [plan](sprint2-plan.html) (written for an older USAJOBS idea) ·
per-model quality reports in [old/reports](../../../old/reports/)

Release: tag `sprint2`.
