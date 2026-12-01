"""Task -> skill matching prototype (task_skill_match_v3). Pure functions, no I/O, no API.

Our extracted tasks are matched to OUR canonical skills (canonical_er, 10,954 skills). Pipeline per task:
  1. candidates  : retrieval sources = same-posting skills (every mention occurrence kept), proximity to the task evidence,
                   alias / lexical hits, global bge-small neighbours. Ranked by TASK-SPECIFIC relevance (task-skill
                   similarity + evidence signals) and allocated across sources by configurable slots. Signals, not proof.
  2. assessment  : the model judges each task separately and may link only that task's candidate ids (zero links allowed).
  3. gate        : statuses accepted / review / unresolved / rejected with reasons; every task gets one status row.
v2 changes (2026-11-30): skill details de-duplicated per request (catalogue + candidate ids), task-specific ranking with
source allocation, generic standalone lexical triggers suppressed (the skill stays reachable via other sources), the
"< 3 characters = always ambiguous" rule replaced by contextual cues, unresolved ambiguous candidates from non-lexical
sources kept but marked unconfirmed (never treated as confirmed tools).
v3 changes (2026-11-30): generic lexical suppression = a narrow explicit stop list of one-word concept names ONLY (no
posting-frequency threshold, no noise-topic rule). Rules: docs/task_skill_match_plan.md.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

import task_extraction as TE

MATCH_VERSION = "task_skill_match_v3"
GATE_VERSION = "tsm_gate_v3"
EMBED_K = 10                 # global embedding neighbours per task (retrieval source "embedding")
MAX_CANDIDATES = 20          # candidates sent per task (the rest kept, sent_to_model = false)
# slots per selection bucket (priority order); unused slots are refilled by relevance from any bucket
ALLOCATION = {"proximity": 8, "lexical": 4, "embedding": 4, "same_posting": 4}
MAX_QUOTES = 3
MIN_LEXICAL_LEN = 3          # shorter names trigger lexically only by an exact-case display-label match
# relevance = task-skill cosine + bonuses (task-specific evidence)
W_OVERLAP, W_SAME_SENTENCE, W_LEXICAL = 0.30, 0.15, 0.20
# generic standalone lexical triggers: ONLY these one-word concept names are suppressed as name TRIGGERS (the skills
# stay reachable via same-posting / proximity / embedding). Narrow and explicit by design (v3).
GENERIC_STOP = {"build", "work", "management", "data", "updates", "software", "corporate", "support", "operations",
                "process", "processes", "system", "systems", "project", "projects", "business"}

# skill_key -> (cue regex, case-sensitive?). An ambiguous skill is RESOLVED only if a cue occurs in the task's own
# context (task evidence sentence, + a support quote near the task in the gate).
AMBIGUOUS = {
    "teams": (r"microsoft teams|ms teams|\bteams (meetings?|calls?|chat|channels?)\b|office ?365|\bo365\b|microsoft 365|\bm365\b", False),
    "microsoft access": (r"microsoft access|ms access|\baccess (database|databases|db|quer(y|ies)|forms?|reports?)\b|excel ?/ ?access|access ?/ ?excel|excel, access", False),
    "r": (r"\bR (programming|language|studio|packages?)\b|RStudio|Python or R\b|R or Python|\bR, Python|Python, R\b|\bSAS, R\b|\bR\)", True),
    "go": (r"\bGolang\b|\bGo (programming|language|developer|services|microservices)\b|\bGo, |, Go\b|\(Go\)", True),
    "c": (r"\bC/C\+\+|\bC, C\+\+|\bC programming\b|\bC, Python|\bC and C\+\+|\bC or C\+\+", True),
    "office": (r"microsoft office|ms office|office ?365|office suite|\bo365\b", False),
    "zoom": (r"\bzoom (meetings?|video|calls?|webinars?)\b", False),
    "slack": (r"\bslack (channels?|workspace|app)\b", False),
    "s3": (r"\bAWS\b|Amazon S3|\bS3 (buckets?|storage|objects?)\b|\bS3, |, S3\b|\bGlue\b|\bEC2\b|\bRedshift\b|\bLambda\b", True),
    "pc": (r"\bPCs?\b (refresh|imaging|hardware|setup|deployment|support|repair)|\bdesktops?\b|\blaptops?\b|\bworkstations?\b", True),
}

RELATIONS = ("explicit", "inferred")
OUTPUT_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["tasks"],
    "properties": {"tasks": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["task_id", "no_match", "links"],
        "properties": {
            "task_id": {"type": "string"},
            "no_match": {"type": "boolean"},
            "links": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": ["skill_id", "relation", "support_quote", "rationale"],
                "properties": {"skill_id": {"type": "string"}, "relation": {"type": "string", "enum": list(RELATIONS)},
                               "support_quote": {"type": "string"}, "rationale": {"type": "string"}}}}}}}}}


@dataclass
class Skill:
    skill_id: str
    key: str
    label: str
    kind: str                    # tool | concept
    tree: str = ""               # Concept | Tools | Noise
    names: list = field(default_factory=list)      # canonical key + raw aliases (lower case)
    posting_count: int = 0


@dataclass
class Task:
    task_id: str
    posting_id: str
    task: str
    evidence: str
    spans: list
    status: str = ""
    flags: str = ""


# ---------------------------------------------------------------- text helpers
def all_spans(text: str, quote: str) -> list[tuple[int, int]]:
    """Every occurrence of a quote (exact first, else the normalized / case-insensitive locations)."""
    loc = TE.locate_evidence(text, quote)
    if loc["match_type"] in ("exact", "case_insensitive", "normalized"):
        length = loc["end"] - loc["start"]
        return [(s, s + length) for s in loc["all_starts"]]
    return []


def sentences_of(text: str, spans) -> set[tuple[int, int]]:
    return {TE.sentence_span(text, s, e) for s, e in spans}


def context_of(text: str, spans, max_chars: int = 600) -> str:
    parts = [text[a:b].strip() for a, b in sorted(sentences_of(text, spans))]
    return " … ".join(p for p in parts if p)[:max_chars]


def _name_regex(name: str, case_sensitive: bool):
    return re.compile(r"(?<![\w+#/.-])" + re.escape(name) + r"(?![\w+#-])", 0 if case_sensitive else re.I)


def is_ambiguous(skill: Skill) -> bool:
    return skill.key in AMBIGUOUS


def disambiguated(skill: Skill, context: str) -> bool | None:
    """None = not an ambiguous skill; True / False = a contextual cue is / is not present."""
    if skill.key not in AMBIGUOUS:
        return None
    pat, cs = AMBIGUOUS[skill.key]
    return bool(re.search(pat, context, 0 if cs else re.I))


def generic_trigger(skill: Skill, name: str) -> bool:
    """A standalone one-word concept name on the explicit stop list (v3: no frequency or noise-topic rule)."""
    if skill.kind != "concept" or len(name.split()) > 1:
        return False
    return name.lower() in GENERIC_STOP


# ---------------------------------------------------------------- candidates
def lexical_hits(task: Task, skills: dict[str, Skill], name_index: dict[str, set[str]]) -> dict[str, str]:
    """{skill_id: matched name}: names / aliases in the task text or evidence. Short names (< 3 chars) only by an
    exact-case match of the skill's display label (e.g. 'S3', 'PC')."""
    hay = f"{task.task} || {task.evidence}"
    low = hay.lower()
    hits = {}
    for name, ids in name_index.items():
        if name.lower() not in low:
            continue
        for sid in ids:
            sk = skills[sid]
            if len(name) < MIN_LEXICAL_LEN:
                ok = name == sk.key and _name_regex(sk.label, True).search(hay)
            else:
                ok = _name_regex(name, False).search(hay)
            if ok and (sid not in hits or len(name) > len(hits[sid])):
                hits[sid] = name
    return hits


