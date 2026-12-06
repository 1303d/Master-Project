# Shrinkage experiment for task group → skill links: plan (written and committed 2026-12-06, BEFORE any result)

Report only, for the first release after the demo. No paid calls. The serving DB, the API, the link rule in use and
the demo tag do not change. Script: `scripts/shrinkage_experiment.py`. Output: `reports/integration/shrinkage_results.json`.

## 1. Why

Many shown links rest on small counts (support 5–10). Raw lift is noisy there, so the top 5 moves between resamples
(E19) and 34 of the 100 displayed task groups have no link. Shrinkage scores discount small counts in a principled way.

## 2. Variants (one score each; everything else identical)

For a pair (IWA group g, skill s) in a posting set of n postings: N = support (postings where a task of g has an
explicit link to s), n_g = postings with a task of g, n_s = postings that mention s, E = n_g · n_s / n (expected
count under independence). Lift = N / E.

- **(a) current:** lift; ranked by support, then lift.
- **(b) hyper-lift** (Hahsler & Hornik 2007, δ = 0.99): N / Q₀.₉₉, where Q₀.₉₉ is the 99% quantile of the
  hypergeometric count under independence (population n, n_s successes, n_g draws). Q = 0 gives +∞ (above 1).
  Ranked by support, then hyper-lift (only the score changes from (a)).
- **(c) empirical-Bayes Gamma–Poisson shrinker** (DuMouchel 1999; DuMouchel & Pregibon 2001): N ~ Poisson(λE),
  λ ~ π·Gamma(α₁, β₁) + (1−π)·Gamma(α₂, β₂). The prior is fitted by maximum likelihood (zero-truncated, on every
  pair with N ≥ 1 of that posting set; start values α₁ 0.2, β₁ 0.1, α₂ 2, β₂ 4, π 1/3, as openEBGM), once per
  posting set and level (cross-role: all postings of the set; role level: that role's postings). Score = **EB05**,
  the 5th percentile of the posterior of λ. Ranked by EB05 (descending), then support.

## 3. Same structure and display rule

- Role-level links first, then cross-role links for skills in ≥ 3 postings of the role group (`app/rules.py`);
  support ≥ 5; role level also needs the group in ≥ 5 of the role's postings.
- Shown when support ≥ 5, **score > 1**, and stable: score > 1 in ≥ 90% of 200 bootstrap resamples (seed 20261203).
  For (a) the score is lift, so (a) is the current rule. For (c) the bootstrap re-computes N and E and keeps the
  prior of the full posting set. Nothing else changes.
- Implementation: the variant replaces only the score inside `task_taxonomy.full_v1.pair_stats_fast` (used by both
  the role-level and the cross-role code), plus the ranking key for (c).

## 4. Metrics (per variant; same resamples and units as `scripts/map_stability.py`)

1. Median top-5 Jaccard over 20 resamples of 80% (seeds 20261210–20261229): all groups with a full-data list, and
   displayed groups only (common on the role page: share ≥ 0.25, seniority "all"; 100 groups).
2. Displayed groups with at least one link (coverage).
3. Median links per displayed group (uncapped; 0 counts).
4. Paraphrase **Needed-only** Jaccard (dev): the 200 duty pairs of `scripts/serving_checks.py`, top-1 groups from
   the API (unchanged), each side's Needed list from the variant; mean over pairs where either side is non-empty.
   Sanity: (a) must give 0.607 (handoff section 11).

Sanity: (a) all-groups stability must equal `map_stability.json` (0.725); (a) coverage 66.

## 5. O\*NET check (reported, no bar, no decision)

The O\*NET Skills-Task Library (26,072 task–skill connections, O\*NET 31.0) is **not published as a data file**:
checked 2026-12-06 against the O\*NET 31.0 database file list and the HumRRO summary (2026 No. 131), which give no
download. Substitute, decided now: O\*NET 31.0 **Essential Skills to Work Activities** and **Transferable Skills to
Work Activities** (skill element level 2.A.x.x / 2.B.x.x → GWA level 4.A.x.x.x; public CSVs). A link (g, s) is
"under O\*NET" when s maps to an Essential or Transferable skill (`skill_links.csv`, O\*NET Essential / Transferable
rows) and that skill is linked to g's GWA. Reported per variant: links evaluable (skill maps) and, of those, the share
under O\*NET. Expected to cover few links (89 of our skills map at all); software skills have no activity linkage.

## 6. Decision rule (fixed now)

**The variant with the highest displayed-group stability wins, provided its coverage (metric 2) drops by no more
than 10% against (a).** A tie keeps (a). **Shipping also needs label-sheet precision** (E16), checked later once
the sheet is labelled; until then the winner is provisional.

Also reported: 3 real examples per variant for the demo roles (each demo role's most common displayed group with a
list), showing which links entered or left the top 5 and why (support, lift, score).
