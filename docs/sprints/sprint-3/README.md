# Sprint 3: Representation and clustering

**Goal:** embed the skills, compare clustering methods with a parameter sweep, and report stability.

**What was built**
- Skill preparation and `bge-small-en-v1.5` embeddings (pgvector in Supabase).
- HDBSCAN and agglomerative clustering on UMAP-10, a sweep, and a subsample stability check.
- A cross-sector skill library and the `topics` / `topic_membership` tables.

**Key numbers:** 11,093 skills → **374 topics** (HDBSCAN 10, min samples 1); noise 22.1% of skills;
AMI 0.842, Jaccard 0.535.

**Code:** [prepare_skills.py](../../../src/prepare_skills.py) · [embed_skills.py](../../../src/embed_skills.py) ·
[cluster_skills.py](../../../src/cluster_skills.py) · [cluster_stability.py](../../../src/cluster_stability.py) ·
[build_library.py](../../../src/build_library.py)

**Reports:** [sprint3_report.html](sprint3_report.html) / [pdf](sprint3_report.pdf) ·
[demo slides](sprint3_demo_slides.md) · [embedding prep](sprint3_preparation_embeddings.md) ·
deck [old/reports/sprint3_deck.pptx](../../../old/reports/sprint3_deck.pptx) (built by `old/reports/deck_src`)

Release: tag `sprint3`.
