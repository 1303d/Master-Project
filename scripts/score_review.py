"""eval180: score Dhanush's verdicts on a blinded review sheet (pre-registered rules in data/eval/LOG.md).

  python scripts/score_review.py                                                  # v8 vs v9 (review_sample_150)
  python scripts/score_review.py --sheet data/eval/review/review_opus_vs_sonnet_BLIND.xlsx

The two sides come from `found_in` ("<side> only ..."), joined from the *_KEY.csv by row_id for a *_BLIND.xlsx sheet.
Per sector and overall, for each side: rows, correct, wrong, unsure, blank; wrong rate = wrong / (correct + wrong)
("unsure" and blank rows are not in the rate). D = wrong rate of side X - wrong rate of side Y (per rule below), with a
bootstrap 95% interval (10,000 resamples, seed 42) that resamples POSTINGS (all rows of a drawn posting come along;
overall = resampling postings within each sector, so sector sizes stay fixed). Then the pre-registered decision for
that pair is applied to overall D. Writes reports/eval180/score_review_<sheet>.md (counts only, no posting text).
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "data" / "eval" / "review"
N_BOOT, SEED = 10_000, 42


def rule_v8_v9(lo, hi, d):
    if lo > 0:
        return "choose v8 (overall CI for D lies entirely above 0)"
    if d > 0:
        return "CI includes 0 but leans toward v8 (D > 0): Dhanush reviews the remaining rows before deciding"
    return "choose v9 (overall CI for D is not entirely above 0, and D <= 0)"


def rule_haiku(lo, hi, d):
    return ("choose Sonnet (CI for Haiku wrong - Sonnet wrong lies entirely above 0)" if lo > 0 else
            "choose Haiku (CI for Haiku wrong - Sonnet wrong is not entirely above 0; tie goes to the cheaper model)")


def rule_opus(lo, hi, d):
    return ("choose Opus (CI for Sonnet wrong - Opus wrong lies entirely above 0)" if lo > 0 else
            "choose Sonnet (CI for Sonnet wrong - Opus wrong is not entirely above 0; tie goes to the cheaper model)")


# sides -> (X, Y, rule): D = wrong rate X - wrong rate Y
RULES = {frozenset({"v8", "v9"}): ("v9", "v8", rule_v8_v9),
         frozenset({"haiku", "sonnet"}): ("haiku", "sonnet", rule_haiku),
         frozenset({"opus", "sonnet"}): ("sonnet", "opus", rule_opus)}


def rates(df, sides):
    """Wrong rate per side on rows with a correct/wrong verdict."""
    out = []
    for p in sides:
        g = df[df.side == p]
        cw = g.verdict.isin(["correct", "wrong"]).sum()
        out.append((g.verdict == "wrong").sum() / cw if cw else np.nan)
    return out


def boot(df, sides, rng):
    """Bootstrap D over postings, stratified by sector so each sector keeps its posting count."""
    groups = {s: [g for _, g in d.groupby("posting_id")] for s, d in df.groupby("sector")}
    ds = []
    for _ in range(N_BOOT):
        parts = []
        for gs in groups.values():
            idx = rng.integers(0, len(gs), len(gs))
            parts += [gs[i] for i in idx]
        rx, ry = rates(pd.concat(parts), sides)
        if not (np.isnan(rx) or np.isnan(ry)):
            ds.append(rx - ry)
    return (np.percentile(ds, 2.5), np.percentile(ds, 97.5)) if ds else (np.nan, np.nan)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", type=Path, default=REVIEW / "review_sample_150_BLIND.xlsx")
    ap.add_argument("--key", type=Path, default=None,
                    help="row_id -> found_in, type (default for a *_BLIND.xlsx sheet: the matching *_KEY.csv)")
    a = ap.parse_args()
    df = pd.read_excel(a.sheet)
    if "found_in" not in df.columns:  # blinded sheet: sides come only from the key, joined by row_id
        key = a.key or a.sheet.with_name(a.sheet.stem.replace("_BLIND", "_KEY") + ".csv")
        k = pd.read_csv(key)
        df = df.merge(k, on="row_id", how="left", validate="one_to_one")
        if df.found_in.isna().any() or len(df) != len(k):
            raise SystemExit(f"row_id mismatch between {a.sheet.name} and {key.name}")
    df["side"] = df.found_in.str.extract(r"^(\w+)")[0]
    pair = frozenset(df.side.unique())
    if pair not in RULES:
        raise SystemExit(f"no pre-registered rule for sides {sorted(pair)}")
    X, Y, rule = RULES[pair]
    sides = (X, Y)
    df["verdict"] = df.verdict.fillna("").astype(str).str.strip().str.lower()
    bad = ~df.verdict.isin(["", "correct", "wrong", "unsure"])
    if bad.any():
        raise SystemExit(f"{bad.sum()} rows have a verdict other than correct / wrong / unsure: fix them first")
    rng = np.random.default_rng(SEED)
    rows = []
    dname = f"D = {X} - {Y}"
    for sec in sorted(df.sector.unique()) + ["All"]:
        d = df if sec == "All" else df[df.sector == sec]
        rx, ry = rates(d, sides)
        lo, hi = boot(d, sides, rng)
        row = {"sector": sec, "postings": d.posting_id.nunique()}
        for p in sorted(sides):
            g = d[d.side == p]
            row.update({f"{p} rows": len(g), f"{p} correct": (g.verdict == "correct").sum(),
                        f"{p} wrong": (g.verdict == "wrong").sum(), f"{p} unsure": (g.verdict == "unsure").sum(),
                        f"{p} blank": (g.verdict == "").sum()})
        row.update({f"{X} wrong rate": rx, f"{Y} wrong rate": ry, dname: rx - ry, "95% CI low": lo,
                    "95% CI high": hi})
        rows.append(row)
    t = pd.DataFrame(rows).set_index("sector")
    o = t.loc["All"]
    decision = "not enough verdicts to score" if np.isnan(o["95% CI low"]) else rule(o["95% CI low"],
                                                                                     o["95% CI high"], o[dname])
    blank = int(t.loc["All", [f"{p} blank" for p in sides]].sum())
    md = [f"# Review score: {a.sheet.name}", "",
          f"Wrong rate = wrong / (correct + wrong); unsure and blank rows are not in the rate. {dname} wrong rate; "
          f"bootstrap 95% CI over postings ({N_BOOT:,} resamples, seed {SEED}, stratified by sector).", "",
          t.round(3).to_markdown(), "",
          f"Blank verdicts: {blank}" + (" (score is PARTIAL)" if blank else ""), "",
          f"**Pre-registered decision (data/eval/LOG.md): {decision}**"]
    out = ROOT / "reports" / "eval180" / f"score_review_{a.sheet.stem}.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