def build_candidates(text: str, task: Task, skills: dict[str, Skill], mentions: dict[str, list[dict]],
                     name_index: dict[str, set[str]], embed_hits: list[tuple[str, float]], sim: dict[str, float],
                     max_candidates: int = MAX_CANDIDATES, allocation: dict | None = None) -> list[dict]:
    """One row per candidate with all signals, relevance, selection bucket and sent flag.
    mentions: {skill_id: [{quote, spans}]} for THIS posting; sim: {skill_id: cosine(task, skill)} for every skill
    that can become a candidate (task-specific similarity)."""
    allocation = allocation or ALLOCATION
    task_sents = sentences_of(text, task.spans)
    ctx = context_of(text, task.spans)
    raw_lex = lexical_hits(task, skills, name_index)
    emb = {sid: rank for rank, (sid, _) in enumerate(embed_hits, 1)}
    rows = []
    for sid in set(mentions) | set(raw_lex) | set(emb):
        sk = skills[sid]
        ms = mentions.get(sid, [])
        spans = [sp for m in ms for sp in m["spans"]]
        overlap = any(s1 < e2 and s2 < e1 for s1, e1 in spans for s2, e2 in task.spans)
        same_sent = bool(sentences_of(text, spans) & task_sents)
        dist = min((max(0, max(s1, s2) - min(e1, e2)) for s1, e1 in spans for s2, e2 in task.spans), default=None)
        amb = is_ambiguous(sk)
        resolved = disambiguated(sk, ctx) if amb else None
        lex, suppressed = raw_lex.get(sid, ""), ""
        if lex and generic_trigger(sk, lex):
            lex, suppressed = "", f"generic:{raw_lex[sid]}"
        elif lex and amb and not resolved:
            lex, suppressed = "", f"ambiguous_unresolved:{raw_lex[sid]}"
        if not (ms or lex or sid in emb):
            continue                                            # only a suppressed trigger: not a candidate
        cos = float(sim.get(sid, 0.0))
        relevance = cos + W_OVERLAP * overlap + W_SAME_SENTENCE * same_sent + W_LEXICAL * bool(lex)
        bucket = ("proximity" if ms and (overlap or same_sent) else "lexical" if lex else
                  "embedding" if sid in emb and not ms else "same_posting" if ms else "embedding")
        rows.append({
            "task_id": task.task_id, "posting_id": task.posting_id, "skill_id": sid, "skill_key": sk.key,
            "label": sk.label, "kind": sk.kind, "tree": sk.tree,
            "sig_same_posting": bool(ms), "n_mentions": len(ms), "n_occurrences": len(spans),
            "mention_quotes": [m["quote"] for m in ms], "mention_spans": spans,
            "sig_overlap": overlap, "sig_same_sentence": same_sent, "char_distance": dist,
            "sig_lexical": lex, "lexical_suppressed": suppressed, "embed_rank": emb.get(sid), "task_skill_cos": round(cos, 4),
            "ambiguous": amb, "ambiguity_resolved": resolved,
            "unconfirmed": bool(amb and not resolved),         # kept, but never presented as a confirmed tool
            "relevance": round(relevance, 4), "bucket": bucket,
        })
    rows.sort(key=lambda r: (-r["relevance"], r["skill_id"]))
    chosen, used = set(), {b: 0 for b in allocation}
    for r in rows:                                              # 1) slots per bucket, best relevance first
        if r["bucket"] in used and used[r["bucket"]] < allocation[r["bucket"]] and len(chosen) < max_candidates:
            chosen.add(r["skill_id"])
            used[r["bucket"]] += 1
            r["selected_by"] = "slot"
    for r in rows:                                              # 2) refill unused slots by relevance
        if len(chosen) >= max_candidates:
            break
        if r["skill_id"] not in chosen:
            chosen.add(r["skill_id"])
            r["selected_by"] = "refill"
    for i, r in enumerate(rows, 1):
        r["candidate_rank"], r["sent_to_model"] = i, r["skill_id"] in chosen
        r.setdefault("selected_by", "")
    return rows


