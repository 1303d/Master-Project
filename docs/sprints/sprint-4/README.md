# Sprint 4: Labelling and hierarchy

**Goal:** name every leaf topic, build a hierarchy with more than 2 levels, and evaluate it against references.

**What was built**
- k-means K sweep (answering "what is the optimal K?") with purity against a random baseline.
- Topic naming with `gpt-oss-120b` (Groq, free), a three-person review, and a 4-level Ward hierarchy (cut B)
  with a separate Cross-sector Skills branch.
- ESCO purity per level.

**Key numbers:** 374 topics named (327 ok, 40 mixed, 7 not a skill) → **330 leaves** after review;
HDBSCAN purity 0.450 vs baseline 0.165; k-means silhouette has no peak, so K is not chosen by silhouette.

**Code:** [old/src](../../../old/src/) (`kmeans_sweep.py`, `name_topics.py`, `build_hierarchy.py`,
`sprint4_review.py`, `make_sprint4_figures.py`)

**Reports:** [sprint4_report.md](../../../old/reports/sprint4_final/sprint4_report.md) and figures (in
`old/reports/sprint4_final/`, built by code) · [hierarchy](../../../old/reports/sprint4_hierarchy/report.md) ·
[naming](../../../old/reports/sprint4_naming/naming_report.md) · [k choice](../../../old/reports/sprint4_kmeans/k_choice.md)

Release: tag `sprint4`.
