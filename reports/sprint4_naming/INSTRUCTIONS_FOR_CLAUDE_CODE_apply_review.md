# Apply the Sprint 4 review decisions and finish Sprint 4 (2026-11-06)

From Dhanush (with Claude Desktop). Read this whole file and `PROJECT_CHECKLIST.md` first. Dev data only; never open
the test half. **ASK** where marked. Commit at the end; don't push until Dhanush says so.

## Inputs (copy into reports/sprint4_review/)
- `final_review_decisions.csv`: 156 rows (3 review sheets + the 10 shared rows): final decision, name or target
  topic, notes, source, provenance.
- `mixed_topics_final_decisions.csv`: the 51 mixed topics: tag, action, new name, hierarchy status, member routing.
  It supersedes the review sheets for those topics.

Provenance for every change: AI-assisted (Gemini, GPT, Claude), decisions delegated to and approved by Dhanush. The
human agreement check on the 10 shared rows was **not** done; record that as a limitation.

## 1. Member status table (new; nothing is ever deleted)
Create `skill_member_review`: one row per (skill, original topic) touched by any decision, with columns: skill,
original_topic, decision_source, status, target_topic, needs_posting_check (yes/no), note. Statuses:
`STAYS`, `MOVE_CONFIRMED`, `DESTINATION_CANDIDATE` (target needs a posting check), `KNOWN_SKILL_OR_TOOL` (clear
meaning, no home yet), `AMBIGUOUS_ACRONYM`, `NOT_A_SKILL_CANDIDATE`, `EXTRACTION_ERROR_CANDIDATE`, `MANUAL_REVIEW`.
Every skill string keeps its posting IDs. Rejections happen only after evidence review, never in this step.

## 2. Apply the topic decisions
- **Renames:** apply every final name in both files. Two are pending: T0282 → "Quality Management Standards" and
  T0070 → "Construction, Safety and Environmental Regulations". Apply them only if the full member list supports
  the broader name; otherwise report and **ASK**.
- **Member moves:** move only the members named in the notes, with the statuses above. "conditional", "candidate",
  "if …" and "context check" mean `DESTINATION_CANDIDATE` or `MANUAL_REVIEW`, not a confirmed move.
- **Removals from the hierarchy:** T0328, T0299, T0301, T0172, T0026, and T0313 (after its check in step 3).
- **Reinstate:** T0293 as "Sewing Techniques"; confirm its parent (BL2_041 proposed) by centroid distance.
- **Excluded topics** (dissolved, rescued, or the 22 look-alikes) stay out; their members go into the status table.

## 3. Full-membership check (the review only saw 10 members per topic)
For every topic touched by a decision: list all members. For members not covered by a decision, compute cosine
similarity to the topic's centroid and to the nearest other topic's centroid. Report how many fit the topic's
(new) name, how many are closer to another topic, and list them. Specific checks:
- **T0172, T0313, T0026** (removed): route unseen members by the same logic (T0172's manufacturing members →
  T0202). For T0313, if a coherent IT-installation subgroup exists, **ASK** before removing it.
- **T0268, T0183, T0205, T0315, T0353, T0090, T0308, T0342:** confirm the kept core still holds with all members.
Don't move unseen members automatically; put them in the status table as `DESTINATION_CANDIDATE`.

## 4. Rebuild the hierarchy on the new leaf set (330 topics)
Same method as before: Ward linkage over normalised centroids, 4 levels. Choose the cut with the rule fixed before
results: about 40–80 L2 parents and 8–15 top-level groups; report the alternatives as before. Re-name only groups
whose children changed (same free model, gpt-oss-120b, same prompt). Record the wrong-parent notes from the review
(T0090 under Creative Design, T0205 under Electrical Engineering, T0353 under Mechanical) and say whether the
rebuild fixed them.

## 5. Evaluation (checklist A6)
Per level: ESCO purity minus random baseline (as before), ESCO coverage (share of groups with at least one
ESCO-linked member), and nearest-neighbour agreement. Stability (AMI) as before. Note the ESCO version mismatch
(106 unscorable linked skills).

## 6. Skill library branch (checklist A5)
Propose where the skill library (196 skills, 39 transversal topics) sits: a separate cross-sector branch next to
the 8 top-level groups. Give 2 options with their effect on the numbers, and **ASK** before applying.

## 7. Supabase tables (checklist A9)
Load with `taxonomy_version = 'sprint4_v1'`, alongside existing tables (don't overwrite): topics (id, name,
description, size, centroid, in_hierarchy), topic_membership (skill, topic, strength; weak members marked),
topic_hierarchy (parent–child, all levels), skill_member_review (step 1). Keep the old versions.

## 8. Report and bookkeeping
- Write `reports/sprint4_review/apply_report.md`: counts per action, renames applied or held, full-membership
  findings, the new hierarchy (cut, group counts, stability), evaluation per level, library proposal, open items.
- Update `PROJECT_CHECKLIST.md` (A3, A4, A5, A6, A7, A8, A9) with dates.
- Log token use in `token_calls.csv`.
- Commit. Don't push. Then stop and send Dhanush a short summary.
