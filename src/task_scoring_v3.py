"""Task scorer v3: match extractor tasks to gold by WHERE the evidence is (character spans) and WHAT is done (main verb).

Frozen 2026-12-02. Rules in plain words: docs/task_scoring_rules_v3.md. Hashes: data/task_extraction/task_scoring_v3_manifest.json.
Offline only (no API). Task wording beyond the main verb is ignored on purpose: gold tasks carry qualifiers (R16, R19).

  pair compatible (lenient) = evidence overlap coefficient >= OVERLAP_MIN
  pair compatible (strict)  = lenient AND same main-verb lemma
  one-to-one per posting    = maximise the number of matches (Hungarian; greedy fallback without scipy)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

import task_extraction as TE

SCORING_VERSION = "task_scoring_v3"
OVERLAP_MIN = 0.5                                        # |span intersection| / length of the shorter span
LOCATE_TYPES = ("exact", "case_insensitive", "normalized")  # extractor evidence; fuzzy / none = unlocatable
BOOT_N, BOOT_SEED, CI = 2000, 20261202, 0.95
COUNTED_STATUSES = ("complete_with_tasks", "complete_no_tasks")
TUNING_STATUSES = COUNTED_STATUSES + ("in_progress",)
TEST_SHEETS = tuple(f"E{i:02d}" for i in range(14, 26))  # E14-E25: scored once, only with --test-run
TUNING_LABEL = "TUNING - not a test score"
KEPT_STATUSES = ("accepted", "review")                   # extractor rows scored (gate output that a human would see)

# ---------------------------------------------------------------- main verb (deterministic rule lemmatiser)
# The "lemma" is a rule key, the same for every form of a verb: manage / manages / managed / managing -> "manag".
IRREGULAR = {
    "led": "lead", "leads": "lead", "leading": "lead", "wrote": "write", "written": "write", "built": "build",
    "ran": "run", "made": "make", "kept": "keep", "sent": "send", "met": "meet", "oversaw": "oversee",
    "overseen": "oversee", "taught": "teach", "sought": "seek", "brought": "bring", "bought": "buy",
    "thought": "think", "gave": "give", "given": "give", "took": "take", "taken": "take", "drove": "drive",
    "driven": "drive", "began": "begin", "begun": "begin", "chose": "choose", "chosen": "choose", "fed": "feed",
    "held": "hold", "told": "tell", "sold": "sell", "found": "find", "spent": "spend", "understood": "understand",
    "using": "use", "used": "use", "uses": "use", "doing": "do", "does": "do", "did": "do", "done": "do",
    "going": "go", "goes": "go", "went": "go", "gone": "go", "being": "be", "been": "be", "was": "be", "were": "be",
    "is": "be", "are": "be", "has": "have", "had": "have", "having": "have", "saw": "see", "seen": "see",
    "sees": "see", "seeing": "see",
}
KEEP = {"bring", "sing", "ring", "string", "spring", "swing", "sting", "embed", "shed", "shred", "canvas", "bias"}
_SKIP_FIRST = {"to", "also", "then", "and", "or"}
_LY_VERBS = {"apply", "supply", "comply", "reply", "multiply", "imply", "rely", "ally", "tally", "rally"}


def verb_lemma(word: str) -> str:
    """Rule key for one verb form: irregular table, then strip -ies/-ied/-ing/-ed/-s, undouble, drop final e."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return ""
    w = IRREGULAR.get(w, w)
    if w not in KEEP:
        if len(w) > 4 and w.endswith(("ies", "ied")):
            w = w[:-3] + "y"
        elif w.endswith("ing") and len(w) - 3 >= 3:
            w = w[:-3]
        elif w.endswith("ed") and not w.endswith("eed") and len(w) - 2 >= 3:
            w = w[:-2]
        elif w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) - 1 >= 3:
            w = w[:-1]
    if len(w) >= 3 and w[-1] == w[-2] and w[-1] not in "aeiouylsz":
        w = w[:-1]                                     # running -> runn -> run; planned -> plan
    if len(w) > 3 and w.endswith("e") and not w.endswith("ee"):
        w = w[:-1]                                     # manage / managing -> manag
    return w


def main_verb(task: str) -> str:
    """Lemma of the task's first verb. Tasks are imperative (codebook R5), so this is the first word, skipping a
    leading 'to'/'also'/'then' and adverbs ending in -ly ('Proactively monitor ...')."""
    for tok in re.findall(r"[A-Za-z][A-Za-z'\-]*", task or ""):
        t = tok.lower().replace("-", "").replace("'", "")
        if t in _SKIP_FIRST or (t.endswith("ly") and len(t) > 4 and t not in _LY_VERBS):
            continue
        return verb_lemma(t)
    return ""


