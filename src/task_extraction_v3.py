"""Task extraction v3 (2026-12-03): codebook R1-R20 prompt, richer output, gate_v3.0, UI levels. No API calls here.

prompts/task_extraction_v3.txt = codebook R1-R20 word for word (docs/task_codebook_R1_R20.md) + invented decided examples.
v1 / v2 (src/task_extraction.py, frozen and hashed by the eval25 manifests) are imported, never changed.

Output per posting: {"no_tasks": bool, "tasks": [{task, evidence, section, responsibility, unsure, notes,
rules_applied}]}. R15 ("NONE in the first task cell") = no_tasks true + an empty task list.

gate_v3.0 = the v2 gate (gate_v2.2: location, support, qualification, compound and responsibility flags, duplicates;
nothing dropped) + three codebook checks, all review flags (a flagged kept row becomes "review", never rejected):
  r11_evidence_not_exact     R11: evidence is not an exact, character-for-character substring (case / normalized /
                             fuzzy location). Not found at all stays rejected_evidence_not_found (v2 rule).
  r11_verb_not_in_evidence   R11: the task's main verb (lemma) is not a word of its evidence (R18 noun rows excepted)
  r13_responsibility_disagrees:<computed>
                             R13 recomputed from the wording: lead = lead / supervise / manage people / direct /
                             oversee in the evidence; assist = the task's main verb is assist / help / support;
                             else perform. Flags when the model's value differs.
  r3_two_main_verbs          R3/R16: the task's main clause coordinates two task verbs ('Draft and file motions').
                             Purpose / manner / example clauses are not counted (R16).
Posting level: no_tasks_conflict when no_tasks = true but tasks were returned, or false with none.

gate_v3.1 (round 2, prompt v3.1) = gate_v3.0 with r11_verb_not_in_evidence replaced by
  verb_not_in_evidence       R5/R19: the task's first-word lemma must appear in its evidence, OR R19 applies (an R19
                             frame verb - use, utilize, work, collaborate, engage, interact, operate - is in the
                             evidence); else flag. No R18 exception: R18 rows use the posting's own phrase.
Posting-level completeness (src/task_completeness.py) is checked by the runner, not here.

UI levels (code, not prompt): assist -> "With support", perform -> "Independently", lead -> "Leads others".
Skill levels (Basic-Expert) are not assigned yet: "Pending".
"""
from __future__ import annotations

import re

import task_extraction as TE
import task_scoring_v3 as SV

PROMPT_VERSION = "task_extraction_v3"
GATE_VERSION = "gate_v3.0"
PROMPT_VERSION_3_1 = "task_extraction_v3_1"
GATE_VERSION_3_1 = "gate_v3.1"
GATES = {PROMPT_VERSION: GATE_VERSION, PROMPT_VERSION_3_1: GATE_VERSION_3_1}
R19_FRAME_VERBS = {SV.verb_lemma(w) for w in ("use", "utilize", "work", "collaborate", "engage", "interact", "operate")}
RULE_IDS = tuple(f"R{i}" for i in range(1, 21))
UI_LEVEL = {"assist": "With support", "perform": "Independently", "lead": "Leads others"}
SKILL_LEVEL_PENDING = "Pending"

_ITEM = {"task": {"type": "string"}, "evidence": {"type": "string"},
         "section": {"type": "string", "enum": list(TE.SECTIONS)},
         "responsibility": {"type": "string", "enum": list(TE.RESPONSIBILITY)},
         "unsure": {"type": "boolean"}, "notes": {"type": "string"},
         "rules_applied": {"type": "array", "items": {"type": "string", "enum": list(RULE_IDS)}}}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["no_tasks", "tasks"],
          "properties": {"no_tasks": {"type": "boolean"},
                         "tasks": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                              "required": list(_ITEM), "properties": _ITEM}}}}

LEAD_R13 = re.compile(
    r"\b(lead|leads|leading|led|supervis\w*|oversee\w*|oversaw|"
    r"direct(?:s|ed|ing)?\s+(?:the|a|an|all|our|its|their|team|teams|staff|work|activities|operations|projects?)|"
    r"manag\w*\s+(?:a\s+|the\s+|our\s+)?(?:\w+\s+)?(?:team|teams|staff|people|employees|personnel|reports|"
    r"direct reports|attorneys|paralegals|engineers|analysts|technicians|associates))\b", re.I)
ASSIST_VERBS = {SV.verb_lemma(w) for w in ("assist", "help", "support")}

ROW_COLUMNS = TE.ROW_COLUMNS + ["unsure", "notes", "rules_applied", "r13_computed", "ui_level", "skill_level",
                                "no_tasks"]


