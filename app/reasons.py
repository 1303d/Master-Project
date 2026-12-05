"""Reason text for role-page task groups, suggested skills and draft items (API v1.1.0).

Deterministic: fixed templates, filled only with names (role group, task group). No LLM, no numbers, no percentages:
counts and shares stay in their own fields (guide section 6). tests/test_reasons.py scans these templates.
"""
from __future__ import annotations

TEMPLATES = {
    "task_common": "A common task group in {role} job postings.",
    "task_seen": "A task group seen in {role} job postings.",
    "needed_for_tasks": "Needed for your tasks: linked to {groups}.",
    "common_for_role": "Also common for this role: often asked for in {role} job postings.",
    "company_standard": "Company standard: your company asks for this skill in every requisition.",
    "added_by_user": "Added by you.",
}


def _name(x: str) -> str:
    return f'"{x.strip().rstrip(".")}"'


def names_list(names: list[str]) -> str:
    q = [_name(n) for n in names]
    return q[0] if len(q) == 1 else ", ".join(q[:-1]) + " and " + q[-1]


def task_group(role: str, common: bool) -> str:
    return TEMPLATES["task_common" if common else "task_seen"].format(role=role)


def needed(groups: list[str]) -> str:
    """groups: names of the chosen task groups the skill is linked to, in a fixed order."""
    return TEMPLATES["needed_for_tasks"].format(groups=names_list(groups))


def common(role: str) -> str:
    return TEMPLATES["common_for_role"].format(role=role)


def company_standard() -> str:
    return TEMPLATES["company_standard"]


def added_by_user() -> str:
    return TEMPLATES["added_by_user"]