# ---------------------------------------------------------------- evidence spans
def gold_spans(text: str, evidence: str) -> list[tuple[int, int]]:
    """Gold: exact find only (codebook R11: character for character). [] = unlocatable."""
    ev = (evidence or "").strip()
    if not ev:
        return []
    return [(m.start(), m.start() + len(ev)) for m in re.finditer(re.escape(ev), text)]


def pred_spans(text: str, evidence: str) -> tuple[list[tuple[int, int]], str]:
    """Extractor: the gate's locate logic (TE.locate_evidence), exact > case-insensitive > normalised.
    Fuzzy and none count as unlocatable. Returns (spans of every occurrence, match_type)."""
    loc = TE.locate_evidence(text, evidence or "")
    mt = loc["match_type"]
    if mt not in LOCATE_TYPES:
        return [], mt
    if mt in ("exact", "case_insensitive"):
        n = loc["end"] - loc["start"]
        return [(s, s + n) for s in loc["all_starts"]], mt
    nt, mp = TE.normalize_with_map(text)                # normalised: map every occurrence back to text offsets
    ne = TE.norm(evidence.strip())
    return [(mp[k], mp[k + len(ne) - 1] + 1) for k in (m.start() for m in re.finditer(re.escape(ne), nt))], mt


def overlap(a: list[tuple[int, int]], b: list[tuple[int, int]]) -> float:
    """Best overlap coefficient over all occurrence pairs: |intersection| / length of the shorter span."""
    best = 0.0
    for s1, e1 in a:
        for s2, e2 in b:
            inter, short = min(e1, e2) - max(s1, s2), min(e1 - s1, e2 - s2)
            if inter > 0 and short > 0:
                best = max(best, inter / short)
    return best


# ---------------------------------------------------------------- items and assignment
@dataclass
class Item:
    id: str
    task: str
    spans: list = field(default_factory=list)          # [] = unlocatable: never matches
    section: str = ""
    responsibility: str = ""
    unsure: str = ""                                   # gold only: "y" / "n" / ""
    index: int = 0                                     # tie-break order (gold task_index / extractor row order)
    evidence: str = ""                                 # the quote as written (kept for reports and the self-check)

    @property
    def verb(self) -> str:
        return main_verb(self.task)


def _weights(golds, preds, strict: bool) -> np.ndarray:
    big = min(len(golds), len(preds)) + 1               # one extra match always beats any overlap total
    w = np.zeros((len(golds), len(preds)))
    for i, g in enumerate(golds):
        for j, p in enumerate(preds):
            o = overlap(g.spans, p.spans)
            if o >= OVERLAP_MIN and (not strict or (g.verb and g.verb == p.verb)):
                w[i, j] = big + o
    return w


def _greedy(w: np.ndarray, golds, preds) -> list[tuple[int, int]]:
    cand = sorted(((-w[i, j], golds[i].index, preds[j].index, i, j) for i in range(w.shape[0])
                   for j in range(w.shape[1]) if w[i, j] > 0))
    used_g, used_p, out = set(), set(), []
    for _, _, _, i, j in cand:
        if i not in used_g and j not in used_p:
            used_g.add(i), used_p.add(j), out.append((i, j))
    return out


def assign(golds: list[Item], preds: list[Item], strict: bool) -> list[tuple[int, int]]:
    """One-to-one (gold index, pred index) pairs maximising the number of compatible matches."""
    if not golds or not preds:
        return []
    w = _weights(golds, preds, strict)
    try:
        from scipy.optimize import linear_sum_assignment
    except ImportError:                                 # pragma: no cover - scipy is installed in this repo
        return sorted(_greedy(w, golds, preds))
    r, c = linear_sum_assignment(w, maximize=True)
    return sorted((int(i), int(j)) for i, j in zip(r, c) if w[i, j] > 0)


# ---------------------------------------------------------------- scoring
def _dups(items: list[Item]) -> int:
    seen, n = set(), 0
    for it in items:
        k = (TE.norm(it.task), tuple(it.spans))
        n += k in seen
        seen.add(k)
    return n


def score_posting(golds: list[Item], preds: list[Item]) -> dict:
    s, l = assign(golds, preds, True), assign(golds, preds, False)
    sure = [i for i, g in enumerate(golds) if g.unsure == "n"]
    s_g, l_g = {i for i, _ in s}, {i for i, _ in l}
    low = lambda x: str(x or "").strip().lower()
    return {
        "n_gold": len(golds), "n_pred": len(preds), "tp_strict": len(s), "tp_lenient": len(l),
        "n_gold_sure": len(sure), "tp_strict_sure": len(s_g & set(sure)), "tp_lenient_sure": len(l_g & set(sure)),
        "n_gold_unsure_blank": sum(g.unsure not in ("y", "n") for g in golds),
        "resp_agree": sum(low(golds[i].responsibility) == low(preds[j].responsibility) for i, j in s),
        "section_agree": sum(low(golds[i].section) == low(preds[j].section) for i, j in s),
        "gold_unlocatable": sum(not g.spans for g in golds), "pred_unlocatable": sum(not p.spans for p in preds),
        "gold_duplicates": _dups(golds), "pred_duplicates": _dups(preds),
        "strict_pairs": [(golds[i].id, preds[j].id) for i, j in s],
        "lenient_pairs": [(golds[i].id, preds[j].id) for i, j in l],
    }


