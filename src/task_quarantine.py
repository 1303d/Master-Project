"""Quarantine for held-out task-extraction outputs (prepared 2026-12-03; not used by any run yet).

When the full 2,000-posting run happens, outputs for the TEST postings (eval25 sheets E14-E25) and the 30 SURPRISE
postings (data/eval/surprise_30.csv) must not be readable by the scorer or by reports until
  (1) the test labels exist: every sheet E14-E25 in the gold workbook has a counted status
      (complete_with_tasks / complete_no_tasks), and
  (2) the scorer's --test-run is used once: the scorer v3 test log has no earlier test run, and this quarantine has
      not been opened before (its own open log is empty).

How:
- split(rows): quarantined posting ids never go into task_statements.csv / posting_status.csv (the files scorer v3 and
  every report read); they are sealed instead.
- seal(): the rows go to <root>/<run>/task_statements.sealed (gzip-compressed CSV, NOT a .csv / .gz name, so neither
  pandas nor a glob for task_statements.csv picks it up) + a manifest with its sha256.
- open_sealed(): the only reader. It checks (1) and (2), checks the sha256, writes one line to the open log, and
  returns the rows. A second call refuses.
- Live runs (scripts/extract_tasks_v3.py): quarantined ids use their own run folder and request cache under <root>, so
  their model answers are not in the shared cache either.
Scorer v3 (frozen) cannot be changed; its own test_guard already refuses E14-E25 sheets without --test-run.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
QUARANTINE_ROOT = ROOT / "data/quarantine"
TEST_SHEETS = tuple(f"E{i:02d}" for i in range(14, 26))
COUNTED = ("complete_with_tasks", "complete_no_tasks")
SURPRISE = Path(r"C:\master\data\eval\surprise_30.csv")
SEALED_NAME = "task_statements.sealed"


class QuarantineClosed(RuntimeError):
    pass


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def label_order(eval_ids: list[str]) -> list[str]:
    """E01..E25 order of the blind eval25 workbook (extract_tasks.label_sheets_eval, seed task_eval25_label_order)."""
    return sorted(eval_ids, key=lambda x: _sha(f"task_eval25_label_order|{x}".encode()))


def test_posting_ids(eval_ids: list[str]) -> list[str]:
    return label_order(eval_ids)[13:25]                    # E14-E25


def quarantined_ids(eval_ids: list[str], surprise_ids: list[str]) -> set[str]:
    return set(test_posting_ids(eval_ids)) | set(surprise_ids)


def default_ids() -> set[str]:
    e = pd.read_csv(ROOT / "data/task_extraction/eval_25.csv", dtype=str).posting_id.tolist()
    s = pd.read_csv(SURPRISE, dtype=str, encoding="utf-8-sig").posting_id.tolist() if SURPRISE.exists() else []
    if not s:
        raise QuarantineClosed(f"{SURPRISE} not found: cannot tell which postings to quarantine; refusing")
    return quarantined_ids(e, s)


def split(rows: pd.DataFrame, ids: set[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(open rows, quarantined rows) by posting_id."""
    q = rows.posting_id.isin(ids)
    return rows[~q].reset_index(drop=True), rows[q].reset_index(drop=True)


def seal(rows: pd.DataFrame, run_name: str, root: Path = QUARANTINE_ROOT) -> Path | None:
    if rows.empty:
        return None
    d = root / run_name
    d.mkdir(parents=True, exist_ok=True)
    data = gzip.compress(rows.to_csv(index=False).encode("utf-8"), mtime=0)
    (d / SEALED_NAME).write_bytes(data)
    (d / "manifest.json").write_text(json.dumps({"sealed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                                 "rows": len(rows), "postings": int(rows.posting_id.nunique()),
                                                 "sha256": _sha(data)}, indent=1), encoding="utf-8")
    return d / SEALED_NAME


def labels_exist(gold: Path) -> list[str]:
    """Problems that block opening: a test sheet missing or not counted."""
    from openpyxl import load_workbook
    wb = load_workbook(gold, read_only=True, data_only=True)
    bad = []
    for n in TEST_SHEETS:
        if n not in wb.sheetnames:
            bad.append(f"{n} missing")
            continue
        rows = list(wb[n].iter_rows(min_row=3, max_row=3, values_only=True))
        status = str(rows[0][1] if rows and len(rows[0]) > 1 else "").strip()
        if status not in COUNTED:
            bad.append(f"{n} status {status!r}")
    return bad


def open_sealed(run_name: str, gold: Path, test_run: bool, test_log: Path, root: Path = QUARANTINE_ROOT
                ) -> pd.DataFrame:
    if not test_run:
        raise QuarantineClosed("quarantined outputs open only for the test run (--test-run)")
    bad = labels_exist(gold)
    if bad:
        raise QuarantineClosed(f"test labels not complete ({len(bad)} problems, e.g. {bad[:3]}): refusing")
    if test_log.exists() and test_log.read_text(encoding="utf-8").strip():
        raise QuarantineClosed(f"{test_log} already has a test run: the test set is scored once; refusing")
    d = root / run_name
    opened = d / "opened.jsonl"
    if opened.exists() and opened.read_text(encoding="utf-8").strip():
        raise QuarantineClosed(f"{d} was opened before ({opened}); refusing a second open")
    data = (d / SEALED_NAME).read_bytes()
    want = json.loads((d / "manifest.json").read_text(encoding="utf-8"))["sha256"]
    if _sha(data) != want:
        raise QuarantineClosed(f"{d / SEALED_NAME} changed since sealing (sha256): refusing")
    with open(opened, "ab") as f:
        f.write((json.dumps({"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             "gold_sha256": _sha(Path(gold).read_bytes())}) + "\n").encode("utf-8"))
    return pd.read_csv(io.BytesIO(gzip.decompress(data)), dtype=str, keep_default_na=False)


def is_quarantine_path(p: Path, root: Path = QUARANTINE_ROOT) -> bool:
    try:
        Path(p).resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False
