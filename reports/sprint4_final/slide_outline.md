# Sprint 4 slide outline: Section B (skill taxonomy)

Built from `sprint4_report.md`. Source codes in [brackets] are listed at the end of that report. Figures are in
`figures/`. 14 slides.

---

## Slide 1: Sprint 4 at a glance

- 374 topics named by one free model (gpt-oss-120b) [S5]
- Hand review applied: leaves 335 → 330 [S6]
- Hierarchy: 8 domain groups + "Cross-sector Skills" branch [S9]
- Evaluated against ESCO at every level [S9]

**Key numbers:** 374 named · 330 leaves · 9 top-level groups · 3,859 member-status rows

**Visual:** 4 stat tiles (no chart).

**Speaker notes:** This sprint turned the Sprint 3 topics into a named, reviewed, 4-level taxonomy. Everything was
measured against ESCO. The limits are on slide 12.

## Slide 2: Where Sprint 3 left us

- 28,777 mentions from 1,931 postings [S1]
- 11,449 → 11,093 clean skills, bge-small embeddings in Supabase [S1]
- HDBSCAN: 374 leaf topics, stability AMI 0.84 [S1]
- Skill library: 196 cross-sector skills, 980 links (249 strong) [S1]

**Key numbers:** 1,931 · 11,093 · 374 · 196

**Visual:** pipeline strip (Snapshot → Clean → Embed → Cluster → Library), as in the Sprint 3 deck.

**Speaker notes:** Sprint 3 gave us flat topics with no names and no parents. Sprint 4 builds on exactly these
374 topics. The extraction is still prompt v3.

## Slide 3: Sprint 4 goal

- Name every topic
- Build parent levels (hierarchy)
- Evaluate against ESCO
- Review by hand: "reject vague or mixed topics", "review the hierarchy by hand" [S18 A3]

**Key numbers:** 4 goals

**Visual:** 4-step checklist graphic.

**Speaker notes:** The brief puts the hierarchy in Sprint 4. We also answered the professor's question on k-means
with an optimal K, which comes next.

## Slide 4: k-means with the optimal K

- Sweep K = 50–600, 5 seeds, five 80% subsets, raw 384-d and UMAP-10 [S2]
- No clear elbow; silhouette rises with K; DB and CH do not pick a K [S2]
- Stability is flat in UMAP-10: AMI .887–.889 for K = 200–350 [S2]
- Raw 384-d is unstable at every K (AMI .54–.68) [S2]
- Finding: "K = 200–350 equally stable; K = 250 chosen" [S2]

**Key numbers:** K 250 · AMI .889

**Visual:** `fig01_kmeans_metrics.png`

**Speaker notes:** No single optimal K exists for these embeddings. The metrics disagree, and stability is flat
across 200–350. We chose 250 at the elbow region and kept 350 as a sensitivity check.

## Slide 5: Why HDBSCAN stayed as the leaves

- Purity rises with K by itself, so we subtract a shuffled baseline [S2]
- k-means K 250: purity − baseline +.232 [S4]
- HDBSCAN 374, all skills assigned: +.263 [S2]
- The rule was fixed before the check: the higher value wins → HDBSCAN [S2]
- k-means is more stable (AMI .889 vs .842) [S2]

**Key numbers:** +.263 vs +.232

**Visual:** table (k-means K 200 / 250 / 350 / HDBSCAN: purity, baseline, purity − baseline) from [S4].

**Speaker notes:** k-means is more stable, but HDBSCAN agrees better with ESCO, even after the baseline and with
every skill assigned. HDBSCAN also keeps the Sprint 3 tables and library links.

## Slide 6: Naming every topic

- One free model for all 374: gpt-oss-120b on Groq, 10 per call, temperature 0 [S5]
- The model changed from Qwen, whose quota was used by the v3 batch (stopped at 100 of 374) [S5, S15]
- Flags: ok 327, mixed 40, not_a_skill 7, vague 0 [S5]
- Lochan's names: exact 90, close 240, different 44 [S5]
- Tokens: 109,885 for 374 topics [S5]

**Key numbers:** 327 ok · 40 mixed · 109,885 tokens

**Visual:** `fig07_naming.png`

**Speaker notes:** Names from one model are consistent. "Close" means a name-embedding cosine of at least .80. The
100 Qwen names agree with the new names on 85 of 100, exact or close.

## Slide 7: How the review worked

- Three sheets of 58–59 items each [S17]
- Items: 47 flagged topics, 30 biggest disagreements, 30 random (10 shared), 33 group names, 30 misfit skills
  [S17, S5]
- 51 mixed topics got a tag: LOOKALIKE 32, SPLIT 12, STRAYS 6, NOT_A_SKILL 1 [S8]
- 156 final decisions [S8]

**Key numbers:** 156 decisions · 51 mixed topics

**Visual:** table of the four tags, with one example each, from `mixed_topics_final_decisions.csv`.

**Speaker notes:** Lookalikes are acronym clusters grouped by spelling. Split topics hold two real groups. Strays are
a good core with a few wrong members. The decisions were AI-assisted; see slide 12.

## Slide 8: What changed, and nothing is deleted

