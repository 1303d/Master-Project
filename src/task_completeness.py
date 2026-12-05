"""Completeness gate for task extraction (2026-12-03, round 2). No API calls here.

A posting's answer is INCOMPLETE when any of these holds (thresholds fixed in the brief, not tuned):
  too_few_tasks      tasks < 0.5 x duty_sentences, and duty_sentences >= 4
  stop_reason        the response did not end with stop_reason end_turn (e.g. max_tokens)
  json_cut_off       the answer text is not complete JSON
  no_answer          the request errored / expired, so there is no answer at all

duty_sentences = every sentence in sections tagged duties or summary, plus, anywhere else, bullet lines that start
with a verb. Sections come from headings: an ALL-CAPS run ("KEY ACCOUNTABILITIES") or a short line / phrase ending
with ':' ("Responsibilities:"). A heading with no known keyword keeps the section before it (sub-headings such as
"LEGAL ADMINISTRATION" under "KEY ACCOUNTABILITIES"). Text before the first tagged heading is untagged. Most postings
here lost their line breaks, so in untagged text every sentence counts as a "bullet line" (counted if it starts
with a verb).

An incomplete posting is re-submitted ONCE (the caller does that). choose() then picks the output:
  first complete                       -> first,  status "complete"
  first incomplete, retry complete     -> retry,  status "retried_ok"
  first incomplete, retry incomplete   -> the answered attempt with more tasks (first on a tie), "needs_review"
  retry not collected yet              -> first,  status "retry_pending"
"""
from __future__ import annotations

import json
import re

import task_extraction as TE
import task_scoring_v3 as SV

RATIO = 0.5
MIN_DUTY = 4
SECTION_KEYS = [   # first match wins; checked on the heading text, lower case
    ("other", r"benefit|perks|compensation|salary|pay range|about us|about the company|who we are|equal opportunity|"
              r"eeo|why join|our culture"),
    ("preferred", r"preferred|nice to have|bonus points|desired|plus"),
    ("requirements", r"qualification|requirement|education|experience|skills|knowledge|\babilit|what you (?:bring|need|"
                     r"have)|who you are|certification|competenc"),
    ("duties", r"responsibilit|duties|accountabilit|essential function|what you(?:'ll| will) do|key tasks|"
               r"job functions|day[- ]to[- ]day|in this role|your role|the role|you will"),
    ("summary", r"summary|overview|purpose|about the (?:role|position|job)|position description|job description"),
]
# ALL-CAPS heading run: >= 2 capital words, or one capital word of >= 6 letters (keeps "SQL", "IT" out)
_CAPS = re.compile(r"(?:\b[A-Z][A-Z&/,\-']+(?:\s+[A-Z][A-Z&/,\-']+)+|\b[A-Z]{6,})(?=[A-Z][a-z]|[\s:]|$)")
_COLON = re.compile(r"(?:^|\n|(?<=[.!?a-z)]))\s*([A-Z][A-Za-z'’ /&-]{2,40}):")
_SPLIT = re.compile(r"[\n.!?;•]+|(?<=[a-z)])(?=[A-Z][a-z])")
_BULLET = re.compile(r"^\s*(?:[-*•·▪◦●]|\d+[.)])\s+")
DUTY_VERBS = {SV.verb_lemma(v) for v in TE.TASK_VERBS | set(TE._PHRASAL) | set("""interact perform ensure serve act
    answer gather handle oversee direct partner liaise utilize use attend greet assist help participate contribute
    work engage arrange distribute order follow obtain organize prioritize recommend""".split())}


def _section_of(heading: str) -> str | None:
    h = heading.lower()
    for sec, pat in SECTION_KEYS:
        if re.search(pat, h):
            return sec
    return None


def headings(text: str) -> list[tuple[int, int, str]]:
    """(start, end, section) for every heading with a known keyword or an ALL-CAPS run (section None = keep)."""
    hs = [(m.start(), m.end(), _section_of(m.group(0))) for m in _CAPS.finditer(text)]
    hs += [(m.start(1), m.end(), _section_of(m.group(1))) for m in _COLON.finditer(text)
           if _section_of(m.group(1))]
    hs.sort()
    out, last = [], -1
    for s, e, sec in hs:
        if s >= last:
            out.append((s, e, sec))
            last = e
    return out


