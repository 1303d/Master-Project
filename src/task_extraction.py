"""Task extraction from our postings: output schema, evidence location and deterministic gates (no API calls).

Ideas adapted (re-implemented, no code copied; the reference repository has no licence) from Section A's framework,
https://github.com/seanr995/IE-7945-Project: atomic observable tasks with verbatim evidence, evidence location tiers,
a support-overlap gate, rejected rows kept with a status. Driver: scripts/extract_tasks.py.
v1 (prompts/task_extraction_v1.txt, SCHEMA_V1) is kept unchanged; v2 adds `responsibility` and review-only checks.

Every model item becomes one row; nothing is dropped. Offsets index the posting `description` exactly as stored in
data/batch/batch3s_2000.csv (the masked text the model saw).

IDs: task_statement_id = "<posting_id>:task:<n>" (n = 1-based item position in the model answer). A task category
id (clustering / O*NET, later) is a different column and is never derived from the statement id.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

PROMPT_VERSION_V1 = "task_extraction_v1"   # prompts/task_extraction_v1.txt, kept unchanged
PROMPT_VERSION = "task_extraction_v2"      # current: prompts/task_extraction_v2.txt
SECTIONS = ("duties", "requirements", "preferred", "summary", "other")
RESPONSIBILITY = ("perform", "assist", "lead")

SCHEMA_V1 = {
    "type": "object", "additionalProperties": False, "required": ["tasks"],
    "properties": {"tasks": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["task", "evidence", "section"],
        "properties": {"task": {"type": "string"}, "evidence": {"type": "string"},
                       "section": {"type": "string", "enum": list(SECTIONS)}}}}}}
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["tasks"],
    "properties": {"tasks": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["task", "evidence", "section", "responsibility"],
        "properties": {"task": {"type": "string"}, "evidence": {"type": "string"},
                       "section": {"type": "string", "enum": list(SECTIONS)},
                       "responsibility": {"type": "string", "enum": list(RESPONSIBILITY)}}}}}}

# statuses written by the current gate, and older ones that may appear in saved outputs (readers must accept both)
STATUSES = ("accepted", "review", "rejected_schema", "rejected_evidence_not_found", "rejected_duplicate")
LEGACY_STATUSES = ("rejected_unsupported",)   # v1 gate: support < 0.34 was rejected; v2 sends it to review
ALL_STATUSES = STATUSES + LEGACY_STATUSES

FUZZY_MIN = 0.90          # best line / sentence similarity for a fuzzy location (review, never accepted silently)
SUPPORT_LOW = 0.34        # share of the task's content words found in its evidence: below = low_support (review)
SUPPORT_REJECT = SUPPORT_LOW  # old name, kept for compatibility
SUPPORT_FLAG = 0.60
MAX_TASK_WORDS = 20       # v2 allows longer tasks when needed; longer ones are flagged for review
GATE_VERSION = "gate_v2.2"  # post-processing rules (gate_v2.0: first v2 gate, no column; gate_v2.1: first version
                            # of the qualification / compound / assist rules, two boundary bugs, kept as a snapshot)

# PROVISIONAL windows (heuristics, to be checked against the gold labels; review flags only, never rejection)
QUAL_WINDOW = 80          # chars of the same sentence before/after the evidence searched for qualification cues
ASSIST_WINDOW = 4         # words before the task verb (same sentence) searched for an assist/help/support verb

# responsibility review heuristics (flags only, never a rejection; evidence text only, never the job title)
ASSIST_RE = re.compile(r"\b(assist\w*|help\w*|support\w*)\b", re.I)
ASSIST_STRONG_RE = re.compile(r"\b(assist\w*|help\w*)\b", re.I)   # "support" is often the work itself (IT support)
LEAD_RE = re.compile(r"\b(lead\w*|led|supervis\w*|manag\w*|direct\w*|oversee\w*|oversaw|oversight|mentor\w*|"
                     r"coach\w*|head\w*|train\w*|coordinat\w*|own\w*)\b", re.I)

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


# ---------------------------------------------------------------- gate_v2.1 heuristics (review flags only)
_BOUNDARY = re.compile(r"[\n.!?;•]|\s-\s|\*\*")

QUAL_CUE = re.compile(
    r"\b(ability to|able to|experience (in|with|using)|experienced (in|with)|expertise (in|with)|"
    r"proficien(cy|t) (in|with)|comfort(able)? (with|in)|familiar(ity)? with|knowledge of|understanding of|"
    r"skilled (in|at)|track record (of|in)|\d+\+? years?|willing(ness)? to|must have)\b", re.I)
QUAL_TRAIL = re.compile(r"\b(is|are) (key|essential|a plus|required|preferred|desired)\b|"
                        r"\bwould be (beneficial|a plus)\b", re.I)


def sentence_span(text: str, start: int, end: int) -> tuple[int, int]:
    """Start/end of the sentence (or line / bullet) holding text[start:end]."""
    a = max((m.end() for m in _BOUNDARY.finditer(text, 0, start)), default=0)
    m = _BOUNDARY.search(text, max(start, end - 1))  # evidence ending in '.' closes its own sentence (gate_v2.1 bug)
    return a, (m.start() if m else len(text))


def qualification_evidence(text: str, start: int, end: int, evidence: str) -> bool:
    """True if the evidence, or the same sentence within QUAL_WINDOW chars before / after it, states a qualification
    (ability / experience / proficiency ... or '... are key / is a plus'). Independent of the task wording."""
    if QUAL_CUE.search(evidence) or QUAL_TRAIL.search(evidence):
        return True
    if start < 0:
        return False
    a, b = sentence_span(text, start, end)
    before, after = text[max(a, start - QUAL_WINDOW):start], text[end:min(b, end + QUAL_WINDOW)]
    return bool(QUAL_CUE.search(before) or QUAL_TRAIL.search(after))


TASK_VERBS = set("""design develop implement manage maintain deploy monitor configure install upgrade troubleshoot resolve
present review analyze analyse build test document provide create support train draft file prepare research optimize
identify tune automate collaborate communicate lead coordinate negotiate write update track report define establish
conduct propose evaluate assess plan schedule respond investigate migrate integrate administer audit patch rotate
reset repair inspect calculate reconcile approve process submit compile edit translate teach mentor supervise hire
interview recruit onboard order purchase invoice bill code program debug refactor deliver validate verify ensure
operate run execute clean label package ship sell market""".split())
_PHRASAL = {"work": ("on", "with"), "participate": ("in",), "engage": ("with", "in"), "stay": ("up",),
            "partner": ("with",), "contribute": ("to",), "assist": ("with", "in"), "help": ("with",)}
_CLAUSE = re.compile(r"\s(?:to(?=\s+(\w+))|that|which|so that|in order to|such as|including|e\.g\.|ensuring)\s",
                     re.I)
_PREP = re.compile(r"\b(for|to|using|with|on|in|across|into|through|by|via|within|of|from|at|that|which)\b", re.I)
_COORD_NEXT = re.compile(r"(?:\band\b|\bor\b|,|&)\s+(?:then\s+|also\s+)?([A-Za-z]+)", re.I)
_ACT_NOUN = re.compile(r"^\w+(ing|tion|tions|sis|ment|ments)$|^(modeling|modelling|engineering|training|"
                       r"documentation|reporting|testing|analysis|understanding)$", re.I)
_ADJ = re.compile(r"^[\w-]*(-\w+|able|ible|al|ive|ic|ful|ent|ant)$", re.I)


def _verb_base(w: str) -> str | None:
    """Base form if w is a task verb or its -ing form (patching -> patch, rotating -> rotate, planning -> plan)."""
    w = w.lower()
    if w in TASK_VERBS:
        return w
    if w.endswith("ing") and len(w) > 5:
        s = w[:-3]
        for c in (s, s + "e", s[:-1] if len(s) > 2 and s[-1] == s[-2] else None):
            if c and c in TASK_VERBS:
                return c
    return None


def split_task_clauses(task: str) -> tuple[str, list[str]]:
    """(main clause, [subordinate parts]). Subordinate parts = bracket contents and everything after a purpose /
    relative / example marker. They are KEPT and scanned separately, not ignored. 'a/b' terms are one token."""
    x = re.sub(r"(\S+)/(\S+)", lambda m: m.group(0).replace("/", "_"), task)
    brackets = re.findall(r"\(([^)]*)\)", x)
    x = re.sub(r"\([^)]*\)", " ", x)
    m = None
    for c in _CLAUSE.finditer(x):
        if c.group(0).strip().lower() == "to" and not _verb_base(c.group(1) or ""):
            continue                                 # 'to development teams' = recipient, not a purpose clause
        m = c
        break
    main, rest = (x[:m.start()], [x[m.end():]]) if m else (x, [])
    return re.sub(r"\s+", " ", main).strip(), brackets + rest


def compound_flags(task: str) -> list[str]:
    """Review flags for tasks that may hold more than one activity (never rejects, never rewrites):
      coordinated_verbs       main clause coordinates task verbs ('Draft and file motions')
      coordinated_activities  >= 2 coordinated activity nouns in the object ('training and documentation')
      coordinated_objects     >= 2 coordinated objects ('Prepare budgets and forecasts')
      activity_in_clause      a bracket holds a task verb, or a purpose / relative / example clause coordinates
                              task verbs ('... to automate delivery and document release steps')"""
    main, subs = split_task_clauses(task)
    flags, w = [], main.split()
    rest = " ".join(w[1:])
    if len(w) > 1 and w[1].lower() in _PHRASAL.get(w[0].lower(), ()):
        rest = " ".join(w[2:])
    if any(_verb_base(v) for v in _COORD_NEXT.findall(rest)):
        flags.append("coordinated_verbs")
    head = _PREP.split(rest)[0]
    items = [i.strip() for i in re.split(r",|\band\b|\bor\b|&", head) if i.strip()]
    if len([i for i in items if _ACT_NOUN.match(i.split()[-1])]) >= 2:
        flags.append("coordinated_activities")
    elif len(items) >= 2 and not all(len(i.split()) == 1 and _ADJ.match(i) for i in items[:-1]):
        flags.append("coordinated_objects")
    m_br = re.findall(r"\(([^)]*)\)", re.sub(r"(\S+)/(\S+)", lambda m: m.group(0).replace("/", "_"), task))
    for sub in subs:
        in_bracket = sub in m_br
        if (in_bracket and any(_verb_base(t) for t in re.findall(r"[A-Za-z]+", sub))) or \
                any(_verb_base(v) for v in _COORD_NEXT.findall(sub)):
            flags.append("activity_in_clause")
            break
    return flags


_ASSIST_NOUN_BEFORE = {"provide", "provides", "providing", "offer", "offers", "give", "deliver", "for", "technical",
                       "customer", "production", "user", "it", "desktop", "tier", "of"}
_ASSIST_NOUN_AFTER = {"desk", "team", "teams", "staff", "ticket", "tickets", "engineer", "engineers", "analyst",
                      "specialist", "role", "services", "function"}
AMBIGUOUS_ROLE = re.compile(r"\b(participat\w*|contribut\w*|involved|be part of|take part)\b", re.I)


def _assist_verb_near(tokens: list[str]) -> bool:
    for i, tok in enumerate(tokens):
        if ASSIST_RE.fullmatch(tok):
            prev = tokens[i - 1].lower() if i else ""
            nxt = tokens[i + 1].lower() if i + 1 < len(tokens) else ""
            if prev not in _ASSIST_NOUN_BEFORE and nxt not in _ASSIST_NOUN_AFTER:
                return True                         # used as a verb ('help maintain', 'assist the team in')
    return False


def assist_wording_dropped(task: str, evidence: str, text: str | None = None, start: int = -1,
                           end: int = -1) -> bool:
    """The task drops an assist/help/support VERB that governs its activity. Looks up to ASSIST_WINDOW words before
    the task verb in the same sentence (also before the evidence, which may have left 'help' out). If the task verb
    is not found (paraphrase), falls back to: any assist verb in the evidence."""
    if ASSIST_RE.search(task):
        return False
    if text is None or start < 0:
        text, start, end = evidence, 0, len(evidence)
    a, _ = sentence_span(text, start, end)
    ctx = text[a:end]
    v = task.split()[0].lower() if task.split() else ""
    stem = v[:5] if len(v) > 5 else v[:4]
    hit = None
    for m in re.finditer(r"[A-Za-z]+", ctx):
        if stem and m.group().lower().startswith(stem) and a + m.start() >= start - 60:
            hit = m
            break
    if hit is None:
        return _assist_verb_near(re.findall(r"[A-Za-z]+", evidence))
    before = re.findall(r"[A-Za-z]+", ctx[:hit.start()])[-ASSIST_WINDOW:]
    return _assist_verb_near(before)


def _words_before_task_verb(task, evidence, text, start, end, pattern) -> bool:
    """pattern found among the ASSIST_WINDOW words before the task verb (same sentence), not anywhere in the evidence
    (gate_v2.1 searched the whole evidence and flagged sibling clauses)."""
    if text is None or start < 0:
        text, start, end = evidence, 0, len(evidence)
    a, _ = sentence_span(text, start, end)
    ctx = text[a:end]
    v = task.split()[0].lower() if task.split() else ""
    stem = v[:5] if len(v) > 5 else v[:4]
    for m in re.finditer(r"[A-Za-z]+", ctx):
        if stem and m.group().lower().startswith(stem) and a + m.start() >= start - 60:
            before = " ".join(re.findall(r"[A-Za-z]+", ctx[:m.start()])[-ASSIST_WINDOW:])
            return bool(pattern.search(before))
    return False


def responsibility_flags(task: str, evidence: str, responsibility: str, text: str | None = None, start: int = -1,
                         end: int = -1) -> list[str]:
    """Review heuristics for the worker's level of responsibility. They only flag, never reject or rewrite, and look
    at the task, the evidence and its sentence only (never the job title)."""
    flags = []
    if assist_wording_dropped(task, evidence, text, start, end):
        flags.append("assist_wording_dropped")          # an assist/help verb governs the activity, task drops it
    if AMBIGUOUS_ROLE.search(task) or _words_before_task_verb(task, evidence, text, start, end, AMBIGUOUS_ROLE):
        flags.append("responsibility_ambiguous")        # 'participate / contribute / be involved': perform or assist?
    if responsibility:
        if responsibility == "assist" and not ASSIST_RE.search(evidence):
            flags.append("responsibility_mismatch")      # 'assist' with no assist/help/support in the evidence
        elif responsibility != "assist" and ASSIST_STRONG_RE.search(evidence):
            flags.append("responsibility_mismatch")      # evidence says assist/help, label says perform/lead
        if responsibility == "lead" and not LEAD_RE.search(evidence):
            flags.append("lead_not_in_evidence")         # 'lead' must come from the evidence, not the title
    return flags


def gate(posting_id: str, text: str, answer: dict, prompt_version: str = PROMPT_VERSION) -> list[dict]:
    """One row per model item, with location, support, flags and status. Nothing is dropped: rejected rows are kept.
    Statuses (first rule that applies):

    rejected_schema               item is not {task, evidence, section[, responsibility]} strings / unknown value
    rejected_evidence_not_found   evidence not exact / case-insensitive / normalized / fuzzy in the posting
    rejected_duplicate            same normalized task text as an earlier KEPT (accepted / review) row of this
                                  posting; `duplicate_of` names that row
    review                        any flag: evidence_not_exact (case / normalized / fuzzy), low_support (< 0.34,
                                  was rejected_unsupported in v1), weak_support, ambiguous location,
                                  reads_like_qualification, qualification_evidence, requirement_section,
                                  coordinated_verbs / _activities / _objects, activity_in_clause, long,
                                  responsibility heuristics (gate_v2.1; gate_v2.0 had one possibly_compound flag)
    accepted                      none of the above

    v1 answers (no responsibility field) are still accepted as v1 rows; for v2 the field is required.
    """
    need_resp = prompt_version != PROMPT_VERSION_V1
    rows, kept = [], {}
    for n, it in enumerate(answer.get("tasks", []), 1):
        base = {"task_statement_id": f"{posting_id}:task:{n}", "posting_id": posting_id, "item_index": n,
                "task_category_id": "", "prompt_version": prompt_version, "gate_version": GATE_VERSION,
                "duplicate_of": ""}
        ok = isinstance(it, dict) and all(isinstance(it.get(k), str) for k in ("task", "evidence", "section"))
        resp = it.get("responsibility", "") if isinstance(it, dict) else ""
        resp_ok = (resp in RESPONSIBILITY) if need_resp else (resp == "" or resp in RESPONSIBILITY)
        if not ok or it["section"] not in SECTIONS or not it["task"].strip() or not resp_ok:
            rows.append({**base, "task": str(it.get("task", "")) if isinstance(it, dict) else str(it),
                         "evidence_model": str(it.get("evidence", "")) if isinstance(it, dict) else "",
                         "section": str(it.get("section", "")) if isinstance(it, dict) else "",
                         "responsibility": str(resp), "status": "rejected_schema", "flags": "", **_empty_loc()})
            continue
        task, ev = it["task"].strip(), it["evidence"]
        loc = locate_evidence(text, ev)
        sup = support_overlap(task, loc["located_text"] or ev)
        key = norm(task).rstrip(" .;:,")
        flags = []
        if loc["match_type"] in ("case_insensitive", "normalized", "fuzzy"):
            flags.append("evidence_not_exact")
        if loc["match_type"] == "fuzzy":
            flags.append("fuzzy_location")
        if loc["n_occurrences"] > 1:
            flags.append("ambiguous_location")
        if sup < SUPPORT_LOW:
            flags.append("low_support")
        elif sup < SUPPORT_FLAG:
            flags.append("weak_support")
        if QUALIFICATION_START.match(task):
            flags.append("reads_like_qualification")
        if loc["match_type"] != "none" and qualification_evidence(text, loc["start"], loc["end"],
                                                                  loc["located_text"]):
            flags.append("qualification_evidence")
        if it["section"] in ("requirements", "preferred"):
            flags.append("requirement_section")
        flags += compound_flags(task)
        if len(task.split()) > MAX_TASK_WORDS:
            flags.append("long_task_text")
        if loc["match_type"] != "none":
            flags += responsibility_flags(task, loc["located_text"], resp, text, loc["start"], loc["end"])
        dup_of = ""
        if loc["match_type"] == "none":
            status = "rejected_evidence_not_found"
        elif key in kept:
            status, dup_of = "rejected_duplicate", kept[key]
        else:
            status = "review" if flags else "accepted"
            kept[key] = base["task_statement_id"]       # only kept rows can make later copies duplicates
        rows.append({**base, "task": task, "evidence_model": ev, "section": it["section"], "responsibility": resp,
                     "status": status, "duplicate_of": dup_of,
                     "flags": "; ".join(flags), "support_overlap": sup,
                     "evidence_match_type": loc["match_type"], "evidence_start": loc["start"],
                     "evidence_end": loc["end"], "evidence_text": loc["located_text"],
                     "n_occurrences": loc["n_occurrences"], "all_starts": ";".join(map(str, loc["all_starts"])),
                     "fuzzy_ratio": loc["fuzzy_ratio"]})
    return rows


def _empty_loc():
    return {"support_overlap": None, "evidence_match_type": "", "evidence_start": -1, "evidence_end": -1,
            "evidence_text": "", "n_occurrences": 0, "all_starts": "", "fuzzy_ratio": None}


ROW_COLUMNS = ["task_statement_id", "posting_id", "item_index", "task", "section", "responsibility", "status",
               "duplicate_of", "flags", "evidence_model", "evidence_text", "evidence_match_type", "evidence_start",
               "evidence_end", "n_occurrences", "all_starts", "fuzzy_ratio", "support_overlap", "task_category_id",
               "prompt_version", "gate_version"]
