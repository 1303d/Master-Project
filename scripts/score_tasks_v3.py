"""Score extractor tasks against gold with task scorer v3 (OFFLINE; no API). Rules: docs/task_scoring_rules_v3.md.

  python scripts/score_tasks_v3.py verify                                   # fails if a frozen hash differs
  python scripts/score_tasks_v3.py score --gold G.xlsx --pred task_statements.csv
  python scripts/score_tasks_v3.py score --gold G.xlsx --self-check --include-in-progress   # gold vs itself

Status rules: only sheets with B3 = complete_with_tasks / complete_no_tasks count. --include-in-progress adds
in_progress sheets (tuning only): every output is then labelled "TUNING - not a test score". Sheets E14-E25
(test set) are refused unless --test-run is given; each test run is appended to TEST_LOG.
Output: data/eval/task_scoring/v3/<utc time>[_TUNING|_TEST]/ (results.json, per_posting.csv); never overwritten.
"""
from __future__ import annotations

import argparse, datetime as dt, hashlib, json, re, sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import task_scoring_v3 as SV  # noqa: E402

MANIFEST = ROOT / "data/task_extraction/task_scoring_v3_manifest.json"
FROZEN_FILES = ("src/task_scoring_v3.py", "scripts/score_tasks_v3.py", "docs/task_scoring_rules_v3.md")
TEST_LOG = ROOT / "data/task_extraction/task_scoring_v3_test_log.jsonl"
OUT_ROOT = ROOT / "data/eval/task_scoring/v3"
MAIN_POSTINGS = Path(r"C:\master\data\batch\batch3s_2000.csv")   # same source as verify-eval; nothing copied


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def library_versions() -> dict:
    import numpy, openpyxl, platform
    out = {"python": platform.python_version(), "numpy": numpy.__version__, "pandas": pd.__version__,
           "openpyxl": openpyxl.__version__}
    try:
        import scipy
        out["scipy"] = scipy.__version__
    except ImportError:
        out["scipy"] = None
    return out


def frozen_values() -> dict:
    return {"scoring_version": SV.SCORING_VERSION, "overlap_min": SV.OVERLAP_MIN, "locate_types": list(SV.LOCATE_TYPES),
            "bootstrap_n": SV.BOOT_N, "bootstrap_seed": SV.BOOT_SEED, "ci": SV.CI,
            "counted_statuses": list(SV.COUNTED_STATUSES), "tuning_statuses": list(SV.TUNING_STATUSES),
            "test_sheets": list(SV.TEST_SHEETS), "kept_statuses": list(SV.KEPT_STATUSES),
            "lemmatiser": "rule (no spaCy): irregular table + strip -ies/-ied/-ing/-ed/-s, undouble, drop final e",
            "assignment": "Hungarian (scipy.optimize.linear_sum_assignment); greedy fallback without scipy"}


# ---------------------------------------------------------------- freeze / verify
def freeze(manifest: Path = MANIFEST, root: Path = ROOT) -> dict:
    if manifest.exists():
        sys.exit(f"STOP: {manifest} exists; a frozen manifest is never overwritten (new version = new file)")
    m = {"frozen": dt.date.today().isoformat(), "files_sha256": {f: sha(root / f) for f in FROZEN_FILES},
         **frozen_values(), "libraries": library_versions()}
    manifest.write_bytes((json.dumps(m, indent=2) + "\n").encode("utf-8"))
    return m


def verify(manifest: Path = MANIFEST, root: Path = ROOT) -> list[str]:
    """Problems that block scoring: a file hash or a frozen value differs. Library differences are warnings."""
    if not manifest.exists():
        return [f"no manifest {manifest}: scorer v3 is not frozen"]
    m = json.loads(manifest.read_text(encoding="utf-8"))
    bad = [f"{f}: sha256 differs from the manifest" for f, h in m["files_sha256"].items() if sha(root / f) != h]
    bad += [f"frozen value {k} differs" for k, v in frozen_values().items() if m.get(k) != v]
    for k, v in library_versions().items():
        if m["libraries"].get(k) != v:
            print(f"warning: {k} {v} != manifest {m['libraries'].get(k)}")
    return bad


# ---------------------------------------------------------------- loading
def task_index(value, fallback: int) -> int:
    """Column A as stored (number or text, e.g. 3, 3.0, "3"); the row order when it is empty or not a number."""
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return fallback