def prf(tp: int, n_pred: int, n_gold: int) -> dict:
    p = tp / n_pred if n_pred else (1.0 if n_gold == 0 else 0.0)
    r = tp / n_gold if n_gold else (1.0 if n_pred == 0 else 0.0)
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(2 * p * r / (p + r) if p + r else 0.0, 4)}


SUM_KEYS = ("n_gold", "n_pred", "tp_strict", "tp_lenient", "n_gold_sure", "tp_strict_sure", "tp_lenient_sure",
            "n_gold_unsure_blank", "resp_agree", "section_agree", "gold_unlocatable", "pred_unlocatable",
            "gold_duplicates", "pred_duplicates")


def micro(rows: list[dict]) -> dict:
    t = {k: sum(r[k] for r in rows) for k in SUM_KEYS}
    rate = lambda a, b: round(a / b, 4) if b else None
    return {**t, "strict": prf(t["tp_strict"], t["n_pred"], t["n_gold"]),
            "lenient": prf(t["tp_lenient"], t["n_pred"], t["n_gold"]),
            "recall_sure_strict": rate(t["tp_strict_sure"], t["n_gold_sure"]),
            "recall_sure_lenient": rate(t["tp_lenient_sure"], t["n_gold_sure"]),
            "responsibility_accuracy": rate(t["resp_agree"], t["tp_strict"]),
            "section_accuracy": rate(t["section_agree"], t["tp_strict"])}


def bootstrap(rows: list[dict], n: int = BOOT_N, seed: int = BOOT_SEED) -> dict:
    """95% CI by resampling postings with replacement (fixed seed, so two runs give identical intervals)."""
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    a = np.array([[r[k] for k in ("tp_strict", "tp_lenient", "n_pred", "n_gold")] for r in rows], dtype=float)
    stats = {f"{m}_{v}": [] for m in ("strict", "lenient") for v in ("precision", "recall", "f1")}
    for _ in range(n):
        s = a[rng.integers(0, len(a), len(a))].sum(axis=0)
        for m, tp in (("strict", s[0]), ("lenient", s[1])):
            for v, x in prf(int(tp), int(s[2]), int(s[3])).items():
                stats[f"{m}_{v}"].append(x)
    lo, hi = (1 - CI) / 2 * 100, (1 + CI) / 2 * 100
    return {k: [round(float(np.percentile(v, lo)), 4), round(float(np.percentile(v, hi)), 4)]
            for k, v in stats.items()}


def score(postings: list[dict]) -> dict:
    """postings: [{posting_id, sheet, sector, gold_status, golds: [Item], preds: [Item]}] -> results dict."""
    rows = []
    for p in postings:
        r = score_posting(p["golds"], p["preds"])
        rows.append({"posting_id": p["posting_id"], "sheet": p.get("sheet", ""), "sector": p.get("sector", ""),
                     "gold_status": p["gold_status"], **r,
                     "strict": prf(r["tp_strict"], r["n_pred"], r["n_gold"]),
                     "lenient": prf(r["tp_lenient"], r["n_pred"], r["n_gold"])})
    none = [r for r in rows if r["n_gold"] == 0]
    return {"scoring_version": SCORING_VERSION, "overlap_min": OVERLAP_MIN, "n_postings": len(rows),
            "micro": micro(rows), "ci95": bootstrap(rows),
            "per_sector": {s: micro([r for r in rows if r["sector"] == s]) for s in sorted({r["sector"] for r in rows})},
            "none_postings": {"n": len(none), "extractor_tasks_on_them": sum(r["n_pred"] for r in none),
                              "sheets": [r["sheet"] for r in none]},
            "per_posting": rows}


# ---------------------------------------------------------------- status and test-set guard
def counted(status: str, include_in_progress: bool) -> bool:
    return status in (TUNING_STATUSES if include_in_progress else COUNTED_STATUSES)


def test_guard(sheets: list[str], test_run: bool) -> None:
    """Raise unless --test-run is given when any scored sheet is in the test set (E14-E25)."""
    hit = sorted(set(sheets) & set(TEST_SHEETS))
    if hit and not test_run:
        raise SystemExit(f"STOP: test-set sheets {hit} would be scored; refusing without --test-run")
