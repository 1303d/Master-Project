"""eval180: blinded review sample from a consistent-difference sheet (output of consistency.py).

  python scripts/make_blind_sheet.py data/eval/review/consistent_v9_vs_v9a.xlsx --name v9_vs_v9a

Rows with a non-empty possible_same are left out (near-matches). Per sector and side (found_in): PER_SIDE rows
(seed 42; all rows if fewer). Rows shuffled (seed 7), row_id R001... Writes (gitignored):
  data/eval/review/review_<name>_BLIND.xlsx   no found_in / type columns; verdict dropdown correct / wrong / unsure
  data/eval/review/review_<name>_KEY.csv      row_id -> found_in, type (Dhanush does not open it)
"""
import argparse
from pathlib import Path

import pandas as pd

from consistency import write_sheet

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "eval" / "review"
COLS = ["row_id", "sector", "posting_id", "title", "item", "evidence", "context", "possible_same", "verdict", "note"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet", type=Path)
    ap.add_argument("--name", required=True)
    ap.add_argument("--per-side", type=int, default=15)
    a = ap.parse_args()
    d = pd.read_excel(a.sheet).fillna({"possible_same": ""})
    d = d[d.possible_same.astype(str).str.strip() == ""]
    s = pd.concat(g.sample(n=min(a.per_side, len(g)), random_state=42) for _, g in d.groupby(["sector", "found_in"]))
    s = s.sample(frac=1, random_state=7).reset_index(drop=True)
    s["row_id"] = [f"R{i:03d}" for i in range(1, len(s) + 1)]
    s["verdict"], s["note"] = "", ""
    write_sheet(s.to_dict("records"), COLS, OUT / f"review_{a.name}_BLIND.xlsx", verdict_col="verdict")
    s[["row_id", "found_in", "type"]].to_csv(OUT / f"review_{a.name}_KEY.csv", index=False)
    print(f"{len(s)} rows -> review_{a.name}_BLIND.xlsx (+ _KEY.csv)")
    print(s.groupby(["sector", "found_in"]).size().to_string())


if __name__ == "__main__":
    main()
