# Notes for prompt v9a (from the blinded v8 vs v9 review, 2026-11-16)

Not applied yet. v8 and v9 stay frozen; these are inputs for a later v9a.

a. **"build dashboards".** Prompt v9 rule 4 gives `"build dashboards" -> "dashboard development"` as a skill
   example, but rules v5 G1 labels only the tools (`"Build dashboards in Tableau or Power BI"` -> `Tableau; Power BI`).
   The reviewer marked generic "dashboards" items wrong. Settle this in v9a (drop the example, or align the rules).
b. **Routine-duty words** the reviewer rejected as skills: reporting, coordination, calendaring, case file
   management, job monitoring, document preparation.
c. **Generic law phrases without a domain** were rejected: "legal requirements", "regulatory requirements".
   Only a named domain counts (e.g. a named law or practice area).
d. **"team player"** is a trait, not a skill.

## IT items marked wrong in the blinded review (2026-11-16, unblinded after the prompt decision)

| Pattern | v9 only (both runs) | v8 only (both runs) |
|---|---|---|
| Routine duty turned into a skill | "equipment setup" (Set up & maintain equipment (PCs, Thin Clients, etc.)); "job monitoring" (Monitor database jobs and scheduled processes); "vendor coordination" (Coordinate with vendor support) | — |
| Vague object / outcome, no method or tool | "clustering" (the person will work with clusters); "mitigation strategies" (develop mitigation strategies) | "clusters" (same evidence); "knowledge articles" (Knowledge Articles) |
| Label broader than the evidence | "networking" (network layer) | — |
| Trait | — | "teamwork" (good team player) |
| Unsure | "RDS KPI design" (RDS KPI design and management) | — |

e. **v9's extra IT errors are mostly routine duties** (verb + generic object: set up, monitor, coordinate). v9a: a duty
   counts only if it names a tool, method or knowledge area (rule 4); "maintain equipment", "monitor jobs" and
   "coordinate with vendors" do not.
f. **Vague objects** ("work with clusters", "develop mitigation strategies") need a named technology or method
   (e.g. "Kubernetes clusters") to count. Both prompts make this error.
g. **Do not generalize a label** beyond the evidence ("network layer" -> "networking").

## From the model comparison (step 4, 2026-11-16)

h. **Label length on Opus:** labels over 4 words are 15.3 per 100 postings on Opus 5.5 (Sonnet 4.0). Consider a
   stricter length example in v9a (short noun phrase; drop the rest of the evidence sentence).
