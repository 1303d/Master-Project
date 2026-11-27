"""Task extraction from our postings: output schema, evidence location and deterministic gates (no API calls).

Ideas adapted (re-implemented, no code copied; the reference repository has no licence) from Section A's framework,
https://github.com/seanr995/IE-7945-Project: atomic observable tasks with verbatim evidence, evidence location tiers,
a support-overlap gate, rejected rows kept with a status. Driver: scripts/extract_tasks.py.

Every model item becomes one row; nothing is dropped. Offsets index the posting `description` exactly as stored in
data/batch/batch3s_2000.csv (the masked text the model saw).

IDs: task_statement_id = "<posting_id>:task:<n>" (n = 1-based item position in the model answer). A task category
id (clustering / O*NET, later) is a different column and is never derived from the statement id.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

PROMPT_VERSION = "task_extraction_v1"
SECTIONS = ("duties", "requirements", "preferred", "summary", "other")

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["tasks"],
    "properties": {"tasks": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["task", "evidence", "section"],
        "properties": {"task": {"type": "string"}, "evidence": {"type": "string"},
                       "section": {"type": "string", "enum": list(SECTIONS)}}}}}}

FUZZY_MIN = 0.90          # best line / sentence similarity for a fuzzy location (review, never accepted silently)
SUPPORT_REJECT = 0.34     # share of the task's content words found in its evidence
SUPPORT_FLAG = 0.60
MAX_TASK_WORDS = 14

# task text that reads like a requirement or trait, not an activity (flagged for review, not rejected)
QUALIFICATION_START = re.compile(
    r"^(experience|knowledge|understanding|familiarity|proficiency|ability|able|strong|excellent|proven|"
    r"demonstrated|solid|bachelor|master|degree|\d+\+? years?|years?|certification|certified|license|licensed|"
    r"must|should|willing(ness)?|passion|passionate)\b", re.I)

STOP = set("""a an the and or of to for in on with by at from as is are be been this that these those our your their its
it we you they will would can could should may must including include such other all any each within across into via
using use used per etc as well both new any all""".split())

_Q = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-",
                    " ": " ", "•": " "})


# ---------------------------------------------------------------- text helpers
def normalize_with_map(s: str) -> tuple[str, list[int]]:
    """NFKC + straight quotes/dashes + case-fold + collapsed whitespace, with a map norm index -> original index."""
    out, idx, prev_space = [], [], True
    for i, ch in enumerate(s):
        for c in unicodedata.normalize("NFKC", ch).translate(_Q).casefold():
            if c.isspace():
                if prev_space:
                    continue
                c, prev_space = " ", True
            else:
                prev_space = False
            out.append(c)
            idx.append(i)
    while out and out[-1] == " ":
        out.pop()
        idx.pop()
    return "".join(out), idx


def norm(s: str) -> str:
    return normalize_with_map(s)[0]


def stem(w: str) -> str:
    """Very light suffix stripping so 'provisioning' ~ 'provision', 'development' ~ 'develop'."""
    w = w.lower()
    for suf in ("ations", "ation", "ments", "ment", "ings", "ing", "ies", "ied", "es", "ed", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)] + ("y" if suf in ("ies", "ied") else "")
    return w


def content_stems(s: str) -> set[str]:
    return {stem(w) for w in re.findall(r"[a-z0-9+#]+", norm(s)) if w not in STOP and len(w) > 1}


def support_overlap(task: str, evidence: str) -> float:
    t = content_stems(task)
    if not t:
        return 0.0
    e = content_stems(evidence)
    return round(sum(1 for w in t if w in e or any(x.startswith(w) or w.startswith(x) for x in e if len(x) >= 4
                                                     and len(w) >= 4)) / len(t), 3)


# ---------------------------------------------------------------- evidence location
def locate_evidence(text: str, evidence: str) -> dict:
    """Find evidence in text. match_type: exact | case_insensitive | normalized | fuzzy | none.

    start/end are offsets into `text` (end exclusive) of the first occurrence; n_occurrences > 1 means the location
    is ambiguous (all starts in `all_starts`). Fuzzy: best line/sentence with ratio >= FUZZY_MIN (its offsets).
    """
    ev = evidence.strip()
    res = {"match_type": "none", "start": -1, "end": -1, "n_occurrences": 0, "all_starts": [], "fuzzy_ratio": None,
           "located_text": ""}
    if not ev:
        return res
    starts = [m.start() for m in re.finditer(re.escape(ev), text)]
    if starts:
        return {**res, "match_type": "exact", "start": starts[0], "end": starts[0] + len(ev),
                "n_occurrences": len(starts), "all_starts": starts, "located_text": ev}
    low_t, low_e = text.lower(), ev.lower()
    if len(low_t) == len(text):  # lower() kept offsets aligned
        starts = [m.start() for m in re.finditer(re.escape(low_e), low_t)]
        if starts:
            s = starts[0]
            return {**res, "match_type": "case_insensitive", "start": s, "end": s + len(ev),
                    "n_occurrences": len(starts), "all_starts": starts, "located_text": text[s:s + len(ev)]}
    nt, mp = normalize_with_map(text)
    ne = norm(ev)
    starts = [m.start() for m in re.finditer(re.escape(ne), nt)] if ne else []
    if starts:
        conv = lambda k: (mp[k], mp[k + len(ne) - 1] + 1)
        s, e = conv(starts[0])
        return {**res, "match_type": "normalized", "start": s, "end": e, "n_occurrences": len(starts),
                "all_starts": [conv(k)[0] for k in starts], "located_text": text[s:e]}
    best, where = 0.0, None
    for m in re.finditer(r"[^\n.!?;]+[.!?;]?", text):
        seg = m.group().strip()
        if not seg:
            continue
        r = difflib.SequenceMatcher(None, ne, norm(seg)).ratio()
        if r > best:
            best, where = r, (m.start() + m.group().find(seg), m.start() + m.group().find(seg) + len(seg))
    if where and best >= FUZZY_MIN:
        return {**res, "match_type": "fuzzy", "start": where[0], "end": where[1], "n_occurrences": 1,
                "all_starts": [where[0]], "fuzzy_ratio": round(best, 3), "located_text": text[where[0]:where[1]]}
    return {**res, "fuzzy_ratio": round(best, 3) if where else None}


# ---------------------------------------------------------------- answer validation
def schema_problem(answer) -> str | None:
    """None if the answer has the required shape, else a short reason (item-level problems are handled per item)."""
    if not isinstance(answer, dict) or not isinstance(answer.get("tasks"), list):
        return "answer is not an object with a 'tasks' list"
    return None


def gate(posting_id: str, text: str, answer: dict) -> list[dict]:
    """One row per model item, with location, support, flags and status. Statuses (first rule that applies):

    rejected_schema               item is not {task, evidence, section} strings / unknown section
    rejected_evidence_not_found   evidence not exact / case-insensitive / normalized / fuzzy in the posting
    rejected_unsupported          < SUPPORT_REJECT of the task's content words are in its evidence
    rejected_duplicate            same normalized task text earlier in this posting's answer
    review                        fuzzy location, weak support, ambiguous location, qualification-like,
                                  possibly compound or long
    accepted                      none of the above
    """
    rows, seen = [], set()
    for n, it in enumerate(answer.get("tasks", []), 1):
        base = {"task_statement_id": f"{posting_id}:task:{n}", "posting_id": posting_id, "item_index": n,
                "task_category_id": "", "prompt_version": PROMPT_VERSION}
        ok = isinstance(it, dict) and all(isinstance(it.get(k), str) for k in ("task", "evidence", "section"))
        if not ok or it["section"] not in SECTIONS or not it["task"].strip():
            rows.append({**base, "task": str(it.get("task", "")) if isinstance(it, dict) else str(it),
                         "evidence_model": str(it.get("evidence", "")) if isinstance(it, dict) else "",
                         "section": str(it.get("section", "")) if isinstance(it, dict) else "",
                         "status": "rejected_schema", "flags": "", **_empty_loc()})
            continue
        task, ev = it["task"].strip(), it["evidence"]
        loc = locate_evidence(text, ev)
        sup = support_overlap(task, loc["located_text"] or ev)
        key = norm(task).rstrip(" .;:,")
        flags = []
        if loc["match_type"] == "fuzzy":
            flags.append("fuzzy_location")
        if loc["n_occurrences"] > 1:
            flags.append("ambiguous_location")
        if sup < SUPPORT_FLAG:
            flags.append("weak_support")
        if QUALIFICATION_START.match(task):
            flags.append("reads_like_qualification")
        if re.search(r"\b(and|or)\b|,|/", task) and len(task.split()) > 3:
            flags.append("possibly_compound")
        if len(task.split()) > MAX_TASK_WORDS:
            flags.append("long_task_text")
        if loc["match_type"] == "none":
            status = "rejected_evidence_not_found"
        elif sup < SUPPORT_REJECT:
            status = "rejected_unsupported"
        elif key in seen:
            status = "rejected_duplicate"
        else:
            status = "review" if flags else "accepted"
        if status != "rejected_evidence_not_found":
            seen.add(key)
        rows.append({**base, "task": task, "evidence_model": ev, "section": it["section"], "status": status,
                     "flags": "; ".join(flags), "support_overlap": sup,
                     "evidence_match_type": loc["match_type"], "evidence_start": loc["start"],
                     "evidence_end": loc["end"], "evidence_text": loc["located_text"],
                     "n_occurrences": loc["n_occurrences"], "all_starts": ";".join(map(str, loc["all_starts"])),
                     "fuzzy_ratio": loc["fuzzy_ratio"]})
    return rows


def _empty_loc():
    return {"support_overlap": None, "evidence_match_type": "", "evidence_start": -1, "evidence_end": -1,
            "evidence_text": "", "n_occurrences": 0, "all_starts": "", "fuzzy_ratio": None}


ROW_COLUMNS = ["task_statement_id", "posting_id", "item_index", "task", "section", "status", "flags",
               "evidence_model", "evidence_text", "evidence_match_type", "evidence_start", "evidence_end",
               "n_occurrences", "all_starts", "fuzzy_ratio", "support_overlap", "task_category_id", "prompt_version"]
