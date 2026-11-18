# Pre-registered rule v2: two-run agreement (written 2026-11-05T05:47:51Z, 2026-11-05)

Two-run agreement is adopted if, on fresh labelled postings (not dev, not test), its strict F1 is at least
plain Mistral v8's strict F1. Written before any fresh postings were labelled.

Context: on dev, agreement failed rule v1 (mistral_filters_decision_rule.md) on recall (-0.042 vs -0.020 allowed);
see mistral_filters_result.md. Scoring: src/evaluate.py strict, unchanged.