def retrieval_sources(r: dict) -> str:
    src = [n for n, ok in (("same_posting", r["sig_same_posting"]), ("lexical", bool(r["sig_lexical"])),
                          ("embedding", r["embed_rank"] is not None)) if ok]
    return "+".join(src)


# ---------------------------------------------------------------- payload (skill details once per request)
def build_payload(posting_id: str, text: str, tasks: list[Task], cands: dict[str, list[dict]]) -> str:
    """Deterministic user message: a skill catalogue (each skill's details ONCE per request) + per task its evidence and
    candidate ids. No ranks, scores or retrieval sources are sent."""
    catalogue, items = {}, []
    for t in sorted(tasks, key=lambda x: x.task_id):
        cs = sorted((c for c in cands[t.task_id] if c["sent_to_model"]), key=lambda c: c["skill_id"])
        for c in cs:
            catalogue.setdefault(c["skill_id"], {"label": c["label"], "kind": c["kind"],
                                                 "ambiguous_label": c["ambiguous"],
                                                 "posting_quotes": c["mention_quotes"][:MAX_QUOTES]})
        items.append({"task_id": t.task_id, "task": t.task, "evidence": t.evidence,
                      "evidence_context": context_of(text, t.spans),
                      "candidate_ids": [c["skill_id"] for c in cs],
                      "unconfirmed_ids": [c["skill_id"] for c in cs if c["unconfirmed"]]})
    return json.dumps({"posting_id": posting_id, "skills": dict(sorted(catalogue.items())), "tasks": items},
                      ensure_ascii=False, sort_keys=True)