def load_gold(path: Path, texts: dict[str, str], include_in_progress: bool) -> tuple[list[dict], list]:
    """Counted sheets -> [{sheet, posting_id, gold_status, golds}], plus skipped (sheet, status) pairs.
    Columns read: A task_index (tie-break order only), B task, C evidence, D section, E responsibility, F unsure.
    Every other column (G notes, H rules applied, I gpt_index, ...) is ignored."""
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    out, skipped = [], []
    for n in sorted(x for x in wb.sheetnames if re.fullmatch(r"E\d+", x)):
        v = [list(r) + [None] * 7 for r in wb[n].iter_rows(values_only=True)]
        pid, status = str(v[0][1] or "").strip(), str(v[2][1] or "").strip()
        if not SV.counted(status, include_in_progress):
            skipped.append((n, status))
            continue
        if pid not in texts:
            sys.exit(f"STOP: {n}!B1 posting {pid!r} has no posting text")
        golds, none = [], False
        for r, row in enumerate(v[7:], 8):
            task = str(row[1]).strip() if row[1] not in (None, "") else ""
            first = str(row[0] or "").strip().upper() == "NONE" or task.upper() == "NONE"
            if r == 8 and first:
                none = True
                continue
            if not task:
                continue
            golds.append(SV.Item(id=f"{n}:B{r}", task=task, spans=SV.gold_spans(texts[pid], str(row[2] or "")),
                                 section=str(row[3] or ""), responsibility=str(row[4] or ""),
                                 unsure=str(row[5] or "").strip().lower(), index=task_index(row[0], r),
                                 evidence=str(row[2] or "")))
        if (none or status == "complete_no_tasks") and golds:
            sys.exit(f"STOP: {n} says no tasks (NONE / complete_no_tasks) but has task rows")
        if status == "complete_with_tasks" and not golds:
            sys.exit(f"STOP: {n} is complete_with_tasks but has no task rows")
        out.append({"sheet": n, "posting_id": pid, "gold_status": "NONE" if none else status, "golds": golds})
    return out, skipped


def load_preds(ts: pd.DataFrame, texts: dict[str, str]) -> tuple[dict[str, list], dict]:
    """task_statements.csv (src/task_extraction.ROW_COLUMNS) -> kept rows as Items, located again from the model's
    evidence with the gate's locate logic. Rows of other statuses are counted, not scored."""
    out, info = {}, {"rows": len(ts), "not_kept": ts[~ts.status.isin(SV.KEPT_STATUSES)].status.value_counts().to_dict()}
    for k, r in enumerate(ts[ts.status.isin(SV.KEPT_STATUSES)].itertuples()):
        if r.posting_id not in texts:
            continue
        ev = r.evidence_model or r.evidence_text
        spans, _ = SV.pred_spans(texts[r.posting_id], ev)
        out.setdefault(r.posting_id, []).append(SV.Item(id=r.task_statement_id, task=r.task, spans=spans,
                                                        section=r.section, responsibility=r.responsibility, index=k,
                                                        evidence=ev))
    return out, info


def self_preds(sheets: list[dict], texts: dict[str, str]) -> dict[str, list]:
    """Gold rows as extractor rows (smoke check): evidence goes through the extractor's locate path."""
    out = {}
    for s in sheets:
        t = texts[s["posting_id"]]
        out[s["posting_id"]] = [SV.Item(id=f"self:{g.id}", task=g.task, spans=SV.pred_spans(t, g.evidence)[0],
                                        section=g.section, responsibility=g.responsibility, index=g.index,
                                        evidence=g.evidence) for g in s["golds"]]
    return out


# ---------------------------------------------------------------- run
def run(gold: Path, texts: dict[str, str], sectors: dict[str, str], ts: pd.DataFrame | None = None,
        self_check: bool = False, include_in_progress: bool = False, test_run: bool = False,
        test_log: Path = TEST_LOG, pred_path: Path | None = None) -> dict:
    if test_run and include_in_progress:
        sys.exit("STOP: --test-run cannot be combined with --include-in-progress")
    sheets, skipped = load_gold(gold, texts, include_in_progress)
    SV.test_guard([s["sheet"] for s in sheets], test_run)
    if self_check:
        preds, pinfo = self_preds(sheets, texts), {"self_check": True}
    else:
        preds, pinfo = load_preds(ts, texts)
    res = SV.score([{**s, "sector": sectors.get(s["posting_id"], ""), "preds": preds.get(s["posting_id"], [])}
                    for s in sheets])
    res.update({"label": SV.TUNING_LABEL if include_in_progress else ("TEST RUN" if test_run else "scored"),
                "gold_file": Path(gold).name, "gold_sha256": sha(gold), "skipped_sheets": skipped,
                "pred_info": pinfo, "pred_file": Path(pred_path).name if pred_path else None,
                "pred_sha256": sha(pred_path) if pred_path else None,
                "preds_outside_scored_postings": sum(len(v) for k, v in preds.items()
                                                     if k not in {s["posting_id"] for s in sheets})})
    if test_run:
        prev = sum(1 for _ in open(test_log, encoding="utf-8")) if test_log.exists() else 0
        if prev:
            print(f"WARNING: the test set has already been scored {prev} time(s); see {test_log}")
        row = {"utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "gold_sha256": res["gold_sha256"],
               "pred_sha256": res["pred_sha256"], "sheets": [s["sheet"] for s in sheets],
               "strict_f1": res["micro"]["strict"]["f1"], "lenient_f1": res["micro"]["lenient"]["f1"]}
        with open(test_log, "ab") as f:
            f.write((json.dumps(row) + "\n").encode("utf-8"))
    return res


