"""Stage c: canonical form of a task = main verb lemma + object (2026-12-03).

verb   = lemma of the task's first verb, with scorer v3's lemmatiser (task_scoring_v3.main_verb: first word, skipping a
         leading 'to' / 'also' / 'then' and -ly adverbs).
object = the text after that verb, cut at the first qualifier marker (to, by, for, using, with, including,
         in order to, or a comma), lowercased, determiners removed, punctuation and extra spaces dropped.
canonical_key = "verb|object". Deterministic: the same task always gives the same key.
"""
from __future__ import annotations

import re

import task_scoring_v3 as SV

QUALIFIER = re.compile(r"\b(?:in order to|to|by|for|using|with|including)\b|,", re.I)
DETERMINERS = {"a", "an", "the", "this", "that", "these", "those", "all", "any", "each", "every", "our", "their",
               "its", "your", "his", "her", "some", "such"}
_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def split_verb(task: str) -> tuple[str, str]:
    """(verb lemma, the raw text after the verb word); ("", task) when no verb word is found."""
    for m in _WORD.finditer(task or ""):
        v = SV.main_verb(m.group())
        if v:
            return v, task[m.end():]
    return "", task or ""


def object_phrase(rest: str) -> str:
    cut = QUALIFIER.search(rest)
    head = rest[:cut.start()] if cut else rest
    words = re.findall(r"[a-z0-9][a-z0-9+#./&'\-]*", head.lower())
    return " ".join(w.strip(".'") for w in words if w not in DETERMINERS and w.strip(".'"))


def canonical(task: str) -> dict:
    verb, rest = split_verb(task)
    obj = object_phrase(rest)
    return {"verb": verb, "object": obj, "canonical_key": f"{verb}|{obj}"}
