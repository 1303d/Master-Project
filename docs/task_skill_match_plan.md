# Task → skill matching prototype (`task_skill_match_v3`, gate `tsm_gate_v3`) — offline, not run

## v3 correction (2026-11-30; v2 code archived in `data/batch/task_skill/_code_archive/task_skill_match_v2/`, v2 dry run read-only)
- Generic lexical suppression = explicit stop list ONLY (16 one-word concept names: build, work, management, data, updates,
  software, corporate, support, operations, process(es), system(s), project(s), business). No posting-frequency threshold,
  no noise-topic rule. Ambiguous-tool cues unchanged. Proximity slots stay 8.
- Restored triggers: litigation (8 candidates), DevOps (8), leadership (3).
- Cap comparison (`pilot12_dryrun_v3_cap20`, `pilot12_dryrun_v3_cap30`): strong candidates not sent 225 vs 43 (all
  same-sentence-only at cap 30, mostly the E16 run-on paragraph); worst case at 8,000 output tokens $1.291 vs $1.306.
  **Proposed: cap 30** (blind workbook generated for it with `export-coverage`; prompt file unchanged = v2).
- Residual: the stop list applies to concept skills only, so a tool-typed generic name ("Work") can still trigger.

(v2 description below.)

## v2 refinements (2026-11-30; v1 code archived in `data/batch/task_skill/_code_archive/task_skill_match_v1/`, v1 dry run kept read-only)
- **Payload:** per request a skill catalogue (each skill's details once) + per task `candidate_ids` and `unconfirmed_ids`
  (prompt `prompts/task_skill_match_v2.txt`; v1 prompt kept). Payload 824k → 405k chars (−51 %).
- **Ranking:** relevance = cosine(task, skill) + 0.30 overlap + 0.15 same sentence + 0.20 lexical; slots per bucket
  `proximity 8 / lexical 4 / embedding 4 / same_posting 4`, unused slots refilled by relevance; cap 20 (rest kept, not sent).
- **Generic lexical triggers:** one-word concept names in a stop list, in the Noise tree, or in ≥ 40 postings no longer
  trigger a candidate by name; the skill stays reachable via same-posting / proximity / embedding.
- **Disambiguation:** curated contextual cues (incl. S3, PC) replace "< 3 characters = ambiguous"; short names match
  lexically only by exact-case display label. An ambiguous lexical trigger without a cue in the task context is
  suppressed; an ambiguous candidate from another source is kept as `unconfirmed` (never presented as a confirmed tool).
- **Blind workbook:** adds `unconfirmed` and a `taxonomy` sheet (all 10,954 ids); reviewer additions `missing_skill_id_1..3`
  only accept valid taxonomy ids.
- **Known v2 risks:** 220 same-sentence candidates ranked out in run-on paragraphs (proximity slots 8); the
  posting-count part of the generic rule removes some domain words as triggers (litigation, DevOps, leadership).

(v1 description below.)

Code: `src/task_skill_match.py` (pure), `scripts/match_task_skills.py` (CLI), prompt `prompts/task_skill_match_v1.txt`,
tests `tests/test_task_skill_match.py`. Matches OUR extracted tasks (eval25 run, gate_v2.2) to OUR canonical skills
(`canonical_er`, 10,954 skills). Section A / O\*NET task maps are not used. No taxonomy or extraction file is changed.

## Defaults used (audit decisions, all configurable)
Hierarchy `sprint4_er_final/`; kind = majority extraction type (typed v9a); 524 held-for-review ER names keep their IDs;
candidates = same posting + proximity + alias/lexical + global bge-small top-10 (noise skills included, tree recorded);
cap 30 per task (the rest kept, `sent_to_model = false`); inferred links for concepts only, never tools;
ambiguous labels Teams, Microsoft Access, R, Go, C, Office, Zoom, Slack + any key shorter than 3 characters;
smoke postings excluded; Sonnet 5.5, effort medium.

## Rules
1. **Signals are not proof.** Same-posting presence, proximity, exact quotes, alias hits and embedding similarity only
   select candidates. The model judges each task separately; candidate ranks/scores are not sent to it.
2. **Candidate-ID restriction.** A link to an id outside that task's sent candidates is `rejected: not_a_candidate`.
3. **Zero matches allowed.** `no_match = true` with no links. `no_match` with links, or no links without `no_match`,
   is a contradiction (task status `contradictory_*`; such links go to review).
4. **Explicit vs inferred.** Explicit needs a verbatim support quote near the task (overlap / same sentence as the task
   evidence) that names the skill (or overlaps one of its posting mentions); otherwise review. Inferred concept links
   always go to review. Tools: inferred → `rejected: tool_requires_explicit`.
5. **Ambiguous labels.** Resolved only by cues in the TASK's own context (plus the quote if it is near the task), never
   by a mention elsewhere in the posting. Otherwise `unresolved` (kept for review).
6. **Nothing is dropped.** Every model link is a row (accepted / review / unresolved / rejected + reasons); every task
   gets exactly one status row (incl. `missing_in_output`, `request_failed_*`, `request_not_collected`);
   not-selected candidates stay in `candidates.jsonl`; failures stay in the run folder's `failures.jsonl`.
7. **Validation** (must be empty): complete task coverage, unique non-rejected task/skill pairs, candidate restriction,
   no unflagged contradictions.
8. **Evidence occurrences.** Every occurrence of a repeated quote is kept as a span (task and skill side).
9. **Review.** Blind candidate-coverage workbook (no model output, alphabetical, no scores) before any model-link review.

## Pilot (dry run `data/batch/task_skill/pilot12_dryrun_v1/`)
12 eval25 postings, 4 per sector (E03 E04 E13 E16 / E05 E17 E21 E23 / E14 E19 E20 E24); 187 tasks; chunks of ≤ 8
tasks → 28 requests. Live run (separately approved): `run --from DIR --live --max-usd X`, run folder
`data/batch/runs/task_skill_v1_claude-sonnet-5-5_pilot12/`, ledger run id `task_skill_match_v1_pilot12`, existing run cap +
$25 budget (all run folders). A live run sends exactly the dry-run payloads and refuses if they changed.

## Evaluation (after human review)
Candidate coverage = share of human-approved skills that were in the sent candidates (+ "missing" column);
link correctness = precision of accepted links, explicit and inferred separately; no-match agreement;
tool-explicitness and ambiguous-label errors; by sector.

## Known limitations
Extracted tasks inherit eval25 issues (merged verb rows, summary/duty duplicates; extraction F1 0.874 is agreement with
an AI-assisted reference, not independent human gold). Dry-run findings: candidate lists are saturated by same-posting
skills (median 29 / 30); generic one-word lexical hits ("database", "cloud", "build", "work"); the < 3-character rule makes
real tools such as S3 always unresolved; token estimates use chars / 3.5 and an assumed output size.


## v2 refinements (2026-11-30; v1 code archived in `data/batch/task_skill/_code_archive/task_skill_match_v1/`, v1 dry run kept read-only)
- **Payload:** per request a skill catalogue (each skill's details once) + per task `candidate_ids` and `unconfirmed_ids`
  (prompt `prompts/task_skill_match_v2.txt`; v1 prompt kept). Payload 824k → 405k chars (−51 %).
- **Ranking:** relevance = cosine(task, skill) + 0.30 overlap + 0.15 same sentence + 0.20 lexical; slots per bucket
  `proximity 8 / lexical 4 / embedding 4 / same_posting 4`, unused slots refilled by relevance; cap 20 (rest kept, not sent).
- **Generic lexical triggers:** one-word concept names in a stop list, in the Noise tree, or in ≥ 40 postings no longer
  trigger a candidate by name; the skill stays reachable via same-posting / proximity / embedding.
- **Disambiguation:** curated contextual cues (incl. S3, PC) replace "< 3 characters = ambiguous"; short names match
  lexically only by exact-case display label. An ambiguous lexical trigger without a cue in the task context is
  suppressed; an ambiguous candidate from another source is kept as `unconfirmed` (never presented as a confirmed tool).
- **Blind workbook:** adds `unconfirmed` and a `taxonomy` sheet (all 10,954 ids); reviewer additions `missing_skill_id_1..3`
  only accept valid taxonomy ids.
- **Known v2 risks:** 220 same-sentence candidates ranked out in run-on paragraphs (proximity slots 8); the
  posting-count part of the generic rule removes some domain words as triggers (litigation, DevOps, leadership).

(v1 description below.)

Code: `src/task_skill_match.py` (pure), `scripts/match_task_skills.py` (CLI), prompt `prompts/task_skill_match_v1.txt`,
tests `tests/test_task_skill_match.py`. Matches OUR extracted tasks (eval25 run, gate_v2.2) to OUR canonical skills
(`canonical_er`, 10,954 skills). Section A / O\*NET task maps are not used. No taxonomy or extraction file is changed.

## Defaults used (audit decisions, all configurable)
Hierarchy `sprint4_er_final/`; kind = majority extraction type (typed v9a); 524 held-for-review ER names keep their IDs;
candidates = same posting + proximity + alias/lexical + global bge-small top-10 (noise skills included, tree recorded);
cap 30 per task (the rest kept, `sent_to_model = false`); inferred links for concepts only, never tools;
ambiguous labels Teams, Microsoft Access, R, Go, C, Office, Zoom, Slack + any key shorter than 3 characters;
smoke postings excluded; Sonnet 5.5, effort medium.

## Rules
1. **Signals are not proof.** Same-posting presence, proximity, exact quotes, alias hits and embedding similarity only
   select candidates. The model judges each task separately; candidate ranks/scores are not sent to it.
2. **Candidate-ID restriction.** A link to an id outside that task's sent candidates is `rejected: not_a_candidate`.
3. **Zero matches allowed.** `no_match = true` with no links. `no_match` with links, or no links without `no_match`,
   is a contradiction (task status `contradictory_*`; such links go to review).
4. **Explicit vs inferred.** Explicit needs a verbatim support quote near the task (overlap / same sentence as the task
   evidence) that names the skill (or overlaps one of its posting mentions); otherwise review. Inferred concept links
   always go to review. Tools: inferred → `rejected: tool_requires_explicit`.
5. **Ambiguous labels.** Resolved only by cues in the TASK's own context (plus the quote if it is near the task), never
   by a mention elsewhere in the posting. Otherwise `unresolved` (kept for review).
6. **Nothing is dropped.** Every model link is a row (accepted / review / unresolved / rejected + reasons); every task
   gets exactly one status row (incl. `missing_in_output`, `request_failed_*`, `request_not_collected`);
   not-selected candidates stay in `candidates.jsonl`; failures stay in the run folder's `failures.jsonl`.
7. **Validation** (must be empty): complete task coverage, unique non-rejected task/skill pairs, candidate restriction,
   no unflagged contradictions.
8. **Evidence occurrences.** Every occurrence of a repeated quote is kept as a span (task and skill side).
9. **Review.** Blind candidate-coverage workbook (no model output, alphabetical, no scores) before any model-link review.

## Pilot (dry run `data/batch/task_skill/pilot12_dryrun_v1/`)
12 eval25 postings, 4 per sector (E03 E04 E13 E16 / E05 E17 E21 E23 / E14 E19 E20 E24); 187 tasks; chunks of ≤ 8
tasks → 28 requests. Live run (separately approved): `run --from DIR --live --max-usd X`, run folder
`data/batch/runs/task_skill_v1_claude-sonnet-5-5_pilot12/`, ledger run id `task_skill_match_v1_pilot12`, existing run cap +
$25 budget (all run folders). A live run sends exactly the dry-run payloads and refuses if they changed.

## Evaluation (after human review)
Candidate coverage = share of human-approved skills that were in the sent candidates (+ "missing" column);
link correctness = precision of accepted links, explicit and inferred separately; no-match agreement;
tool-explicitness and ambiguous-label errors; by sector.

## Known limitations
Extracted tasks inherit eval25 issues (merged verb rows, summary/duty duplicates; extraction F1 0.874 is agreement with
an AI-assisted reference, not independent human gold). Dry-run findings: candidate lists are saturated by same-posting
skills (median 29 / 30); generic one-word lexical hits ("database", "cloud", "build", "work"); the < 3-character rule makes
real tools such as S3 always unresolved; token estimates use chars / 3.5 and an assumed output size.