def schema_problem(answer) -> str | None:
    if not isinstance(answer, dict) or not isinstance(answer.get("tasks"), list):
        return "answer is not {tasks: [...]}"
    for t in answer["tasks"]:
        if not isinstance(t, dict) or not isinstance(t.get("task_id"), str) or not isinstance(t.get("no_match"), bool) \
                or not isinstance(t.get("links"), list):
            return "task item malformed"
        for l in t["links"]:
            if not isinstance(l, dict) or l.get("relation") not in RELATIONS or not all(
                    isinstance(l.get(k), str) for k in ("skill_id", "support_quote", "rationale")):
                return "link item malformed"
    return None


# ---------------------------------------------------------------- gate
def _near_task(text: str, task: Task, qspans) -> bool:
    ts = sentences_of(text, task.spans)
    return any(s1 < e2 and s2 < e1 for s1, e1 in qspans for s2, e2 in task.spans) or bool(sentences_of(text, qspans) & ts)


def _names_in(skill: Skill, quote: str) -> bool:
    return any(_name_regex(n, len(n) < MIN_LEXICAL_LEN).search(quote) for n in skill.names if n)


def _reject_all(item, tid, reason, request_id):
    return [{"task_id": tid, "skill_id": l.get("skill_id"), "relation": l.get("relation"),
             "support_quote": l.get("support_quote"), "rationale": l.get("rationale"),
             "status": "rejected", "reasons": reason, "request_id": request_id} for l in item.get("links", [])]


