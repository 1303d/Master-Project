# Sprint 1: Data and contract

**Goal:** choose a corpus, agree on the data contract with Section A, and build a hand-labelled gold set.

**What was built**
- Corpus: Kaggle `arshkon/linkedin-job-postings` (123,849 US postings, listed March–April 2024).
- Cleaning that **tags** duplicates, short and missing texts instead of dropping them (106,909 usable).
- A gold sample of 100 postings, stratified by sector (seed 42), and the labelling rules.

**Key numbers:** 123,849 postings · 16,320 duplicate descriptions tagged · 100 gold postings in 9 sector groups.

**Code:** [download_data.py](../../../src/download_data.py) · [clean_postings.py](../../../src/clean_postings.py) ·
[make_gold_sample.py](../../../src/make_gold_sample.py) · [gold_tool.py](../../../src/gold_tool.py)

**Docs:** [SPRINT1_SESSION_MEMORY.md](SPRINT1_SESSION_MEMORY.md) (brief requirements, data contract) ·
[LABELING_RULES.md](../../../data/gold/LABELING_RULES.md)

Release: tag `sprint1`.
