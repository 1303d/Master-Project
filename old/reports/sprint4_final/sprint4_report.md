# Sprint 4 report: Section B (skill taxonomy)

Northeastern "Taxonomy of Work" capstone, Section B. Sprint 4 = naming, hierarchy, ESCO evaluation and the hand
review. All scores are on the **dev** half or on unlabelled pipeline data; no test-half scores are reported here.

**How to read the citations.** Every number is followed by a source code in brackets, for example [S2]. The codes
are listed in the "Sources" section at the end, with the full file path. Figures are in `figures/`.

---

## 1. Where Sprint 3 left us

- Snapshot: **28,777 skill mentions from 1,931 postings** [S1].
- Cleaning merged duplicate names: **11,449 → 11,093 skills** [S1]. Each skill is embedded with bge-small-en-v1.5
  (384 dimensions) and stored in Supabase [S1].
- Clustering: **HDBSCAN, 374 leaf topics**, stability AMI **0.84** on 80% subsets [S1]. 8,646 skills sit in a topic;
  2,447 are "weak" members of their nearest topic [S1].
- Skill library: **196 cross-sector skills** with **980 links** to topics (249 strong) [S1].
- The extraction behind all of this is prompt v3: one model per posting, Qwen v3 where done, else the Haiku
  benchmark run [S1 manifest].

## 2. Sprint 4 goal

