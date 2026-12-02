"""Scoring of extracted tasks against the frozen eval_25 gold labels (task_scoring_v2; rules: docs/task_scoring_rules_v2.md).

Pure functions, no I/O. Frozen before any model output for eval_25 exists: changing anything here changes this file's
sha256, which scripts/score_tasks.py checks against the execution manifest before it scores.

Matching (per posting, one-to-one): a (prediction, gold) pair is COMPATIBLE when
  strict : evidence spans overlap                              AND content-stem F1(task, task) >= STRICT_F1
  lenient: spans overlap or lie in the same sentence           AND content-stem F1 >= LENIENT_F1
Pair weight = stem F1 (+ a tiny span-overlap tie-break). Assignment = maximum total weight (Hungarian).

Unsure gold rows (unsure = y):
  primary     : stage 1 assigns predictions to CERTAIN rows only; stage 2 assigns the remaining predictions to unsure
                rows one-to-one. Only the stage-2 one-to-one matches are NEUTRAL (not TP, not FP, out of the precision
                denominator); every other unmatched prediction is FP. Unsure rows are never FN.
  sensitivity : every gold row is ordinary gold (one assignment, no neutral class).
Postings whose gold status is complete_no_tasks have no gold rows: their predictions are FP in overall precision
(recall is unaffected). They are also reported in a separate 2x2 no-task table.
v2 (2026-11-30) changes vs v1: (1) zero-task postings are scored (their predictions are FP) instead of skipped;
(2) leftover predictions merely compatible with an unsure row are FP, no longer neutral.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment

import task_extraction as TE

SCORING_VERSION = "task_scoring_v2"
STRICT_F1, LENIENT_F1 = 0.5, 0.3
TIE_BREAK = 1e-4                       # weight added per unit of span-overlap fraction (only breaks ties)
BOOT_N, BOOT_SEED = 10_000, 25
MODES = ("strict", "lenient")
POLICIES = ("primary", "sensitivity")
VIEWS = {"raw": lambda s: s != "rejected_schema",          # every schema-valid model item (rejected rows count)
         "kept": lambda s: s in ("accepted", "review"),
         "accepted": lambda s: s == "accepted"}


@dataclass
class Item:
    id: str
    task: str
    spans: list = field(default_factory=list)          # [(start, end)] in the posting text, end exclusive
    section: str = ""
    responsibility: str = ""
    unsure: bool = False                               # gold only
    status: str = ""                                   # prediction only (gate status)


# ---------------------------------------------------------------- pair compatibility
def stem_f1(a: str, b: str) -> float:
    A, B = TE.content_stems(a), TE.content_stems(b)
    return 2 * len(A & B) / (len(A) + len(B)) if A and B else 0.0


def _overlap(sa, sb) -> float:
    """Largest overlap of any span pair, as a fraction of the shorter span (0 if none)."""
    best = 0.0
    for s1, e1 in sa:
        for s2, e2 in sb:
            ov = min(e1, e2) - max(s1, s2)
            if ov > 0:
                best = max(best, ov / max(1, min(e1 - s1, e2 - s2)))
    return best


def _same_sentence(text: str, sa, sb) -> bool:
    sents = {TE.sentence_span(text, s, e) for s, e in sa}
    return any(TE.sentence_span(text, s, e) in sents for s, e in sb)


def compatible(text: str, g: Item, p: Item, mode: str) -> float | None:
    """Pair weight if compatible under `mode`, else None."""
    if not g.spans or not p.spans:
        return None
    f1, ov = stem_f1(g.task, p.task), _overlap(g.spans, p.spans)
    if mode == "strict":
        ok = ov > 0 and f1 >= STRICT_F1
    elif mode == "lenient":
        ok = (ov > 0 or _same_sentence(text, g.spans, p.spans)) and f1 >= LENIENT_F1
    else:
        raise ValueError(mode)
    return f1 + TIE_BREAK * ov if ok else None


def assign(text: str, golds: list[Item], preds: list[Item], mode: str) -> list[tuple[int, int]]:
    """One-to-one maximum-weight assignment over compatible pairs: [(gold index, pred index)]."""
    if not golds or not preds:
        return []
    W = np.zeros((len(golds), len(preds)))
    ok = np.zeros_like(W, dtype=bool)
    for i, g in enumerate(golds):
        for j, p in enumerate(preds):
            w = compatible(text, g, p, mode)
            if w is not None:
                W[i, j], ok[i, j] = w, True
    if not ok.any():
        return []
    r, c = linear_sum_assignment(W, maximize=True)
    return [(i, j) for i, j in zip(r, c) if ok[i, j]]


# ---------------------------------------------------------------- one posting
def score_posting(text: str, golds: list[Item], preds: list[Item], mode: str, policy: str) -> dict:
    if policy == "primary":
        scored = [g for g in golds if not g.unsure]
        unsure = [g for g in golds if g.unsure]
        m1 = assign(text, scored, preds, mode)                                  # stage 1: certain rows first
        used = {j for _, j in m1}
        rest = [j for j in range(len(preds)) if j not in used]
        m2 = assign(text, unsure, [preds[j] for j in rest], mode)               # stage 2: unsure rows
        neutral = {rest[j] for _, j in m2}                                     # one-to-one unsure matches only
        matches, n_unsure_matched = m1, len(m2)
    elif policy == "sensitivity":
        scored, neutral, n_unsure_matched = golds, set(), None
        matches = assign(text, golds, preds, mode)
    else:
        raise ValueError(policy)
    tp = len(matches)
    matched_g, matched_p = {i for i, _ in matches}, {j for _, j in matches}
    comp = {(i, j) for i, g in enumerate(scored) for j, p in enumerate(preds)
            if compatible(text, g, p, mode) is not None}
    over_merge = sum(1 for i, j in matches if any((k, j) in comp for k in range(len(scored))
                                                  if k != i and k not in matched_g))
    over_split = sum(1 for i in range(len(scored)) if sum((i, j) in comp for j in range(len(preds))) >= 2)
    return {"tp": tp, "fp": len(preds) - tp - len(neutral), "fn": len(scored) - tp, "neutral": len(neutral),
            "n_gold_scored": len(scored), "n_pred": len(preds), "unsure_rows_matched": n_unsure_matched,
            "over_merge": over_merge, "over_split": over_split,
            "responsibility_pairs": [(scored[i].responsibility, preds[j].responsibility) for i, j in matches],
            "section_pairs": [(scored[i].section, preds[j].section) for i, j in matches],
            "matches": [(scored[i].id, preds[j].id) for i, j in matches],
            "neutral_ids": sorted(preds[j].id for j in neutral)}


# ---------------------------------------------------------------- whole set
def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return {"precision": p, "recall": r, "f1": f}


def _micro(rows) -> dict:
    tp, fp, fn = (sum(x[k] for x in rows) for k in ("tp", "fp", "fn"))
    return {"tp": tp, "fp": fp, "fn": fn, **prf(tp, fp, fn)}


def _macro(rows) -> dict:
    vals = {k: [prf(x["tp"], x["fp"], x["fn"])[k] for x in rows] for k in ("precision", "recall", "f1")}
    return {k: (float(np.mean([v for v in vs if v is not None])) if any(v is not None for v in vs) else None)
            for k, vs in vals.items()}


def bootstrap(rows, n: int = BOOT_N, seed: int = BOOT_SEED) -> dict:
    """95 % percentile interval of micro P / R / F1, resampling postings with replacement."""
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    a = np.array([[x["tp"], x["fp"], x["fn"]] for x in rows], dtype=float)
    out = {"precision": [], "recall": [], "f1": []}
    for _ in range(n):
        tp, fp, fn = a[rng.integers(0, len(a), len(a))].sum(axis=0)
        m = prf(tp, fp, fn)
        for k in out:
            if m[k] is not None:
                out[k].append(m[k])
    return {k: ([float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if v else None) for k, v in out.items()}


def _agreement(pairs) -> dict:
    if not pairs:
        return {"n": 0, "agreement": None, "confusion": {}}
    conf = {}
    for g, p in pairs:
        conf[f"{g}->{p}"] = conf.get(f"{g}->{p}", 0) + 1
    return {"n": len(pairs), "agreement": sum(g == p for g, p in pairs) / len(pairs), "confusion": conf}


def score_set(postings: list[dict], view: str, mode: str, policy: str, n_boot: int = BOOT_N) -> dict:
    """postings: [{posting_id, sector, text, gold_status, golds: [Item], preds: [Item]}] (preds = all gate rows)."""
    keep = VIEWS[view]
    per, nt = [], {"gold_no_task&model_no_task": 0, "gold_no_task&model_tasks": 0,
                   "gold_tasks&model_no_task": 0, "gold_tasks&model_tasks": 0}
    for d in postings:
        preds = [p for p in d["preds"] if keep(p.status)]
        gold_none = d["gold_status"] == "complete_no_tasks"
        if d["gold_status"] not in ("complete_with_tasks", "complete_no_tasks"):
            raise ValueError(f"{d['posting_id']}: gold status {d['gold_status']!r} is not complete")
        if gold_none and d["golds"]:
            raise ValueError(f"{d['posting_id']}: complete_no_tasks but has gold rows")
        nt[f"gold_{'no_task' if gold_none else 'tasks'}&model_{'no_task' if not preds else 'tasks'}"] += 1
        r = score_posting(d["text"], d["golds"], preds, mode, policy)    # zero-task posting: every prediction is FP
        per.append({"posting_id": d["posting_id"], "sector": d["sector"], "gold_no_task": gold_none, **r})
    sectors = sorted({x["sector"] for x in per})
    return {"scoring_version": SCORING_VERSION, "view": view, "mode": mode, "policy": policy,
            "n_postings_scored": len(per), "micro": _micro(per), "macro": _macro(per),
            "micro_ci95": bootstrap(per, n_boot), "by_sector": {s: _micro([x for x in per if x["sector"] == s])
                                                                 for s in sectors},
            "neutral_predictions": sum(x["neutral"] for x in per),
            "fp_in_zero_task_postings": sum(x["fp"] for x in per if x["gold_no_task"]),
            "unsure_rows_matched": (sum(x["unsure_rows_matched"] for x in per) if policy == "primary" else None),
            "over_merge": sum(x["over_merge"] for x in per), "over_split": sum(x["over_split"] for x in per),
            "responsibility": _agreement([p for x in per for p in x["responsibility_pairs"]]),
            "section": _agreement([p for x in per for p in x["section_pairs"]]),
            "no_task_table": nt, "per_posting": per}


def score_all(postings: list[dict], n_boot: int = BOOT_N) -> list[dict]:
    return [score_set(postings, v, m, pol, n_boot) for pol in POLICIES for v in VIEWS for m in MODES]
