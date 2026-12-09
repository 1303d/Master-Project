"""Completeness diagnosis (2026-12-05): why are 101 postings needs_review? Free, local, no API.

  python scripts/diagnose_completeness.py sample     # 20 of the 101 (seed 20261205, by sector) + counted sentences
  python scripts/diagnose_completeness.py score      # labels -> cause per posting -> the 70% rule

Step 1 writes data/processed/tasks_v1/completeness_diag_sentences.csv (local: sentence text) with, per counted
sentence, a hint: does any extracted task's evidence overlap it. A person (here: Claude, reading each sentence) fills
reports/task_taxonomy/tasks_v1/completeness_diag_labels.csv (IDs and labels only):
  duty     a = a real current duty of this job;  b = not a duty (requirement, benefit, company text, ...)
  covered  y / n for a real duty: is it covered by an extracted task (the used attempt, any row status)
Cause per posting (fixed before labelling):
  counter_overcount  >= 80% of the real duties are covered
  model_skipped      > 20% of the real duties are uncovered AND <= 20% of the counted sentences are non-duties
  mixed              otherwise
Rule (fixed in the brief): >= 70% counter_overcount -> tasks accepted, flag kept as a review label only.
"""
from __future__ import annotations

import json, re, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import extract_full_v3_1 as F  # noqa: E402
import task_completeness as TC  # noqa: E402

SEED, N = 20261205, 20
DATA = ROOT / "data/processed/tasks_v1"
REPORT = ROOT / "reports/task_taxonomy/tasks_v1"
LABELS = REPORT / "completeness_diag_labels.csv"


def counted_sentences(text: str) -> list[dict]:
    """The sentences task_completeness.duty_sentences counts, with section and character span (same loop)."""
    text = text or ""
    cuts = [(0, 0, None)] + TC.headings(text)
    out, cur = [], "untagged"
    for i, (s, e, sec) in enumerate(cuts):
        cur = sec or cur
        end = cuts[i + 1][0] if i + 1 < len(cuts) else len(text)
        pos = e
        for line in text[e:end].split("\n"):
            bullet = bool(TC._BULLET.match(line)) or cur == "untagged"
            body = TC._BULLET.sub("", line)
            off = pos + (len(line) - len(body))
            k = 0
            for sent in TC._SPLIT.split(body):
                j = body.find(sent, k) if sent else k
                k = j + len(sent)
                if len(re.findall(r"[A-Za-z]+", sent)) < 3:
                    continue
                if cur in ("duties", "summary") or (bullet and TC._starts_with_verb(sent)):
                    out.append({"section": cur, "start": off + j, "end": off + j + len(sent), "sentence": sent.strip()})
            pos += len(line) + 1
    return out


def sample(sd: pd.DataFrame, sectors: dict) -> list[str]:
    nr = sd[sd.status == "needs_review"].copy()
    nr["sector"] = nr.posting_id.map(sectors)
    cnt = nr.sector.value_counts().sort_index()
    quota = cnt / cnt.sum() * N
    alloc = np.floor(quota).astype(int)
    for s in (quota - alloc).sort_values(ascending=False).index[:N - alloc.sum()]:
        alloc[s] += 1
    rng = np.random.default_rng(SEED)
    out = []
    for s in sorted(alloc.index):
        ids = sorted(nr[nr.sector == s].posting_id)
        out += sorted(rng.choice(ids, int(alloc[s]), replace=False).tolist())
    return out


def cmd_sample():
    p = F.postings()
    sectors, texts = dict(zip(p.posting_id, p.sector)), dict(zip(p.posting_id, p.description))
    d = F.runner(1).run_dir
    sd = pd.read_csv(d / "posting_status.csv", dtype=str, keep_default_na=False)
    ts = pd.read_csv(d / "task_statements.csv", dtype=str, keep_default_na=False)
    ids = sample(sd, sectors)
    rows = []
    for pid in ids:
        sents = counted_sentences(texts[pid])
        assert len(sents) == TC.duty_sentences(texts[pid])["n"], pid
        t = ts[ts.posting_id == pid]
        spans = [(int(float(a)), int(float(b))) for a, b in zip(t.evidence_start, t.evidence_end) if a not in ("", "-1")]
        for i, s in enumerate(sents, 1):
            hint = any(a < s["end"] and b > s["start"] for a, b in spans)
            rows.append({"posting_id": pid, "sector": sectors[pid], "sent_idx": i, "section": s["section"],
                         "evidence_overlap_hint": hint, "sentence": s["sentence"]})
    DATA.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(DATA / "completeness_diag_sentences.csv", index=False)
    meta = {"seed": SEED, "n": N, "needs_review": int((sd.status == "needs_review").sum()),
            "by_sector": pd.Series([sectors[i] for i in ids]).value_counts().to_dict(), "posting_ids": ids}
    REPORT.mkdir(parents=True, exist_ok=True)
    (REPORT / "completeness_diag_sample.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(json.dumps(meta, indent=1), "\nsentences:", len(rows))


def cause(g: pd.DataFrame) -> dict:
    real = g[g.duty == "a"]
    n, nr = len(g), len(real)
    unc = int((real.covered == "n").sum())
    unc_share = unc / nr if nr else 0.0
    non_share = (n - nr) / n if n else 0.0
    c = ("counter_overcount" if unc_share <= 0.2 else
         "model_skipped" if non_share <= 0.2 else "mixed")
    return {"counted": n, "real_duties": nr, "non_duties": n - nr, "real_uncovered": unc,
            "uncovered_share": round(unc_share, 3), "non_duty_share": round(non_share, 3), "cause": c}


def cmd_score():
    lab = pd.read_csv(LABELS, dtype=str, keep_default_na=False)
    meta = json.loads((REPORT / "completeness_diag_sample.json").read_text())
    d = F.runner(1).run_dir
    sd = pd.read_csv(d / "posting_status.csv", dtype=str, keep_default_na=False).set_index("posting_id")
    per = []
    for pid in meta["posting_ids"]:
        c = cause(lab[lab.posting_id == pid])
        per.append({"posting_id": pid, "sector": lab[lab.posting_id == pid].sector.iloc[0],
                    "tasks_used": max(int(float(sd.first_n_tasks[pid] or 0)), int(float(sd.retry_n_tasks[pid] or 0))),
                    **c})
    df = pd.DataFrame(per)
    share = float((df.cause == "counter_overcount").mean())
    res = {"rule": ">= 70% counter_overcount -> accept tasks, flag = review label only; else STOP (v3.2 is the "
                   "user's decision)", "cause_rule": __doc__.split("Cause per posting (fixed before labelling):")[1]
                   .split("Rule (fixed")[0].strip(),
           "postings": len(df), "causes": df.cause.value_counts().to_dict(),
           "counter_overcount_share": round(share, 3), "rule_passes": share >= 0.70,
           "sentences": {"counted": int(df.counted.sum()), "real_duties": int(df.real_duties.sum()),
                         "non_duties": int(df.non_duties.sum()), "real_uncovered": int(df.real_uncovered.sum())},
           "per_posting": per}
    (REPORT / "completeness_diag_result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "per_posting"}, indent=1))
    print(df.drop(columns=["sector"]).to_string(index=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"sample": cmd_sample, "score": cmd_score}[sys.argv[1]]()