def _starts_with_verb(s: str) -> bool:
    w = re.findall(r"[A-Za-z]+", s)
    return bool(w) and (TE._verb_base(w[0]) is not None or SV.verb_lemma(w[0]) in DUTY_VERBS)


def duty_sentences(text: str) -> dict:
    """{'n': count, 'by_section': {...}}: see the module docstring."""
    text = text or ""
    hs = headings(text)
    cuts = [(0, 0, None)] + hs
    by, n = {}, 0
    cur = "untagged"
    for i, (s, e, sec) in enumerate(cuts):
        cur = sec or cur
        body = text[e:cuts[i + 1][0] if i + 1 < len(cuts) else len(text)]
        for line in body.split("\n"):
            bullet = bool(_BULLET.match(line)) or cur == "untagged"
            for sent in _SPLIT.split(_BULLET.sub("", line)):
                if len(re.findall(r"[A-Za-z]+", sent)) < 3:
                    continue
                if cur in ("duties", "summary") or (bullet and _starts_with_verb(sent)):
                    n += 1
                    by[cur] = by.get(cur, 0) + 1
    return {"n": n, "by_section": by}


def json_complete(raw: str) -> bool:
    try:
        json.loads(raw)
        return True
    except (json.JSONDecodeError, TypeError):
        return False


def incomplete_reasons(n_tasks: int | None, n_duty: int, stop_reason: str | None, json_ok: bool) -> list[str]:
    """[] = complete. n_tasks None = no answer (errored / expired request)."""
    if n_tasks is None and stop_reason is None:
        return ["no_answer"]
    r = []
    if stop_reason != "end_turn":
        r.append(f"stop_reason:{stop_reason}")
    if not json_ok:
        r.append("json_cut_off")
    if n_duty >= MIN_DUTY and (n_tasks or 0) < RATIO * n_duty:
        r.append("too_few_tasks")
    return r


def attempt_state(cached: dict | None, failures: list[dict], custom_id: str, n_duty: int) -> dict | None:
    """State of one attempt from the batch runner's cache entry or its failures (latest one). None = not answered
    yet (still running or never sent)."""
    if cached is not None:
        n = len(cached["output"].get("tasks", []))
        return {"answered": True, "n_tasks": n, "stop_reason": "end_turn", "json_ok": True,
                "reasons": incomplete_reasons(n, n_duty, "end_turn", True), "output": cached["output"]}
    fs = [f for f in failures if f.get("custom_id") == custom_id]
    if not fs:
        return None
    f = fs[-1]
    if f.get("result_type") != "succeeded":
        return {"answered": False, "n_tasks": None, "stop_reason": None, "json_ok": False,
                "reasons": ["no_answer"], "output": None}
    ok = json_complete(f.get("raw", ""))
    out = json.loads(f["raw"]) if ok else None
    n = len(out.get("tasks", [])) if isinstance(out, dict) and isinstance(out.get("tasks"), list) else 0
    return {"answered": True, "n_tasks": n, "stop_reason": f.get("stop_reason"), "json_ok": ok,
            "reasons": incomplete_reasons(n, n_duty, f.get("stop_reason"), ok), "output": out}


def choose(first: dict | None, retry: dict | None) -> tuple[str | None, str]:
    """(attempt to use: 'first' / 'retry' / None, posting completeness status)."""
    if first is None:
        return None, "not_collected"
    if not first["reasons"]:
        return "first", "complete"
    if retry is None:
        return "first", "retry_pending"
    if not retry["reasons"]:
        return "retry", "retried_ok"
    usable = [(a, s) for a, s in (("first", first), ("retry", retry)) if s.get("output") is not None]
    if not usable:
        return None, "needs_review"
    return max(usable, key=lambda x: (x[1]["n_tasks"] or 0, x[0] == "first"))[0], "needs_review"
