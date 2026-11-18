# How to review the Sprint 4 names

Each of us has one sheet: `review_dhanush.xlsx`, `review_priyanka.xlsx`, `review_lochan.xlsx`.
All names are AI-generated (`openai/gpt-oss-120b`) and unreviewed. You decide; the model only suggests.
Work alone: do not look at the other sheets until you have finished (the shared rows measure agreement).

## Tab "topics" (one leaf topic per row)

1. Read `top_10_members` first: these are the 10 skills closest to the topic centre.
2. Read `new_name`. Check that it describes **all** the members, not only some of them.
3. Compare it with `lochan_name` (Lochan's earlier name). Either one, or neither, can be right.
4. Fill `decision` (drop-down):
   - `keep`: the new name fits the members.
   - `rename`: the members belong together but the name is wrong or too broad. Write the name in `better_name`.
   - `mixed`: the members do not belong together (two or more unrelated groups, or grouped by spelling, e.g.
     acronyms that share letters).
   - `not_a_skill`: most members are not skills (traits, industries, job titles, duties, credentials).
5. Use `note` for anything else (e.g. "half are tools, half are methods").

`item_type` says why the row is there: `flagged` (the model flagged it), `disagreement` (one of the 30 names
furthest from Lochan's), `random` (random check). `shared = yes` rows are in all three sheets.
`parent_group` is the cut B L2 group ID (L2 groups have no names).

## Tab "groups" (cut B upper levels: L4 = top, L3 = middle)

Read `child_topic_names`. Check that `new_name` covers all of them. Same decisions: `keep`, `rename` (+ `better_name`),
`mixed` if the child topics do not fit together under one name.

## Tab "misfits" (skills that may sit in the wrong topic)

`cos_own` = similarity of the skill to its own topic's centre; `cos_nearest` = similarity to the closest other
topic (`nearest_topic_name`). `reason`: `closer_to_other`, `low_own_5pct` (in the 5% least similar to their own
topic), or `both`. Put an `x` in one column:
- `keep_here`: the skill belongs in its current topic.
- `move_to`: it belongs elsewhere. Write the target topic ID (usually `nearest_topic_id`).
- `remove`: it is not a skill, or it fits no topic.

## How rows were shared out

- 10 random topics are in all three sheets. The other items are split so that each sheet has about the same number.
- Disagreement topics went to the person whose area they come from. The area comes from the LinkedIn job functions of
  the postings that mention the topic's skills. Priyanka gets SALE, MRKT, ADVR, BD and IT. Lochan gets HCPR and ENG,
  plus MNFC, PROD, SUPL, DIST, QA and PRCH for operations. A topic counts when at least half its postings carry those
  codes. The rest were shared out evenly. Acronym topics are often tagged IT, so Priyanka has the most disagreements.
- L4/L3 groups were dealt out in turn; the misfit top 30 were dealt out 10 each.
- The full list is in `review_allocation.csv`. The method and the numbers are in `naming_report.md`.
