"""Reason text for role-page task groups, suggested skills and draft items (API v1.1.0; wording v1.1.1;
empty Needed section v1.1.2; title not covered v1.2.0).
The screen shows the section heading, so the sentences carry no section-name prefix. Task group names are in
typographic quotes.

Deterministic: fixed templates, filled only with names (role group, task group). No LLM, no numbers, no percentages:
counts and shares stay in their own fields (guide section 6). tests/test_reasons_standards.py scans these templates.
"""
from __future__ import annotations

TEMPLATES = {
    "task_common": "A common task group in {role} job postings.",
    "task_seen": "A task group seen in {role} job postings.",
    "needed_for_tasks": "Linked to your task group {groups}.",
    "needed_for_tasks_many": "Linked to your task groups {groups}.",
    "common_for_role": "Often asked for in {role} job postings.",
    "company_standard": "Your company asks for this skill in every requisition.",
    "added_by_user": "Added by you.",
    "needed_empty": "No skill stands out for this task group specifically. "
                    "The skills under “Also common for this role” cover it.",
    "title_not_covered": "This title isn't covered yet. Choose the closest role from the full list.",
}


def _name(x: str) -> str:
    return f"“{x.strip().rstrip('.')}”"


def names_list(names: list[str]) -> str:
    q = [_name(n) for n in names]
    return q[0] if len(q) == 1 else ", ".join(q[:-1]) + " and " + q[-1]


def task_group(role: str, common: bool) -> str:
    return TEMPLATES["task_common" if common else "task_seen"].format(role=role)


def needed(groups: list[str]) -> str:
    """groups: names of the chosen task groups the skill is linked to, in a fixed order."""
    key = "needed_for_tasks" if len(groups) == 1 else "needed_for_tasks_many"
    return TEMPLATES[key].format(groups=names_list(groups))


def common(role: str) -> str:
    return TEMPLATES["common_for_role"].format(role=role)


def company_standard() -> str:
    return TEMPLATES["company_standard"]


def added_by_user() -> str:
    return TEMPLATES["added_by_user"]


def needed_empty() -> str:
    """A chosen task group with no skill in "Needed for your tasks" (v1.1.2)."""
    return TEMPLATES["needed_empty"]


def title_not_covered() -> str:
    """POST /roles/match when the title is below the scope cut-off (v1.2.0)."""
    return TEMPLATES["title_not_covered"]
