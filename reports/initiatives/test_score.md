# Initiative → tasks → skills: test score (20 initiatives, scored once)

Weights (tuned on the 10 dev initiatives only): w_sim 1.0, w_role 0.15, w_onet 0.0, w_spec 0.1, w_spec_skill 2.0.
Gold = LLM labels (Claude draft → GPT review, 10% edit rate → Claude adjudication), not human; dev weights were chosen on GPT draft labels (unverified). Sector filter on (the initiative's sector). @10 = top 10 returned.

Skill columns: primary = logged equivalence (alias sheet + automatic norm / no-space / acronym pairs); strict = alias sheet only (sensitivity; the acronym rule adds some false pairs).

| sector | n | task nDCG@10 | task Recall@10 | skill nDCG@10 | skill Recall@10 | skill nDCG@10 strict | skill Recall@10 strict |
|---|---|---|---|---|---|---|---|
| AI/Data | 6 | 0.210 | 0.269 | 0.103 | 0.108 | 0.103 | 0.108 |
| IT | 7 | 0.310 | 0.303 | 0.057 | 0.071 | 0.057 | 0.071 |
| Legal | 7 | 0.235 | 0.319 | 0.000 | 0.000 | 0.000 | 0.000 |
| overall | 20 | 0.254 | 0.299 | 0.051 | 0.057 | 0.051 | 0.057 |
