"""Score the eval25 task extraction run against the frozen reference labels (OFFLINE; no API). Scorer: task_scoring_v2.

  python scripts/score_tasks.py score            # refuses unless every guard below holds

Guards (each one stops the run):
  1. labels file sha256 == the frozen reference manifest (data/eval/task_gold/locked/label_manifest_reference_v1.json)
  2. src/task_scoring.py + this file sha256 == the execution manifest (scoring frozen before live extraction)
  3. the run folder is the eval25 folder (never the pilot / smoke one)
  4. every one of the 25 eval postings is collected (status done / no_tasks): no partial scoring
  5. every output row carries the frozen gate version
Output: data/eval/task_scoring/<scoring_version>_<run folder>/results.json (never overwritten).
"""
from __future__ import annotations

import argparse, hashlib, json, sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import task_extraction as TE  # noqa: E402
import task_scoring as SC  # noqa: E402

REF_MANIFEST = ROOT / "data/eval/task_gold/locked/label_manifest_reference_v1.json"
EXEC_MANIFEST = ROOT / "data/task_extraction/eval25_execution_manifest_v2.json"   # scorer v2 (v1 superseded)
OUT_ROOT = ROOT / "data/eval/task_scoring"
SCORING_FILES = ("src/task_scoring.py", "scripts/score_tasks.py")
DONE = ("done", "no_tasks")


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------- guards
def check_labels(labels: Path, ref_manifest: Path) -> dict:
    m = json.loads(ref_manifest.read_text(encoding="utf-8"))
    if sha(labels) != m["sha256"]:
        sys.exit(f"STOP: {labels} sha256 differs from the frozen reference {m['sha256'][:12]}")
    return m


def check_scoring_frozen(exec_manifest: Path, root: Path = ROOT) -> dict:
    if not exec_manifest.exists():
        sys.exit(f"STOP: no execution manifest {exec_manifest}: scoring is not frozen")
    m = json.loads(exec_manifest.read_text(encoding="utf-8"))
    want = m["scoring"]["code_sha256"]
    bad = [f for f in SCORING_FILES if want.get(f) != sha(root / f)]
    if bad:
        sys.exit(f"STOP: scoring code changed since freezing: {bad}")
    if m["scoring"]["scoring_version"] != SC.SCORING_VERSION:
        sys.exit("STOP: scoring_version differs from the execution manifest")
    return m


def check_run_complete(run_dir: Path, eval_ids: list[str], gate_version: str) -> pd.DataFrame:
    if not run_dir.name.endswith("_eval25"):
        sys.exit(f"STOP: {run_dir} is not an eval25 run folder")
    st_f, ts_f = run_dir / "posting_status.csv", run_dir / "task_statements.csv"
    if not st_f.exists() or not ts_f.exists():
        sys.exit("STOP: run outputs missing: collect first")
    st = pd.read_csv(st_f, dtype=str, keep_default_na=False)
    if sorted(st.posting_id) != sorted(eval_ids):
        sys.exit("STOP: posting_status does not list exactly the eval postings")
    open_ = st[~st.status.isin(DONE)]
    if len(open_):
        sys.exit(f"STOP: {len(open_)} postings not collected ({open_.status.value_counts().to_dict()}): "
                 "no partial scoring")
    ts = pd.read_csv(ts_f, dtype=str, keep_default_na=False)
    if len(ts) and set(ts.gate_version) != {gate_version}:
        sys.exit(f"STOP: gate versions {set(ts.gate_version)} != frozen {gate_version}")
    if set(ts.posting_id) - set(eval_ids):
        sys.exit("STOP: outputs contain postings outside the eval set")
    return ts


