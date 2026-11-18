# Initiative gold set — how to fill `initiatives_30.csv`

The gold set checks the end goal of the project: **given a business initiative, return the right tasks and skills.**
It has 30 initiatives: 10 per sector (AI/Data, IT, Legal).

## Who does what
1. The 30 initiative texts are final (drafted by Claude, 4 reworded by GPT, reviewed by Dhanush).
2. **Dhanush labels all 30 alone** (single labeller; a limitation for the report). Files:
   `data/gold/labelling/Dhanush_all/initiatives_dev_10.csv` first, then `initiatives_test_20.csv`.
3. Labels may start from an LLM suggestion, but a person must check every item. Write `LLM-suggested, human-corrected`
   in `notes` when you do this. The report must say how the labels were made.

## Columns
| column | what to write |
|---|---|
| `initiative_id` | Given (I01–I30). Do not change it. |
| `sector` | Given: I01–I10 AI/Data, I11–I20 IT, I21–I30 Legal. |
| `split` | Given. **dev** (10 rows) = used to set the weights. **test** (20 rows) = scored once at the end. Do not change it. |
| `initiative_text` | One or two sentences, written as a business manager would say it. Example: "Move our on-premise data warehouse to the cloud and give the sales team self-service dashboards." Do not use skill or tool names unless a real manager would. |
| `expected_tasks` | The tasks the initiative needs, as `task_id:grade`, separated by `; `. |
| `expected_skills` | The skills the initiative needs, as `id:grade`, separated by `; `. The id is a `canonical_skill_id` (SK…) or a `topic_id` (T…) when a whole topic fits. |
| `labeller` | Your name. |
| `notes` | Anything unclear, and how the labels were made. |

## Grades
- **2 = essential**: the initiative fails without it.
- **1 = useful**: it helps, but it is not required.
- Do not list grade-0 items. Anything not listed counts as 0.

Example: `expected_tasks` = `onet:12345:2; onet:23456:1`. `expected_skills` = `SK1a2b3c4d5e:2; T0123:1`.

## Where to find the IDs (`data/gold/lookups/`)
- `tasks_lookup.csv`: the 352 O*NET tasks of our 19 occupations (task_id, sector, occupation, task text).
- `skills_lookup.csv`: the 10,954 skills (canonical_skill_id, name, mentions, tree, topic). The tree is Concept,
  Tools, or Noise. Noise skills have only a low-confidence display topic.
- `topics_lookup.csv`: the 481 topics and tool nodes (topic_id, name, tree, number of skills).

Search these files with Excel's filter. Pick from the initiative's own sector first. Cross-sector items are allowed.

## Rules
1. Aim for 3–8 tasks and 5–15 skills per initiative.
2. Prefer specific skills over whole topics. Use a topic id only when most of its skills fit.
3. Do not label from what the system returns. Label before you see any system output.
4. Keep the CSV as UTF-8, and do not add or delete columns.

## Limitations to know
- Tasks come from O\*NET (fallback A) until Section A delivers its own tasks. O\*NET has no DevOps/SRE or ML-engineer
  occupation, so these roles use the nearest occupations (Computer Network Architects + Software Developers; Data
  Scientists + Computer and Information Research Scientists). The `contracts` role is merged into `compliance`.
- O\*NET task text is © O\*NET 31.0 (CC BY 4.0).
