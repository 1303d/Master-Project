# Task–skill map, query path, noise display — plan (2026-11-18, not run)

Goal (brief): **business initiative → ranked tasks → ranked skills, with supporting postings.** Skill side = the closed
Sprint 3–4 layout (`sprint4_er_final/`). Task side = O*NET for now (fallback A), Section A's tasks later (drop-in).

## 1. Task side, fallback A: O*NET 31.0 task statements
Files: `data/reference/onet_tasks/` (gitignored; from `db_31_0_text.zip`: Task Statements, Tasks to DWAs, Task Ratings,
Occupation Data, Work Activities). Our 13 role groups (`data/batch/batch3s_2000_ids.csv`) → O*NET-SOC:

| sector | role group (postings) | O*NET-SOC (tasks) |
|---|---|---|
| AI/Data | ML / AI engineer (101) | 15-2051.00 Data Scientists (16); 15-1221.00 Computer & Information Research Scientists (15) |
| AI/Data | data analyst (228) | 15-2051.01 Business Intelligence Analysts (17); 15-2041.00 Statisticians (19) |
| AI/Data | data engineer (210) | 15-1243.00 Database Architects (25); 15-1243.01 Data Warehousing Specialists (18) |
| AI/Data | data scientist (127) | 15-2051.00 Data Scientists (16) |
| IT | IT management / DBA (51) | 11-3021.00 Computer & Information Systems Managers (17); 15-1242.00 Database Administrators (18) |
| IT | cloud / devops / SRE (116) | 15-1241.00 Computer Network Architects (33); 15-1252.00 Software Developers (17) |
| IT | security (151) | 15-1212.00 Information Security Analysts (11); 15-1299.05 Information Security Engineers (20) |
| IT | support / help desk (168) | 15-1232.00 Computer User Support Specialists (16); 15-1231.00 Computer Network Support Specialists (26) |
| IT | systems / network admin (181) | 15-1244.00 Network & Computer Systems Administrators (20); 15-1241.00 (33) |
| Legal | attorney / counsel (399) | 23-1011.00 Lawyers (22) |
| Legal | compliance (50) | 13-1041.00 Compliance Officers (16) |
| Legal | contracts (10) | 23-1011.00 + 23-2011.00 (weak: only 10 postings; no closer O*NET occupation) |
| Legal | paralegal / legal assistant (208) | 23-2011.00 Paralegals & Legal Assistants (12); 43-6012.00 Legal Secretaries (14) |

**19 occupations, ~352 task statements** (most Core), ~190 DWAs. Gaps to state in the report: no DevOps/SRE or
ML-engineer occupation in O*NET (nearest codes used); O*NET tasks are generic, not posting-specific.

## 2. Join: task → skill topics (at topic level, per the data model)
For task t (occupation c) and concept topic / tool node k:
- **sim(t, k)** = cosine between the bge-small embedding of the task statement and the topic centroid (name + evidence
  vectors). Free, local.
- **role prior(k, c)** = share of postings of the role groups mapped to c that contain a member of k (from our 2,000
  postings). This ties O*NET's generic tasks to what our postings actually ask for.
- **O\*NET prior(k, c)** = our skills in k linked to O*NET Technology / Knowledge elements that O*NET lists for c
  (`Software Skills.txt` has SOC codes; Knowledge ratings per SOC). Optional third term.
- **score** = a·sim + b·role prior + c·O\*NET prior, with fixed weights chosen on the 10 dev initiatives only (below).
  Keep top 10 topics per task with score + evidence (top member skills, n supporting postings, O*NET element).
- Output `task_skill_map(task_id, topic_id, score, sim, role_prior, onet_prior, n_postings, evidence)`.
- Cost: $0 (embeddings local).

**Drop-in for Section A:** the join reads only a `tasks(task_id, task_text, source, role_or_occupation, sector)` table.
O*NET fills it now (source = onet); Section A's tasks replace or join it later with the same columns. Nothing
downstream reads O*NET directly except the optional O*NET prior.

## 3. Fallback B: task extraction from our 2,000 postings (cost estimate only)
Same set-up as the skill extraction (Batch, cached prompt). Reference: skill extraction of batch3s with Sonnet cost
**$9.42**. Task output is similar in size → **Sonnet ≈ $7–9.5**: does **not** fit (spend ~$20.97, $4.03 left under the
$25 stop). Options: Sonnet on a stratified 300-posting sample ≈ **$1.1–1.4**; Haiku 5.5 on all 2,000 ≈ **$0.4–0.5**
(20× cheaper per token; quality unproven for tasks). Recommendation: only if O*NET tasks prove too generic on the dev
initiatives; then the 300-posting Sonnet sample.

## 4. Query path: initiative → tasks → skills
1. Embed the initiative with bge-small (query instruction prefix for retrieval; tasks embedded as passages).
2. Retrieve the top 20 tasks by cosine, filter by sector if given; optional Sonnet re-rank of the 20 (≈ $0.002 per
   query; demo only, cached).
3. For the top 10 tasks: top topics from `task_skill_map`; within each topic, skills ranked by posting count in the
   matching role groups; tools shown from the Tools branch (vendor family badge), cross-sector badge.
4. Optional one-hop suggestions from `skill_relations` (related_to / product_of; max 5 per skill, same sector — the
   guards in `docs/skill_relations_plan.md`).
5. Supporting postings: postings of the mapped roles that contain ≥ 2 returned skills, with the evidence quotes
   highlighted (masked text, local only).
- **Demo shows:** initiative box → ranked tasks (occupation, score) → per task the ranked topics and skills (concept vs
  tool) → 3 supporting postings with highlighted evidence → a "why" panel (sim, role prior, O*NET prior).

## 5. Gold set: 30 initiatives (course requirement)
- 10 per sector (AI/Data, IT, Legal); split **10 dev (weights, re-rank on/off) / 20 test (scored once)**.
- Initiatives written by people (team), not generated; labels LLM-suggested, human-corrected (as for the skill gold),
  and the report says so.
- File `data/gold/initiatives_30.csv`:
  `initiative_id, split, sector, initiative_text, gold_tasks (task_id:grade; …, grade 2 = essential, 1 = useful),
  gold_topics (topic_id:grade; …), gold_skills (canonical_skill_id:grade; …), labelled_by, label_method, notes`.
- Metrics: nDCG@10 and Recall@10 for tasks and for skills; per sector; plus "supporting postings found" rate.

## 6. Low-confidence topic for HDBSCAN noise skills (display only)
- **1,714 skills** (15.6% of skills, 9.5% of mentions) are in no node after the tool layer (concept noise).
- Each gets a `display_topic_id` = nearest concept-topic centroid, kept only if its cosine ≥ that topic's own 10th
  percentile member-to-centroid cosine (topic-specific bar; the flat 0.5 bar was too low for bge). Estimate:
  **911 of 1,714** pass; the rest stay "Unassigned".
- Always flagged `low_confidence = true`, with `assign_cos` and `margin` (best − second best; median only 0.012, so
  the choice is often close). Not used in any metric, hierarchy, flagged share or Sprint 5 join; display only.
- Cost $0.

## Costs
| step | cost |
|---|---|
| O*NET task side, join, noise display | $0 (local) |
| Query re-rank (optional, demo) | ≈ $0.002 / query |
| Fallback B: Sonnet all 2,000 / Sonnet 300 sample / Haiku all | ≈ $7–9.5 (over budget) / $1.1–1.4 / $0.4–0.5 |