# ---------------------------------------------------------------- loading
def load_gold(labels: Path, texts: dict[str, str]) -> dict[str, dict]:
    """{posting_id: {gold_status, golds}} from the labelling workbook; evidence must be exact."""
    from openpyxl import load_workbook
    wb = load_workbook(labels, read_only=True)
    out = {}
    for n in [x for x in wb.sheetnames if x[:1] == "E" and x[1:].isdigit()]:
        v = list(wb[n].iter_rows(values_only=True))
        pid, status = v[0][1], v[2][1]
        golds = []
        for r, row in enumerate(v[7:], 8):
            row = list(row) + [None] * 7
            task = str(row[1]).strip() if row[1] not in (None, "") else ""
            if not task:
                continue
            ev = str(row[2] or "")
            loc = TE.locate_evidence(texts[pid], ev)
            if loc["match_type"] != "exact":
                sys.exit(f"STOP: {n}!C{r} gold evidence is not exact ({loc['match_type']})")
            golds.append(SC.Item(id=f"{n}:B{r}", task=task, spans=[(s, s + len(ev)) for s in loc["all_starts"]],
                                 section=str(row[3] or ""), responsibility=str(row[4] or ""),
                                 unsure=str(row[5] or "").strip() == "y"))
        if status == "complete_no_tasks" and golds:
            sys.exit(f"STOP: {n} is complete_no_tasks but has rows")
        out[pid] = {"gold_status": status, "golds": golds}
    return out


def load_preds(ts: pd.DataFrame) -> dict[str, list]:
    out = {}
    for r in ts.itertuples():
        try:
            s, e = int(r.evidence_start), int(r.evidence_end)
        except ValueError:
            s, e = -1, -1
        starts = [int(x) for x in str(r.all_starts).split(";") if x.strip().lstrip("-").isdigit()] or [s]
        spans = [(a, a + (e - s)) for a in starts if a >= 0 and e > s]
        out.setdefault(r.posting_id, []).append(SC.Item(id=r.task_statement_id, task=r.task, spans=spans,
                                                        section=r.section, responsibility=r.responsibility,
                                                        status=r.status))
    return out


def build(labels: Path, ts: pd.DataFrame, postings: pd.DataFrame) -> list[dict]:
    texts = dict(zip(postings.posting_id, postings.description))
    gold, preds = load_gold(labels, texts), load_preds(ts)
    if sorted(gold) != sorted(texts):
        sys.exit("STOP: label sheets do not cover exactly the eval postings")
    return [{"posting_id": p.posting_id, "sector": p.sector, "text": p.description,
             "gold_status": gold[p.posting_id]["gold_status"], "golds": gold[p.posting_id]["golds"],
             "preds": preds.get(p.posting_id, [])} for p in postings.itertuples()]


# ---------------------------------------------------------------- command
def score(a):
    import extract_tasks as X
    ref = check_labels(a.labels, REF_MANIFEST)
    exe = check_scoring_frozen(EXEC_MANIFEST)
    if exe["labels"]["sha256"] != ref["sha256"]:
        sys.exit("STOP: execution manifest is linked to a different label version")
    if X.verify_eval():
        sys.exit("STOP: frozen evaluation config changed")
    postings = X.eval_postings()
    run_dir = a.run_dir or X.runner(X.MODEL, "eval25").run_dir
    ts = check_run_complete(run_dir, list(postings.posting_id), TE.GATE_VERSION)
    out = OUT_ROOT / f"{SC.SCORING_VERSION}_{run_dir.name}"
    if out.exists():
        sys.exit(f"STOP: {out} exists: results are never overwritten")
    res = SC.score_all(build(a.labels, ts, postings))
    out.mkdir(parents=True)
    (out / "results.json").write_text(json.dumps({
        "scoring_version": SC.SCORING_VERSION, "labels_sha256": ref["sha256"], "run_dir": str(run_dir),
        "task_statements_sha256": sha(run_dir / "task_statements.csv"),
        "scoring_code_sha256": {f: sha(ROOT / f) for f in SCORING_FILES}, "results": res}, indent=1, default=str),
        encoding="utf-8")
    for r in res:
        m = r["micro"]
        print(f"{r['policy']:11s} {r['view']:8s} {r['mode']:7s} P {m['precision']} R {m['recall']} F1 {m['f1']}")
    print(f"-> {out / 'results.json'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score")
    s.add_argument("--labels", type=Path, default=ROOT / "data/eval/task_gold/locked/task_gold_eval25_reference_v1.xlsx")
    s.add_argument("--run-dir", type=Path)
    a = ap.parse_args()
    if a.cmd == "score":
        score(a)


if __name__ == "__main__":
    main()
