# Rebase: 3-sector rebuild

**Goal:** rebuild the whole skill side on a focused 3-sector corpus (AI/Data, IT, Legal) with a stronger,
pre-registered extraction setup, then add entity resolution, a tool layer and a skill graph.

**What was built**
- eval180: prompt v8 → v9 → **v9a** and model choice (**Claude Sonnet 5.5**), each by a rule logged before scoring.
- Batch extraction of 2,000 postings; entity resolution; ESCO + O\*NET + Lightcast linking.
- Clustering and hierarchy rerun; tool layer (vendor families, nested); skill relations (draft).
- Initiative → tasks → skills query path (O\*NET tasks) and its first test; Supabase schema v2 and views.

**Key numbers:** 39,821 skill mentions → **10,954 skills**; surprise set F1 **0.80 strict / 0.85 lenient**
(30 postings, LLM gold); 481 nodes (296 concept topics + 185 tool nodes, 116 vendor families); reference
coverage 59% of skills / 80% of mentions; full run ≈ $9.42; initiative test skill nDCG@10 = 0.05.

**Code:** [src](../../../src/) · [scripts](../../../scripts/) · [sql](../../../sql/)

**Reports:** [decision log](../../../data/eval/LOG.md) · [eval180](../../../reports/eval180/) ·
[final comparison](../../../reports/sprint34_final/comparison.md) ·
[tool layer](../../../reports/sprint4_3s_er_final/tools_v2_report.md) ·
[initiative test](../../../reports/initiatives/test_score.md) · [data model](../../data_model.md) ·
[HANDOFF](../../HANDOFF.md)

Release: tag `rebase-v1`.
