# Pre-registered rule: Mistral v8 precision fixes (written 2026-11-05T02:32:38Z, before any filter result or the repeat run)

Base: mistral-large-4-0_v8 (dev, 50 postings). Gold: v4 without model hints, dev only. Scoring: src/evaluate.py
(strict one-to-one). Paired bootstrap 2,000 draws vs the base.

Variants (filters use only the prompt's written rules, ESCO/O*NET, and posting text; no gold):
- F1 trait: drop items that link_reference.link() marks "trait" (ESCO attitudes / O*NET Work Styles, rule E).
- F2 zone: drop items whose evidence sits in company / benefits / EEO text (heading or cue words).
- F3 rule-list: drop items whose normalised name equals a quoted example in prompt v8 rules 9-11.
- F123: all three filters.
- A agree: base intersected with repeat run (--repeat 1, same settings): keep items found by both
  (strict one-to-one match between the two runs); the base wording is kept.
- A+F123: agreement, then all three filters.

Adopt a variant only if, vs the base on strict scoring: precision rises by >= .03 AND recall falls by <= .02.
If several qualify, take the one with the highest strict F1. Not to be changed after results.

Also reported (not part of the decision): rule-violation share = share of predicted items flagged as trait,
setting/industry, business outcome, or routine duty object by fixed heuristics (dev_diagnosis.py word lists +
rule 9-11 examples), for Haiku v8, Qwen v8 and each Mistral variant. Gold-free heuristic: compare runs, not absolutes.