The brief puts the hierarchy in Sprint 4 [S19]. In our plan, the Sprint 4 work was: name every topic, build parent
levels, evaluate against ESCO, and review the result by hand ("reject vague or mixed topics", "review the hierarchy
by hand") [S18 A3]. We also answered a question from the professor: what does k-means with the optimal K give?

## 3. The professor's question: k-means with the optimal K

**Setup** [S2]. We used 11,093 skills. The method was sklearn KMeans (full Lloyd, k-means++, n_init 10), 5 seeds
and five 80% subsets. K ran from 50 to 300 in steps of 25, then from 350 to 600 in steps of 50. We ran it in two
spaces: the raw 384-d vectors and UMAP-10. Figure: `fig01_kmeans_metrics.png`.

**What the metrics say** [S2, S3]:
- There is **no clear elbow** in either space. In UMAP-10, the inertia drop per +25 K falls below 10% at K =
  225–250.
- **Silhouette rises with K and does not peak.** It goes from .30 to .46 in UMAP-10 and from .056 to .104 raw.
- **Davies–Bouldin improves with K and Calinski–Harabasz worsens with K** (raw). Neither picks a K.
- **Stability depends on the space, not on K.** In UMAP-10, the subset AMI is .87–.89 at every K, highest at K
  250 (.889) and K 350 (.888). Raw 384-d is unstable at every K (.54–.68).

**Finding:** "K = 200–350 is equally stable; we chose K = 250 at the elbow region" [S2]. K 350 is kept as a
sensitivity result [S2].

**Purity against a random baseline** [S4]. Purity rises with K by itself, so we subtract a shuffled baseline (20
permutations, same cluster sizes):

| Clustering | Purity | Baseline | Purity − baseline |
|---|---:|---:|---:|
| k-means UMAP-10 K 200 | .331 | .105 | +.225 |
| k-means UMAP-10 K 250 | .350 | .119 | +.232 |
| k-means UMAP-10 K 350 | .396 | .141 | +.255 |
| HDBSCAN 374 (clustered skills only) | .450 | .165 | +.285 |

**Why HDBSCAN stayed as the leaves** [S2, S4]. The rule was fixed before the check: use HDBSCAN if its purity minus
baseline, with all skills assigned (weak members included), beats k-means K 250. The result was HDBSCAN **+.263**
against k-means **+.232**, so HDBSCAN 374 stayed. k-means is more stable: subset AMI .889 against .842, and 52%
against 19% of topics stable [S2]. HDBSCAN also keeps the Sprint 3 tables, the weak memberships and the library
links [S2].

## 4. Topic naming

- **One free model for all 374 topics:** `openai/gpt-oss-120b` on Groq. Settings: temperature 0, JSON mode,
  reasoning effort low, 10 topics per call, 38 batches, one prompt (`prompts/topic_naming_batch_v1.txt`) [S5].
- **Why the model changed:** naming started on Qwen3.8 27B but stopped at 10 of 38 batches (100 topics). Qwen's
  daily Groq quota had been used by the v3 extraction batch (QwenBatch), which used 199,226 of its 200,000
  tokens/day [S5, S15]. We re-named all 374 topics on gpt-oss-120b, so that every name comes from one model. The
  100 Qwen names were kept only for comparison [S5].
- **Flags** (all 374 topics): ok 327, vague 0, mixed 40, not_a_skill 7. For the 335 topics in the first
  hierarchy: ok 321, mixed 13, not_a_skill 1 [S5]. Figure: `fig07_naming.png`.
- **Agreement with Lochan's earlier names** (374 topics): exact 90, close 240, different 44 [S5]. "Exact" means
  equal after lowercasing and dropping punctuation, "and" and "&". "Close" means a bge-small cosine of at least .80
  between the two names. Against the 100 Qwen names: exact 27, close 58, different 15. The flags agreed on 96 of
  those 100 [S5].
- **Tokens:** topic naming took 40 calls, including 2 invalid answers that were retried. It used 88,001 tokens in
  and 21,884 out (109,885 total). The check after the first 2 calls projected ~107k, under the 180k limit [S5]. The
  first cut B group names used 4 calls, 8,983 tokens [S5].

## 5. The review

**How it worked** [S17, S5, S8]. Each of three sheets (Dhanush 59 items, Priyanka 59, Lochan 58) held:
- 47 flagged topics: 33 flagged only, and 14 that were also among the disagreements;
- the 30 biggest disagreements with Lochan's names;
- 30 random topics (seed 20261105), 10 of them on all three sheets;
- the 33 cut B group names (8 L4 + 25 L3);
- the 30 strongest misfit skills.

The misfit check found 590 of 7,808 skills closer to another topic, and 391 in the lowest 5% of similarity to their
own topic [S5]. The final decision files hold **156 decisions** [S8].

**The 51 mixed topics** got one of four tags [S8]:
- **LOOKALIKE (32):** grouped by spelling, for example acronyms;
- **SPLIT (12):** two real groups;
- **STRAYS (6):** a good core with a few wrong members;
- **NOT_A_SKILL (1).**

**What changed** [S6]:
- **Leaves 335 → 330.** Removed: T0026, T0172, T0299, T0301, T0313, T0328. Reinstated: T0293 "Sewing Techniques".
  Figure: `fig02_leaf_counts.png`.
- **20 renames applied.** Two needed a check of all members first. T0070 became "Construction, Safety and
  Environmental Regulations", because 8 of its 32 members are environmental. For T0282, "Quality Management
  Standards" was not supported by its members, so Dhanush chose "Management System Standards" [S6].
- **8 splits** keep a reviewed core. **10 look-alike topics were dissolved and 2 rescued**; their named members
  were routed out. **22 look-alike topics stay excluded**, and their members wait for Sprint 5 [S6].

**"Nothing is deleted."** Every (skill, original topic) touched by a decision has a row in the member status
table: **3,859 rows across 116 topics** [S7]. Figure: `fig03_member_status.png`.

| Status | Rows |
|---|---:|
| STAYS | 2,107 |
| MOVE_CONFIRMED | 123 |
| DESTINATION_CANDIDATE | 760 |
| KNOWN_SKILL_OR_TOOL | 13 |
| NOT_A_SKILL_CANDIDATE | 8 |
| EXTRACTION_ERROR_CANDIDATE | 1 |
| MANUAL_REVIEW | 847 |

Each row keeps the skill's posting IDs. No skill was rejected [S6].

## 6. The hierarchy

**Method** [S6, S9]:
- Ward linkage over the normalised topic centroids, rebuilt from the members after the review. ESCO is not part of
  the distance, because ESCO is used to evaluate the result.
- Four candidate cuts (A–D), each a fixed number of groups at L2, L3 and L4.
- 123 confirmed moves joined their target topic, and 246 reviewed members left their topic [S9 info.json].

**Cut rule, fixed beforehand:** about 40–80 L2 parents and 8–15 top-level groups. Only **cut B** meets it: 80 L2,
25 L3 and 8 L4 groups [S9]. The rule was written before this run. The first size target for cut B was also set
in advance; the ESCO purity check was added later [S18 A10].

**Result** [S9]. There are 8 domain top-level groups. A 9th top-level branch, **"Cross-sector Skills"**, holds the
37 transversal topics (Dhanush's decision). The domain tree has 293 leaves. The 196 library skills keep **908
co-occurrence links** to the domain topics. 2 of the 39 transversal topics are not leaves: T0040, a look-alike,
and T0161, which was dissolved [S9]. Figure: `fig04_tree_top_levels.png`.

| L4 group (AI-generated name) | Leaf topics |
|---|---:|
| Clinical Nursing Practice | 16 |
| Regulatory Compliance and Safety | 45 |
| Design and Documentation Tools | 33 |
| Electrical and Mechanical Engineering Operations | 39 |
| Financial Management and Accounting | 35 |
| Enterprise IT Infrastructure and Software Development | 43 |
| Data Analytics and Business Modeling | 30 |
| Business Operations and Management (flag: mixed) | 52 |
| Cross-sector Skills (separate branch) | 37 |

Source: [S9 group_names.csv].

**Group names: pending review.** 2 groups have the same children as before and keep their old names. The other 31
were re-named by gpt-oss-120b, and 4 of them are flagged mixed [S6]. The review's 4 group renames (BL4_004,
BL4_007, BL4_008, BL3_018) were **lost**, because those groups changed children [S6]. **All 33 domain group names
are pending team review.**

## 7. Evaluation against ESCO, per level

ESCO purity minus a random baseline (labels shuffled 20 times), at ESCO level 1 / 2 / 3. Coverage = the share of
groups with at least one ESCO-linked member. NN agreement = the share of leaves whose nearest other leaf is in the
same group [S6, S9]. Figure: `fig05_eval_per_level.png`.

| Level | Groups | Purity − baseline (final) | Before review (335 leaves) | Coverage | NN agreement (random) |
|---|---:|---|---|---:|---|
| Leaves | 293 | .240 / .250 / .259 | .239 / .251 / .264 | .969 | – |
| L2 | 80 | .211 / .194 / .189 | .188 / .187 / .182 | .975 | .662 (.010) |
| L3 | 25 | .156 / .138 / .108 | .153 / .130 / .103 | 1.000 | .785 (.050) |
| L4 | 8 | .146 / .132 / .071 | .149 / .127 / .071 | 1.000 | .846 (.134) |

Sources: final [S9 evaluation.csv]; before [S11 esco_purity.csv].

**Stability (AMI, mean of 5)** [S9, S11]:

| Level | Skill resample: before → final | Topic subset: before → final |
|---|---|---|
| L2 | .719 → .734 | .710 → .750 |
| L3 | .704 → .692 | .656 → .699 |
| L4 | .624 → .641 | .543 → .677 |

**The cross-sector branch.** We compared two options [S6, S10]. If the 37 transversal topics stay in the tree (330
leaves), L2 purity minus baseline is .183 / .171 / .179, L4 is .142 / .124 / .062, and L4 stability is .58 / .62.
With the separate branch, the numbers are those in the tables above. The cost of the branch is 8 single-topic L2
groups instead of 4 [S6]. The branch itself is not scored, because it is one group per level.

**What this means.** Every level beats the random baseline. NN agreement is far above the random baseline at every
level. The gap to ESCO gets smaller as groups get bigger. Compared with before the review, L2 improved most and L3 is
about the same. At L4, purity is about the same and topic-subset stability is higher.

## 8. Limitations

- **AI-assisted review.** The review decisions were AI-assisted (Gemini, GPT, Claude) and approved by one team
  member (Dhanush). **Human agreement was not measured**: the check on the 10 shared rows was not done [S6].
- **Only 10 members per topic were reviewed**, the ones nearest each centre. A check of all members afterwards found
  **146** unseen members closer to another topic. They are queued, not moved [S6].
- **Names-only embeddings.** Skills are embedded by their name alone, so spelling groups acronyms and look-alikes
  together. The 32 LOOKALIKE topics are the result [S8].
- **Noisy kept topics.** T0205 still holds ~12 "line/connect" look-alikes, T0353 holds home appliances, and T0090
  is mixed with spelling and writing [S6].
- **Wrong parents not fixed.** The rebuild did not move T0090, T0205 or T0353 to a better parent [S6].
- **8 single-topic L2 groups** [S9 single_topic_L2.csv].
- **ESCO version mismatch.** 106 of 4,305 ESCO-linked skills cannot be scored, because their URIs are missing
  from Lochan's v1.2.1 files [S6].
- **Old extraction.** The taxonomy is built on the Sprint 3 extraction (prompt v3), not v8 [S1, S14].
- **Group names pending** (section 6).

## 9. Extraction work this sprint (short)

- **Gold-set audit → gold v4 (dev, 50 postings):** 737 labels and 77 changes from v3 [S12]. The changes were
  proposed by Claude and GPT and approved by Dhanush, **not labelled independently**. 18 items are still open
  [S12].
- **Prompt v8:** +.057 strict F1 over v3 on Haiku (gold v4; 95% paired bootstrap interval [.022, .090], 2,000
  draws) [S12]. The prompt was chosen by a rule fixed before the results [S20].
- **Free-model comparison** (prompt v8, gold v4, strict F1) [S13]: Haiku .763 (paid benchmark), Mistral Large 4
  .707, Qwen .670, gpt-oss-120b .637. No free model reaches Haiku: Mistral − Haiku is −.056 [−.102, −.014]. Mistral
  is the best free model: Mistral − Qwen is +.037 [+.003, +.077], although without model hints the interval
  contains 0 (+.017 [−.018, +.057]). Gemini free: 20 requests/day, so it was not practical [S13]. Figure:
  `fig06_model_comparison.png`.
- **v8 batch paused at 433 of 2,000** [S14]. The Mistral free allowance ($10/month) ran out after 433 postings: 143
  failed (402) and 1,424 were not started. The allowance resets on 2026-12-01. We decided to use no extra accounts
  and no pay-as-you-go without the professor's approval. All 2,000 postings will run on one model, and the 433
  postings are a pilot only [S14].

## 10. Next steps (Sprint 5)

1. Run the v8 extraction on one model for all 2,000 postings, once a model is approved [S14, S18 B2–B3].
2. Embed name plus description, against the look-alike clusters [S18 C3].
3. Work the member review queue: 760 posting checks (DESTINATION_CANDIDATE) and 847 manual reviews [S7], ranked by
   posting frequency.
4. Review the members of the 22 look-alike clusters and expand their acronyms [S18 D5].
5. Look at possible new topics: IBM enterprise programming, Java, game development, prior authorization, the
   software-development process [S18 D6], and Trade Installation [S6].
6. The task–skill join with Section A, which needs shared posting IDs [S18 C1].
7. Pending from Sprint 4: review the 33 group names, measure human agreement, and write up over- and under-merges
   [S18 A7].

## 11. Claude Code use and token accounting

**How Claude Code was used.** Dhanush planned each step in Claude Desktop and wrote the instructions as files.
Claude Code ran them in the repo, cached every API call and logged its tokens. Main prompts and decisions:
- "k-means with an optimal K": the sweep and the purity baseline. K 250 was chosen by Dhanush with Claude Desktop.
  The HDBSCAN-versus-k-means rule was fixed before the check [S2].
- Naming: the Qwen loop was stopped and all topics re-named on gpt-oss-120b, with a token check after 2 calls
  [S5].
- Review sheets and the misfit check: Claude Code built the sheets; it made no review decisions [S5].
- Applying the review: notes parsed into statuses, a full-membership check, and two questions back to Dhanush (the
  T0282 name and the library branch). Then the hierarchy rebuild, the evaluation and the Supabase load [S6].
- The full prompt log is item C5 [S18], owned by Dhanush: **pending**.

**Pipeline API tokens in Sprint 4** (calls logged from 2026-10-24 to 2026-11-06) [S16]. Figure:
`fig08_tokens.png`.

| Step | Model | Calls | Tokens in | Tokens out |
|---|---|---:|---:|---:|
| Mistral v8 (dev runs + 433 batch postings) | mistral-large-4-0 | 533 | 1,066,257 | 4,522,652 |
| Haiku prompt tests v5–v8a (dev) | claude-haiku-5-5 | 350 | 1,005,882 | 642,537 |
| QwenBatch v3 (paused) | qwen/qwen3.8-27b | 519 | 703,478 | 191,719 |
| Qwen v5/v8 dev runs | qwen/qwen3.8-27b | 150 | 236,835 | 58,063 |
| gpt-oss-120b v8 dev run | openai/gpt-oss-120b | 50 | 102,128 | 83,127 |
| Gemini v8 dev (stopped) | gemini-3.8-flash | 3 | 6,086 | 4,431 |
| Topic naming | openai/gpt-oss-120b | 40 | 88,001 | 21,884 |
| Group naming (first + rebuild) | openai/gpt-oss-120b | 12 | 18,248 | 7,977 |
| Topic naming, Qwen (stopped at 10 of 38) | qwen/qwen3.8-27b | 10 | 23,218 | 5,346 |

The Qwen naming row is not in `token_calls.csv`, because the script logged no tokens then; its numbers come from the
10 cache files (`cache/groq/topic_naming/`). The Claude Code session itself (the coding assistant) is not in
`token_calls.csv`; its usage is **pending** from Dhanush (C4/C5) [S18].

---

## Sources

| Code | File |
|---|---|
| S1 | `reports/deck_src/build.js` (Sprint 3 deck source); `data/processed/sprint3_full_2026-10-22/manifest.json` |
| S2 | `reports/sprint4_kmeans/k_choice.md` |
| S3 | `reports/sprint4_kmeans/metrics_umap10.csv`, `metrics_raw.csv` |
| S4 | `reports/sprint4_kmeans/purity_baseline.csv`, `comparison_final.csv` |
| S5 | `reports/sprint4_naming/naming_report.md` |
| S6 | `reports/sprint4_review/apply_report.md` |
| S7 | `reports/sprint4_review/skill_member_review.csv` |
| S8 | `reports/sprint4_review/mixed_topics_final_decisions.csv`, `final_review_decisions.csv` |
| S9 | `reports/sprint4_review/hierarchy_library_separate/` (`cuts_summary.csv`, `evaluation.csv`, `group_names.csv`, `info.json`, `single_topic_L2.csv`, `transversal_not_in_leaves.csv`) |
| S10 | `reports/sprint4_review/hierarchy/evaluation.csv`, `cuts_summary.csv` (option without the branch) |
| S11 | `reports/sprint4_hierarchy/esco_purity.csv`, `cuts_summary.csv` (before the review) |
| S12 | `reports/v8_dev_evaluation_2026-10-30/addendum_gold_v4.md` |
| S13 | `reports/v8_dev_evaluation_2026-10-30/free_models_result.md` |
| S14 | `reports/batch_v8_mistral_status.md` |
| S15 | `reports/qwen_v3_batch_paused.md` |
| S16 | `reports/token_calls.csv` |
| S17 | `reports/sprint4_naming/review_allocation.csv` |
| S18 | `PROJECT_CHECKLIST.md` |
| S19 | `docs/HANDOFF.md` ("Hierarchy = Sprint 4 (brief p.2)") |
| S20 | `reports/v8_dev_evaluation_2026-10-30.md` (prompt decision rule) |
