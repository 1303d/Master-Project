"""Skill hints: a one-line description per skill, from config/skill_glossary.yaml (pure lookup; no LLM).

Source order: (a) the ESCO description, shortened to one line by hand (source "esco"); (b) the reviewed glossary
(source "glossary"); (c) no entry -> no hint (both fields null). The file is read once per process.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

GLOSSARY = Path(__file__).resolve().parents[1] / "config" / "skill_glossary.yaml"
MAX_WORDS = 15


@lru_cache(maxsize=1)
def entries(path: str = str(GLOSSARY)) -> dict:
    p = Path(path)
    if not p.exists():
        return {}
    return {e["id"]: e for e in (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("skills", [])}


def short_text(e: dict) -> str:
    """The hint as shown: 'name (expansion): line' when there is an expansion, else the line."""
    line = e["short_description"]
    if e.get("expansion"):
        return f"{e.get('display_name') or e['name']} ({e['expansion']}): {line}"
    return line


def hint(skill_id: str) -> dict:
    e = entries().get(skill_id)
    if not e or not e.get("short_description"):
        return {"short_description": None, "description_source": None}
    return {"short_description": short_text(e), "description_source": e["source"]}


def full_description(skill_id: str) -> str | None:
    """For the Details panel: the full ESCO description, else the glossary hint."""
    e = entries().get(skill_id)
    if not e or not e.get("short_description"):
        return None
    return e.get("description") or short_text(e)