def write(res: dict, out_root: Path = OUT_ROOT) -> Path:
    tag = {"TUNING - not a test score": "_TUNING", "TEST RUN": "_TEST"}.get(res["label"], "")
    out = out_root / (dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + tag)
    out.mkdir(parents=True, exist_ok=False)
    (out / "results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    cols = ["posting_id", "sheet", "sector", "gold_status"] + list(SV.SUM_KEYS)
    pd.DataFrame([{"label": res["label"], **{c: r[c] for c in cols},
                   "strict_f1": r["strict"]["f1"], "lenient_f1": r["lenient"]["f1"]} for r in res["per_posting"]]
                 ).to_csv(out / "per_posting.csv", index=False)
    return out


def postings_texts(postings: Path) -> tuple[dict, dict]:
    import extract_tasks as X
    X.POSTINGS = postings
    p = X.eval_postings()          # checks the frozen eval set and every text hash
    return dict(zip(p.posting_id, p.description)), dict(zip(p.posting_id, p.sector))


def summary(res: dict) -> str:
    m, ci = res["micro"], res["ci95"]
    head = f"=== {res['label']} ===" if res["label"] != "scored" else "=== task scorer v3 ==="
    lines = [head, f"postings {res['n_postings']} | gold {m['n_gold']} | extractor {m['n_pred']}"]
    for k in ("strict", "lenient"):
        lines.append(f"{k:8s} P {m[k]['precision']} R {m[k]['recall']} F1 {m[k]['f1']} "
                     f"(95% CI F1 {ci.get(k + '_f1')})")
    lines += [f"recall on unsure=n gold: strict {m['recall_sure_strict']} lenient {m['recall_sure_lenient']}",
              f"on strict matches: responsibility {m['responsibility_accuracy']} section {m['section_accuracy']}",
              f"NONE postings {res['none_postings']['n']} {res['none_postings']['sheets']}: "
              f"extractor tasks on them {res['none_postings']['extractor_tasks_on_them']}",
              f"unlocatable gold {m['gold_unlocatable']} extractor {m['pred_unlocatable']} | "
              f"duplicates gold {m['gold_duplicates']} extractor {m['pred_duplicates']}",
              "per posting: " + ", ".join(f"{r['sheet']}={r['n_gold']}" for r in res["per_posting"])]
    if res["label"] != "scored":
        lines.append(head)
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify")
    sub.add_parser("freeze")
    s = sub.add_parser("score")
    s.add_argument("--gold", type=Path, required=True)
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--pred", type=Path, help="task_statements.csv from src/task_extraction.py")
    g.add_argument("--self-check", action="store_true", help="score the gold against itself")
    s.add_argument("--include-in-progress", action="store_true")
    s.add_argument("--test-run", action="store_true")
    s.add_argument("--postings", type=Path,
                   default=ROOT / "data/batch/batch3s_2000.csv" if (ROOT / "data/batch/batch3s_2000.csv").exists()
                   else MAIN_POSTINGS)
    a = ap.parse_args()
    if a.cmd == "freeze":
        print(json.dumps(freeze(), indent=2))
        return
    bad = verify()
    if bad:
        sys.exit("STOP: " + "; ".join(bad))
    if a.cmd == "verify":
        print("verify OK: every frozen hash and value matches", MANIFEST.name)
        return
    texts, sectors = postings_texts(a.postings)
    ts = None if a.self_check else pd.read_csv(a.pred, dtype=str, keep_default_na=False)
    res = run(a.gold, texts, sectors, ts, a.self_check, a.include_in_progress, a.test_run, pred_path=a.pred)
    out = write(res)
    print(summary(res))
    print("written:", out)


if __name__ == "__main__":
    main()
