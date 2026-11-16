"""eval180: score Dhanush's verdicts on a v8 vs v9 review sheet (pre-registered rule in data/eval/LOG.md).

  python scripts/score_review.py                                   # blinded sheet review_sample_150_BLIND.xlsx + its _KEY.csv
  python scripts/score_review.py --sheet data/eval/review/consistent_v8_vs_v9.xlsx

Per sector and overall, for each prompt: rows, correct, wrong, unsure, blank; wrong rate = wrong / (correct + wrong)
("unsure" and blank rows are not in the rate). D = v9 wrong rate - v8 wrong rate, with a bootstrap 95% interval
(10,000 resamples, seed 42) that resamples POSTINGS (all rows of a drawn posting come along; overall = resampling
postings within each sector, so sector sizes stay fixed). Then the pre-registered decision is applied to overall D.
Writes reports/eval180/score_review_<sheet>.md (counts only, no posting text).
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "data" / "eval" / "review"
N_BOOT, SEED = 10_000, 42


def rates(df):
    """(v8 wrong rate, v9 wrong rate) on rows with a correct/wrong verdict."""
    out = []
    for p in ("v8", "v9"):
        g = df[df.prompt == p]
        cw = g.verdict.isin(["correct", "wrong"]).sum()
        out.append((g.verdict == "wrong").sum() / cw if cw else np.nan)
    return out


def boot(df, strata, rng):
    """Bootstrap D over postings, stratified by `strata` (sector) so each sector keeps its posting count."""
    groups = {s: [g for _, g in d.groupby("posting_id")] for s, d in df.groupby(strata)}
    ds = []
    for _ in range(N_BOOT):
        parts = []
        for gs in groups.values():
            idx = rng.integers(0, len(gs), len(gs))
            parts += [gs[i] for i in idx]
        r8, r9 = rates(pd.concat(parts))
        if not (np.isnan(r8) or np.isnan(r9)):
            ds.append(r9 - r8)
    return (np.percentile(ds, 2.5), np.percentile(ds, 97.5)) if ds else (np.nan, np.nan)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", type=Path, default=REVIEW / "review_sample_150_BLIND.xlsx")
    ap.add_argument("--key", type=Path, default=None,
                    help="row_id -> found_in, type (default for a *_BLIND.xlsx sheet: the matching *_KEY.csv)")
    a = ap.parse_args()
    df = pd.read_excel(a.sheet)
    if "found_in" not in df.columns:  # blinded sheet: prompts come only from the key, joined by row_id
        key = a.key or a.sheet.with_name(a.sheet.stem.replace("_BLIND", "_KEY") + ".csv")
        k = pd.read_csv(key)
        df = df.merge(k, on="row_id", how="left", validate="one_to_one")
        if df.found_in.isna().any() or len(df) != len(k):
            raise SystemExit(f"row_id mismatch between {a.sheet.name} and {key.name}")
    df["prompt"] = df.found_in.str.extract(r"^(v8|v9)")[0]
    df["verdict"] = df.verdict.fillna("").astype(str).str.strip().str.lower()
    bad = ~df.verdict.isin(["", "correct", "wrong", "unsure"])
    if bad.any():
        raise SystemExit(f"{bad.sum()} rows have a verdict other than correct / wrong / unsure: fix them first")
    rng = np.random.default_rng(SEED)
    rows = []
    for sec in sorted(df.sector.unique()) + ["All"]:
        d = df if sec == "All" else df[df.sector == sec]
        r8, r9 = rates(d)
        lo, hi = boot(d, "sector", rng)
        row = {"sector": sec, "postings": d.posting_id.nunique()}
        for p in ("v8", "v9"):
            g = d[d.prompt == p]
            row.update({f"{p} rows": len(g), f"{p} correct": (g.verdict == "correct").sum(),
                        f"{p} wrong": (g.verdict == "wrong").sum(), f"{p} unsure": (g.verdict == "unsure").sum(),
                        f"{p} blank": (g.verdict == "").sum()})
        row.update({"v8 wrong rate": r8, "v9 wrong rate": r9, "D = v9 - v8": r9 - r8, "95% CI low": lo,
                    "95% CI high": hi})
        rows.append(row)
    t = pd.DataFrame(rows).set_index("sector")
    o = t.loc["All"]
    if np.isnan(o["95% CI low"]):
        decision = "not enough verdicts to score"
    elif o["95% CI low"] > 0:
        decision = "choose v8 (overall CI for D lies entirely above 0)"
    elif o["D = v9 - v8"] > 0:
        decision = "CI includes 0 but leans toward v8 (D > 0): Dhanush reviews the remaining rows before deciding"
    else:
        decision = "choose v9 (overall CI for D is not entirely above 0, and D <= 0)"
    blank = int(t.loc["All", ["v8 blank", "v9 blank"]].sum())
    md = [f"# Review score: {a.sheet.name}", "",
          "Wrong rate = wrong / (correct + wrong); unsure and blank rows are not in the rate. D = v9 - v8 wrong rate; "
          f"bootstrap 95% CI over postings ({N_BOOT:,} resamples, seed {SEED}, stratified by sector).", "",
          t.round(3).to_markdown(), "",
          f"Blank verdicts: {blank}" + (" (score is PARTIAL)" if blank else ""), "",
          f"**Pre-registered decision (data/eval/LOG.md): {decision}**"]
    out = ROOT / "reports" / "eval180" / f"score_review_{a.sheet.stem}.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
