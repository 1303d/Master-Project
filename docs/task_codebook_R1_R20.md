# Task codebook R1-R20 (FROZEN 2026-12-02)
Used for both gold labelling and the extractor prompt. Any change =
new version (R21+ or v2), with date and reason. Never edit silently.

- R1 Task = observable work activity of THIS job: action verb + direct object (+ optional qualifier: why, how, with what).
- R2 Label ALL tasks, including summary sentences ("you will X", "responsible for X-ing").
- R3 One action verb per row ("Design and test X" = 2 rows; "Perform or assist in X" = 2 rows).
- R4 Do not split lists of objects or listed activity nouns under one verb.
- R5 Imperative, in the posting's own words; keep the posting's verb (base form); never introduce a verb the evidence lacks; keep named tools, systems, documents, conditions.
- R6 Vague verbs (handle, maintain, perform, process, work with, support, engage, liaise): keep the task, note "vague verb", unsure = y.
- R7 Not tasks: skills/tools alone, qualifications, degrees, years, traits, abilities, benefits, pay, company/program text, work conditions, workload volumes.
- R8 Past experience or ability is not a task.
- R9 Catch-alls are not tasks ("other duties as assigned").
- R10 Pure outcomes with no observable activity are not tasks.
- R11 Evidence = shortest exact text containing verb and object, character for character.
- R12 Section = where the sentence sits; a current-activity sentence inside a requirements list may be labelled, with section = requirements and unsure = y.
- R13 Responsibility from evidence wording only: lead = lead/supervise/manage people/direct/oversee; assist = main verb assist/help/support; else perform.
- R14 unsure = y for borderline rows (vague verbs, requirements-list duties, staying current/learning, broad roles).
- R15 No current activities: NONE in the first task cell.
- R16 Split only coordinated main verbs. Purpose ("to X"), manner ("by X-ing", "working with Y") and frames stay inside the same row.
- R17 Replace pronoun objects with the noun they refer to, from the same sentence.
- R18 "Responsible for the [activity noun] of X" counts as a task; use the posting's phrase if it has no verb, unsure = y.
- R19 Frame verbs (use, utilize, work with, collaborate with, engage with, interact with, operate as) + a clause naming a concrete activity: the concrete activity is the task, the frame is the qualifier. No concrete activity: keep the frame verb (R6).
- R20 Activities listed after "including" stay in the same row as the main task.
