# Skill taxonomy stability: decisions (2026-12-02)

Evidence: `reports/stability/2026-11-27/` (stability tests), `2026-11-27-sweep/` (granularity), `2026-11-27-membership/`
(membership strength), `2026-12-03-flip/` (Core/Optional flip test). No paid API calls were used.

## 1. Embedding model pinned; known limitation
- Model: `BAAI/bge-small-en-v1.5`, revision `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`, 384 dimensions, normalised
  (`data/processed/sprint3_batch3s_2026-11-18/canonical_er/embeddings/metadata.json`; `src/embed_skills.py` refuses an
  unpinned revision).
- Clustering threads pinned in `src/cluster_skills.py` (`THREADS`: OpenBLAS/OMP 28, Numba/MKL 1) and written to
  `OUT/versions.json` on every run. Check 2026-12-02: a fresh hdbscan 10 / ms1 run gives 343 topics, labels identical to
  the saved run.
- **Known limitation:** the topics depend on the embedding model. Swapping in MiniLM keeps only 35 of 343 topics at
  Jaccard >= 0.75 (`reports/stability/2026-11-27/summary.md`, test T7).

## 2. Topics are a browsing aid
Topics help people browse the skill list. The engine (initiative -> tasks -> skills) works at the skill level, so its
results do not depend on topic boundaries.

## 3. Membership and flip outputs feed the data contract
- `skill_topic_membership.csv`: `strength`, `label` (core >= 0.7, edge 0.4-0.7, loose < 0.4), `best_alt_topic`,
  `suggested_move`. Rule fixed in advance: move = best_alt_topic only if its strength >= 0.4 and > own strength.
  Moves are suggestions for review; the baseline assignment is never changed.
- `topic_core.csv`: `core_count`, `has_core` per topic.
- `requirements_flip.csv` (`reports/stability/2026-12-03-flip/`): per role group and skill, `tag`, `share`,
  `flip_rate`, `borderline` -> `evidence.borderline`.

## 4. Core/Optional cut-off: PROVISIONAL (Dhanush confirms)
- No cut-off existed in the code, so it was chosen by a stability rule fixed before the run. Definitions and rule:
  `src/requirements_tags.py`.
- Tags: Core if share >= CORE_CUTOFF; Optional if 0.05 <= share < CORE_CUTOFF and >= 3 postings in the group.
- Flip test: 1,000 bootstrap resamples of each role group's postings (seed 20261203); borderline = flip rate >= 0.10.
- Rule: among candidates 0.25 / 0.33 / 0.50 with a median of >= 5 Core skills per role group, take the lowest median
  share of borderline Core skills; tie = the higher cut-off.
- **Result: CORE_CUTOFF = 0.25.** It is the only candidate that qualifies (median Core per group 8; 0.33 gives 4,
  0.50 gives 1). Median borderline Core share at 0.25: 0.2308 (`reports/stability/2026-12-03-flip/selection.csv`).
- Most at risk: contracts (10 postings; borderline Core share 0.80, no Optional possible), compliance (50; 0.75),
  IT management / DBA (51; 0.50).
- Seniority-level tags (Entry/Mid/Senior) split role groups into smaller samples. They need their own flip test later.

## 5. Still open
- Extraction run-twice test (does the extractor give the same skills on a second run?). Paid; needs a budget decision.
- Confirmation of the provisional Core cut-off and the Optional floor (0.05).
- A flip test for seniority-level tags.