def schema_problem(answer) -> str | None:
    if not isinstance(answer, dict) or not isinstance(answer.get("tasks"), list):
        return "answer is not an object with a 'tasks' list"
    if not isinstance(answer.get("no_tasks"), bool):
        return "answer has no boolean 'no_tasks'"
    return None


def responsibility_r13(task: str, evidence: str) -> str:
    """R13 from the wording only: lead / assist / perform."""
    if LEAD_R13.search(evidence or ""):
        return "lead"
    if SV.main_verb(task) in ASSIST_VERBS:
        return "assist"
    return "perform"


def verb_in_evidence(task: str, evidence: str) -> bool:
    v = SV.main_verb(task)
    return not v or v in {SV.verb_lemma(w) for w in re.findall(r"[A-Za-z]+", evidence or "")}


def _evidence_lemmas(evidence: str) -> set[str]:
    return {SV.verb_lemma(w) for w in re.findall(r"[A-Za-z]+", evidence or "")}


def verb_not_in_evidence(task: str, evidence: str) -> bool:
    """gate_v3.1: True = flag. First-word lemma not in the evidence and no R19 frame verb in the evidence."""
    v, ev = SV.main_verb(task), _evidence_lemmas(evidence)
    return bool(v) and v not in ev and not (ev & R19_FRAME_VERBS)


def v3_flags(item: dict, loc_type: str, evidence_text: str, gate_version: str = GATE_VERSION) -> list[str]:
    flags = []
    if loc_type in ("case_insensitive", "normalized", "fuzzy"):
        flags.append("r11_evidence_not_exact")
    noun_row = "R18" in (item.get("rules_applied") or [])
    if gate_version == GATE_VERSION_3_1:
        if loc_type != "none" and verb_not_in_evidence(item["task"], evidence_text):
            flags.append("verb_not_in_evidence")
    elif loc_type != "none" and not noun_row and not verb_in_evidence(item["task"], evidence_text):
        flags.append("r11_verb_not_in_evidence")
    comp = responsibility_r13(item["task"], evidence_text or item["evidence"])
    if comp != item.get("responsibility"):
        flags.append(f"r13_responsibility_disagrees:{comp}")
    if "coordinated_verbs" in TE.compound_flags(item["task"]):
        flags.append("r3_two_main_verbs")
    return flags


def gate(posting_id: str, text: str, answer: dict, prompt_version: str = PROMPT_VERSION) -> list[dict]:
    """One row per model item (nothing dropped): the v2 gate's rows + v3 fields and flags (see module docstring).
    prompt_version picks the gate: v3 -> gate_v3.0, v3_1 -> gate_v3.1."""
    gv = GATES[prompt_version]
    items = answer.get("tasks", []) if isinstance(answer, dict) else []
    no_tasks = answer.get("no_tasks") if isinstance(answer, dict) else None
    v2 = TE.gate(posting_id, text, {"tasks": [{k: it.get(k) for k in ("task", "evidence", "section", "responsibility")}
                                               if isinstance(it, dict) else it for it in items]},
                 prompt_version=prompt_version)
    conflict = (no_tasks is True and bool(items)) or (no_tasks is False and not items)
    out = []
    for row, it in zip(v2, items):
        it = it if isinstance(it, dict) else {}
        rules = [r for r in (it.get("rules_applied") or []) if r in RULE_IDS]
        extra_ok = isinstance(it.get("unsure"), bool) and isinstance(it.get("notes"), str)
        flags = [f for f in row["flags"].split("; ") if f] if row["flags"] else []
        if row["status"] in ("accepted", "review"):
            if not extra_ok:
                row["status"] = "rejected_schema"
            else:
                flags += v3_flags({**it, "task": row["task"]}, row["evidence_match_type"], row["evidence_text"], gv)
                if conflict:
                    flags.append("no_tasks_conflict")
                row["status"] = "review" if flags else "accepted"
        comp = responsibility_r13(row["task"], row.get("evidence_text") or row.get("evidence_model") or "")
        out.append({**row, "gate_version": gv, "flags": "; ".join(dict.fromkeys(flags)),
                    "unsure": it.get("unsure"), "notes": it.get("notes", ""), "rules_applied": ";".join(rules),
                    "r13_computed": comp, "ui_level": UI_LEVEL.get(row["responsibility"], ""),
                    "skill_level": SKILL_LEVEL_PENDING, "no_tasks": no_tasks})
    return out


def posting_flags(answer: dict) -> list[str]:
    items, nt = answer.get("tasks", []), answer.get("no_tasks")
    return ["no_tasks_conflict"] if (nt is True and items) or (nt is False and not items) else []
