"""Blank TEST gold workbook (2026-12-03): data/eval/task_gold/task_gold_TEST_blank.xlsx (local only: posting text).

Built from the R1-R20 template layout: how_to, index, CODEBOOK_R1_R20, E14-E25 (copied as they are, all
not_started), then S01-S30 = the 30 skill-surprise postings in surprise_30.csv row order (already masked by
make_surprise_split.py with gold_tool.hide_contacts), and a sources sheet. The E01-E13 sheets and their label logs
are NOT copied (blind labelling). data/eval/FROZEN.txt forbids extraction runs on the surprise postings; this builds
a labelling sheet only, with no model call. Refuses to overwrite an existing file.

  python scripts/make_test_workbook.py
"""
from __future__ import annotations

import hashlib, shutil, sys
from copy import copy
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "data/eval/task_gold/task_gold_E01_E13_R1_R20_template.xlsx"
OUT = ROOT / "data/eval/task_gold/task_gold_TEST_blank.xlsx"
SURPRISE = Path(r"C:\master\data\eval\surprise_30.csv")
FROZEN = ROOT / "data/eval/FROZEN.txt"
DOWNLOADS = Path.home() / "Downloads"
KEEP = ("how_to", "index", "CODEBOOK_R1_R20") + tuple(f"E{i}" for i in range(14, 26))
TASK_ROWS = (8, 67)


def build(template: Path = TEMPLATE, surprise: Path = SURPRISE, out: Path = OUT) -> Path:
    if out.exists():
        sys.exit(f"STOP: {out} exists; not overwritten")
    s = pd.read_csv(surprise, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    if len(s) != 30 or s.posting_id.duplicated().any():
        sys.exit(f"STOP: {surprise} must have 30 unique postings")
    wb = load_workbook(template)
    for n in list(wb.sheetnames):
        if n not in KEEP:
            del wb[n]
    for n in KEEP[3:]:
        if wb[n]["B3"].value != "not_started" or any(r[1] for r in wb[n].iter_rows(min_row=TASK_ROWS[0],
                                                                                     values_only=True)):
            sys.exit(f"STOP: template sheet {n} is not blank")
    base = wb["E14"]
    for i, r in enumerate(s.itertuples(), 1):
        ws = wb.copy_worksheet(base)
        ws.title = f"S{i:02d}"
        ws["B1"], ws["D1"], ws["F1"], ws["B2"] = r.posting_id, r.sector, r.role_group, r.title
        ws["B3"], ws["D3"], ws["F3"] = "not_started", None, None
        ws["A5"] = r.description
        for row in ws.iter_rows(min_row=TASK_ROWS[0], max_row=TASK_ROWS[1], min_col=2):
            for c in row:
                c.value = None
        for dv in base.data_validations.dataValidation:
            ws.add_data_validation(copy(dv))
    src = wb.create_sheet("sources")
    src.append(["sheet", "posting_id", "sector", "role_group", "title", "source file", "source row", "split"])
    for i, r in enumerate(s.itertuples(), 1):
        src.append([f"S{i:02d}", r.posting_id, r.sector, r.role_group, r.title, "data/eval/surprise_30.csv", i, r.split])
    src.append([])
    src.append(["surprise_30.csv sha256", hashlib.sha256(surprise.read_bytes()).hexdigest()])
    src.append(["E14-E25", "copied from task_gold_E01_E13_R1_R20_template.xlsx (eval_25 label order)"])
    ix = wb["index"]
    ix.delete_rows(2, ix.max_row)
    sheets = [n for n in wb.sheetnames if n[0] in "ES" and n[1:].isdigit()]
    for n in sheets:
        w = wb[n]
        ix.append([n, w["B1"].value, w["D1"].value, w["F1"].value, w["B2"].value, f"='{n}'!B3",
                   f"=COUNTA('{n}'!B{TASK_ROWS[0]}:B{TASK_ROWS[1]})", f"='{n}'!D3"])
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    print(FROZEN.read_text(encoding="utf-8"))
    out = build()
    shutil.copy2(out, DOWNLOADS / out.name)
    wb = load_workbook(out, read_only=True)
    print("written", out, "and copied to", DOWNLOADS / out.name)
    print("sheets:", wb.sheetnames)


if __name__ == "__main__":
    main()
