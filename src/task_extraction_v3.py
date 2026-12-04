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

UI levels (code, not prompt): assist -> "With support", perform -> "Independently", lead -> "Leads others".
Skill levels (Basic-Expert) are not assigned yet: "Pending".
"""
from __future__ import annotations

import re

import task_extraction as TE
import task_scoring_v3 as SV

PROMPT_VERSION = "task_extraction_v3"
GATE_VERSION = "gate_v3.0"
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


def v3_flags(item: dict, loc_type: str, evidence_text: str) -> list[str]:
    flags = []
    if loc_type in ("case_insensitive", "normalized", "fuzzy"):
        flags.append("r11_evidence_not_exact")
    noun_row = "R18" in (item.get("rules_applied") or [])
    if loc_type != "none" and not noun_row and not verb_in_evidence(item["task"], evidence_text):
        flags.append("r11_verb_not_in_evidence")
    comp = responsibility_r13(item["task"], evidence_text or item["evidence"])
    if comp != item.get("responsibility"):
        flags.append(f"r13_responsibility_disagrees:{comp}")
    if "coordinated_verbs" in TE.compound_flags(item["task"]):
        flags.append("r3_two_main_verbs")
    return flags


def gate(posting_id: str, text: str, answer: dict) -> list[dict]:
    """One row per model item (nothing dropped): the v2 gate's rows + v3 fields and flags (see module docstring)."""
    items = answer.get("tasks", []) if isinstance(answer, dict) else []
    no_tasks = answer.get("no_tasks") if isinstance(answer, dict) else None
    v2 = TE.gate(posting_id, text, {"tasks": [{k: it.get(k) for k in ("task", "evidence", "section", "responsibility")}
                                               if isinstance(it, dict) else it for it in items]},
                 prompt_version=PROMPT_VERSION)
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
                flags += v3_flags({**it, "task": row["task"]}, row["evidence_match_type"], row["evidence_text"])
                if conflict:
                    flags.append("no_tasks_conflict")
                row["status"] = "review" if flags else "accepted"
        comp = responsibility_r13(row["task"], row.get("evidence_text") or row.get("evidence_model") or "")
        out.append({**row, "gate_version": GATE_VERSION, "flags": "; ".join(dict.fromkeys(flags)),
                    "unsure": it.get("unsure"), "notes": it.get("notes", ""), "rules_applied": ";".join(rules),
                    "r13_computed": comp, "ui_level": UI_LEVEL.get(row["responsibility"], ""),
                    "skill_level": SKILL_LEVEL_PENDING, "no_tasks": no_tasks})
    return out


def posting_flags(answer: dict) -> list[str]:
    items, nt = answer.get("tasks", []), answer.get("no_tasks")
    return ["no_tasks_conflict"] if (nt is True and items) or (nt is False and not items) else []