def gate(text: str, tasks: list[Task], cands: dict[str, list[dict]], skills: dict[str, Skill], answer: dict,
         request_id: str) -> tuple[list[dict], list[dict]]:
    """-> (link rows, task rows). Every model link becomes a row (status + reasons); every task gets exactly one row."""
    by_id = {t.task_id: t for t in tasks}
    sent = {tid: {c["skill_id"]: c for c in cs if c["sent_to_model"]} for tid, cs in cands.items()}
    links, seen_task, seen_pair = [], {}, set()
    for item in answer.get("tasks", []):
        tid = item.get("task_id")
        task = by_id.get(tid)
        if task is None:
            links += _reject_all(item, tid, "unknown_task", request_id)
            continue
        if tid in seen_task:
            seen_task[tid]["duplicate_task_items"] += 1
            links += _reject_all(item, tid, "duplicate_task_item", request_id)
            continue
        seen_task[tid] = {"no_match": item["no_match"], "n_links": len(item["links"]), "duplicate_task_items": 0}
        for l in item["links"]:
            sid, rel, quote = l["skill_id"], l["relation"], l["support_quote"]
            reasons, status = [], "accepted"
            row = {"task_id": tid, "posting_id": task.posting_id, "skill_id": sid, "relation": rel,
                   "support_quote": quote, "rationale": l["rationale"], "request_id": request_id,
                   "task_status": task.status, "task_flags": task.flags}
            c = sent.get(tid, {}).get(sid)
            if (tid, sid) in seen_pair:
                status, reasons = "rejected", ["duplicate_pair"]
            elif c is None:
                status, reasons = "rejected", ["not_a_candidate"]
            else:
                sk = skills[sid]
                row.update(skill_key=sk.key, label=sk.label, kind=sk.kind, retrieval=retrieval_sources(c))
                q = all_spans(text, quote) if quote.strip() else []
                row["quote_spans"] = q
                if not q:
                    status, reasons = "rejected", ["quote_not_found"]
                elif sk.kind == "tool" and rel == "inferred":
                    status, reasons = "rejected", ["tool_requires_explicit"]
                else:
                    if TE.locate_evidence(text, quote)["match_type"] != "exact":
                        reasons.append("quote_not_exact")
                    if rel == "explicit":
                        mention_overlap = any(s1 < e2 and s2 < e1 for s1, e1 in q for s2, e2 in c["mention_spans"])
                        if not _near_task(text, task, q):
                            reasons.append("explicit_quote_not_near_task")
                        if not (_names_in(sk, quote) or mention_overlap):
                            reasons.append("explicit_skill_not_named_in_quote")
                    else:
                        reasons.append("inferred_needs_review")
                    if is_ambiguous(sk):                   # task context (+ the quote only if it is near the task)
                        near_q = [sp for sp in q if _near_task(text, task, [sp])]
                        if not disambiguated(sk, context_of(text, task.spans + near_q[:1])):
                            status = "unresolved"
                            reasons.append("ambiguous_label_unresolved")
                    if item["no_match"]:
                        reasons.append("contradicts_no_match")
                    if status == "accepted" and reasons:
                        status = "review"
                seen_pair.add((tid, sid))
            row.update(status=status, reasons=";".join(reasons))
            links.append(row)
    task_rows = []
    for t in tasks:
        s = seen_task.get(t.task_id)
        mine = [l for l in links if l["task_id"] == t.task_id]
        if s is None:
            st = "missing_in_output"
        elif s["no_match"] and s["n_links"]:
            st = "contradictory_no_match_with_links"
        elif not s["no_match"] and not s["n_links"]:
            st = "contradictory_no_links_without_no_match"
        elif s["no_match"]:
            st = "no_match"
        elif any(l["status"] == "accepted" for l in mine):
            st = "linked"
        else:
            st = "links_need_review"
        n_sent = sum(c["sent_to_model"] for c in cands.get(t.task_id, []))
        task_rows.append({"task_id": t.task_id, "posting_id": t.posting_id, "task": t.task, "task_status": t.status,
                          "match_status": st, "request_id": request_id, "n_candidates_sent": n_sent,
                          "n_links": len(mine), **{f"n_{k}": sum(l["status"] == k for l in mine)
                                                   for k in ("accepted", "review", "unresolved", "rejected")},
                          "duplicate_task_items": s["duplicate_task_items"] if s else 0})
    return links, task_rows


def failed_task_rows(tasks: list[Task], request_id: str, reason: str) -> list[dict]:
    return [{"task_id": t.task_id, "posting_id": t.posting_id, "task": t.task, "task_status": t.status,
             "match_status": f"request_{reason}", "request_id": request_id, "n_candidates_sent": None, "n_links": 0,
             "n_accepted": 0, "n_review": 0, "n_unresolved": 0, "n_rejected": 0, "duplicate_task_items": 0}
            for t in tasks]


def validate(all_tasks: list[Task], task_rows: list[dict], link_rows: list[dict], cands: dict[str, list[dict]]) -> list[str]:
    probs = []
    want = sorted(t.task_id for t in all_tasks)
    got = sorted(r["task_id"] for r in task_rows)
    if want != got:
        miss, extra = sorted(set(want) - set(got)), sorted(set(got) - set(want))
        dup = sorted({x for x in got if got.count(x) > 1})
        probs.append(f"task coverage: missing {miss[:5]} extra {extra[:5]} duplicated {dup[:5]}")
    kept = [(l["task_id"], l["skill_id"]) for l in link_rows if l["status"] != "rejected"]
    if len(kept) != len(set(kept)):
        probs.append("non-rejected task/skill pairs are not unique")
    for l in link_rows:
        if l["status"] != "rejected" and l["skill_id"] not in {c["skill_id"] for c in cands.get(l["task_id"], [])
                                                               if c["sent_to_model"]}:
            probs.append(f"link {l['task_id']}->{l['skill_id']} is not a supplied candidate but not rejected")
    for r in task_rows:
        if r["match_status"] == "no_match" and r["n_links"]:
            probs.append(f"{r['task_id']}: no_match with links not flagged")
    return probs
