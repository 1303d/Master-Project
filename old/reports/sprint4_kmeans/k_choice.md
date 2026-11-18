# k-means with an optimal K: sweep result and candidates (2026-11-05)

Input: Sprint 3 skills, 11,093 rows, bge-small-en-v1.5 384-d, `vectors_sha256` 8dc4dbdf… (checked against Supabase:
11,093 rows, 20 sampled vectors equal; `run_manifest.json`). sklearn KMeans (full Lloyd, not MiniBatch), k-means++,
n_init 10, seeds 0-4; five 80% subsets (rng 0). K = 50-300 step 25, 350-600 step 50. Scripts: `src/kmeans_sweep.py`,
`src/kmeans_compare.py`. Curves: `curves_raw.png`, `curves_umap10.png`; tables: `metrics_raw.csv`, `metrics_umap10.csv`.

## What the curves say
- **No clear elbow** in either space. Raw 384-d: inertia falls 1-4% per +25 K, smoothly. UMAP-10: the drop per
  +25 K falls below 10% at K = 225-250 and keeps shrinking slowly.
- **Silhouette rises with K** in both spaces (raw .056 -> .104, flat from about K = 450; UMAP-10 space .30 -> .46).
  It does not peak, so it does not pick a K.
- **Davies-Bouldin improves with K, and Calinski-Harabasz worsens with K** (raw), as usual; neither picks a K.
- **Stability depends on the space, not K.** Raw 384-d: subset AMI falls from .68 (K 50) to .54 (K 600); at K 200
  it is .62, well below HDBSCAN's .842. UMAP-10: subset AMI is .87-.89 for every K, highest at K 250 (.889) and
  K 350 (.888).
- So the metrics do not agree on one K. Raw 384-d k-means is unstable at every K and is not a candidate.

## Candidates (all on UMAP-10), against HDBSCAN 374 (same skills)
| measure | K 250 | K 350 | HDBSCAN 374 |
|---|---|---|---|
| skills / mentions covered | 100% / 100% | 100% / 100% | 77.9% / 76.5% |
| AMI across 80% subsets | .889 | .888 | .842 (clustered only) |
| topic Jaccard median; stable share (>= .75) | .759; 52% | .770; 53% | .535; 19% |
| ESCO coverage | 97.6% | 97.7% | 94.9% |
| ESCO purity (mean over clusters) | .350 | .396 | .450 |
| silhouette, cosine 384-d | .044 | .054 | .113 (clustered only) |
| cluster size min / median / max | 7 / 39 / 110 | 3 / 28 / 114 | 10 / 18.5 / 91 |
| HDBSCAN noise skills close to a k-means centroid | 601 of 2,447 | 786 of 2,447 | - |
| k-means clusters that are mostly HDBSCAN noise | 23 | 45 | - |

K 250 = the UMAP-10 elbow region plus the top stability. K 350 = the same stability, size close to HDBSCAN, so the
fairest comparison. K 200 (Dhanush's estimate) is close to K 250 but slightly less stable (.887).

## Sanity check (20 random clusters, 10 members closest to the centroid; `sample_clusters_umap10_k*.csv`)
Most clusters are coherent (SQL databases, forklift operation, statistical methods, Cisco networking, languages,
cost estimation). Problems seen: clusters formed by **surface form, not meaning** (acronyms: "COGS; ESG; MCG;
DRGs; ICD-CM" at K 250, "PoC; DSC; SPC; HPC; SPARC" at K 350; "CRM; CRON; Creo"); **mixed** ("packaging design" with
"build systems"); **generic single words** ("planning", "software", "strategy", "research"); and a
**trait-like** cluster ("creative thinking; conceptual thinking; brainstorming"). Every k-means skill must sit
somewhere, so HDBSCAN's noise lands in these clusters (45 clusters at K 350 are mostly HDBSCAN noise).

## ESCO purity against a random baseline (`purity_baseline.csv`, `src/purity_baseline.py`)
Purity rises with K by itself (small clusters are purer by chance). Baseline = the same labels shuffled over the
same skills (20 permutations; cluster sizes kept; HDBSCAN noise stays noise).

| clustering | purity | random baseline (sd) | purity - baseline |
|---|---|---|---|
| k-means UMAP-10 K 200 | .331 | .105 (.003) | +.225 |
| k-means UMAP-10 K 250 | .350 | .119 (.003) | +.232 |
| k-means UMAP-10 K 350 | .396 | .141 (.003) | +.255 |
| HDBSCAN 374 | .450 | .165 (.004) | +.285 |

After the baseline, K 350 is still a little purer than K 250 (+.023, far above the shuffle sd of .003), but most of
the raw gap (.046) was cluster size. HDBSCAN stays highest, but it scores only the 78% of skills it clusters (the
easier ones), so this is not a like-for-like win.

## Decision
**Chosen: UMAP-10, K = 250** (Dhanush with Claude Desktop, 2026-11-05; replaces an earlier pick of K 350).
Reasoning: no single optimal K exists; stability is flat from K 200 to 350 (subset AMI .887-.889) and silhouette
rises with K, as usual for text embeddings. K 250 sits in the elbow region with the top stability, the two signals
that point anywhere. ESCO purity is not used to choose K (it rises with K). Bigger leaves (median 39 skills) are
fine because parent levels are built on top, and 250 leaves are easier to name and review than 350.
Report wording: "K = 200-350 is equally stable; we chose 250 at the elbow region."
**K = 350 is kept as a sensitivity result** (closest in size to HDBSCAN 374): `comparison_umap10_k350.csv`.
Finer leaves would matter only if the team decides so; K 350's baseline-adjusted purity is +.023 higher.
**Raw 384-d k-means was unstable at every K** (subset AMI .54-.68), which supports reducing to UMAP-10 first, the same
choice Sprint 3 made for HDBSCAN.
Outputs for K 250: `assignments_umap10_k250.csv`, `sample_clusters_umap10_k250.csv`, `comparison_umap10_k250.csv`,
`noise_umap10_k250.json`.

## Final leaves: k-means K 250 vs HDBSCAN 374 (fair check on all 11,093 skills)
Rule fixed before the check (Dhanush with Claude Desktop, 2026-11-05): **if HDBSCAN with weak members has a higher
ESCO purity minus baseline than k-means K 250, use HDBSCAN 374; otherwise k-means K 250.**
HDBSCAN full assignment = clustered skills plus the 2,447 noise skills as weak members of their nearest topic
centroid (cosine, 384-d; `load_taxonomy.memberships`, the Sprint 3 rule behind the Supabase `member_of` table).

| | purity | baseline | purity - baseline | subset AMI | seed AMI |
|---|---|---|---|---|---|
| k-means UMAP-10 K 250 | .350 | .119 | **+.232** | .889 | .902 |
| HDBSCAN 374, all skills (with weak members) | .410 | .147 | **+.263** | .842* | .946* |
| HDBSCAN 374, clustered skills only | .450 | .165 | +.285 | .842 | .946 |

\* Sprint 3 stability, measured on clustered skills only (weak members are not re-clustered).

**Result: HDBSCAN 374 is used for the final leaves** (+.263 > +.232). k-means stays in the report: "the optimal K is
200-350 (chosen 250); k-means is more stable (subset AMI .889 vs .842; 52% vs 19% of topics stable), but HDBSCAN's
topics agree better with ESCO even after the baseline and with every skill assigned." HDBSCAN also keeps the Sprint 3
tables, the assigned/weak memberships and the skill library links. Table: `comparison_final.csv`.