- Leaves 335 → 330: 6 removed, T0293 "Sewing Techniques" reinstated [S6]
- 20 renames, including T0070 and T0282 after a check of all members [S6]
- 8 splits, 10 dissolved, 2 rescued; 22 look-alikes stay excluded [S6]
- Member status table: 3,859 rows; 123 moves confirmed, 760 candidates, 847 for manual review [S7]
- No skill is rejected; every row keeps its posting IDs [S6]

**Key numbers:** 330 leaves · 3,859 rows · 123 confirmed moves

**Visual:** `fig02_leaf_counts.png` + `fig03_member_status.png`

**Speaker notes:** Removing a topic never removes a skill. Each touched skill has a status, so Sprint 5 can check
the postings before anything moves for good.

## Slide 9: The hierarchy

- Ward linkage over normalised centroids; ESCO is not in the distance [S6]
- Cut rule fixed beforehand: about 40–80 L2 parents, 8–15 top groups → cut B [S9]
- Cut B: 80 L2 / 25 L3 / 8 L4 + the Cross-sector Skills branch [S9]
- Cross-sector branch: 37 transversal topics; 908 library links kept [S9]
- Group names: AI-generated, **pending team review** [S6]

**Key numbers:** 80 / 25 / 8 (+1)

**Visual:** `fig04_tree_top_levels.png`

**Speaker notes:** Only cut B meets the rule. The cross-sector branch keeps generic skills like communication out of
the domain groups, while their links to domain topics are kept.

## Slide 10: Evaluation against ESCO, per level

- Purity − baseline (ESCO level 1): leaves .240, L2 .211, L3 .156, L4 .146 [S9]
- Coverage: .975 at L2; 1.000 at L3 and L4 [S9]
- NN agreement: .662 / .785 / .846 vs random .010 / .050 / .134 [S9]
- Every level beats the random baseline; the gap shrinks as groups grow [S9]

**Key numbers:** L2 +.211 · NN .846 at L4

**Visual:** `fig05_eval_per_level.png`

**Speaker notes:** Purity measures how often the skills in a group share an ESCO parent, minus chance. NN agreement
asks whether each topic's nearest neighbour sits in the same group.

## Slide 11: Before vs after the review

- L2 purity − baseline: .188 → .211 (ESCO level 1) [S11, S9]
- Topic-subset stability: L2 .710 → .750, L4 .543 → .677 [S11, S9]
- Without the branch (all 330 in the tree): L2 .183, L4 stability .58 / .62 [S6]
- The branch costs 8 single-topic L2 groups (4 without it) [S6]

**Key numbers:** .188 → .211 · .543 → .677

**Visual:** `fig05_eval_per_level.png` (left and right panels), or a small table.

**Speaker notes:** The separate branch is the main reason L2 and top-level stability improved. L3 and L4 purity are
about the same as before.

## Slide 12: Limitations

- **The review was AI-assisted** (Gemini, GPT, Claude) and approved by one team member; **human agreement was not
  measured** [S6]
- Only the 10 members nearest each centre were reviewed; afterwards, 146 unseen members were found closer to
  another topic [S6]
- Names-only embeddings → acronym and look-alike clusters (32 LOOKALIKE) [S8]
- Noisy kept topics (T0205, T0353, T0090); wrong parents not fixed; 8 single-topic L2 groups [S6, S9]
- ESCO version mismatch: 106 unscorable linked skills; built on the Sprint 3 (v3) extraction [S6, S1]

**Key numbers:** human agreement not measured · 146 · 106

**Visual:** plain text slide (no chart).

**Speaker notes:** We state these plainly. The biggest is the review: one person approved AI-assisted decisions. The
next sprint fixes the agreement check and the extraction.

## Slide 13: Extraction work this sprint

- Gold v4 (dev, 50 postings): 737 labels, 77 changes; AI-proposed, approved, not labelled independently [S12]
- Prompt v8: +.057 strict F1 over v3 on Haiku [.022, .090] [S12]
- Free models (v8, gold v4, strict F1): Mistral Large 4 .707 > Qwen .670 > gpt-oss .637; Haiku .763 [S13]
- v8 batch paused at 433 of 2,000: Mistral's free allowance ran out [S14]

**Key numbers:** +.057 [.022, .090] · 433 / 2,000

**Visual:** `fig06_model_comparison.png`

**Speaker notes:** No free model reaches Haiku. Mistral beats Qwen by +.037 [+.003, +.077], but without model hints
the interval contains 0. All 2,000 postings will run on one approved model; the 433 are a pilot only.

## Slide 14: Next steps and Claude Code use

- Sprint 5: v8 extraction on one model; name-plus-description embeddings [S18]
- Member review queue: 760 posting checks + 847 manual reviews, by posting frequency [S7]
- 22 look-alike clusters, possible new topics, task–skill join with Section A [S18]
- Pending from Sprint 4: 33 group names, human agreement, over- and under-merge write-up [S18]
- Claude Code ran every step from written instructions; pipeline tokens by step from `token_calls.csv` [S16]

**Key numbers:** Sprint 4 naming used 109,885 + 26,225 tokens [S16]

**Visual:** `fig08_tokens.png`

**Speaker notes:** The rubric asks for Claude Code use and tokens. The chart shows pipeline API tokens per step. The
Claude Code session's own usage and the prompt log are still pending (C4/C5).
