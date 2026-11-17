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


def rule_v9a(lo, hi, d):
    return ("choose v9 (CI for the net benefit of v9a lies entirely below 0)" if hi < 0 else
            "choose v9a (CI for the net benefit of v9a is not entirely below 0; ties go to v9a)")


# consistent-difference rows (v9 only, v9a only) from reports/eval180/consistency_v9_vs_v9a.md; "All" = the
# pre-registered 535 / 346. Sector rows use their own counts (information only; the decision uses "All").
N_ONLY_V9A = {"All": (535, 346), "AI/Data": (177, 100), "IT": (181, 134), "Legal": (177, 112)}


def diff(wx, wy, sec):
    return wx - wy


def net_v9a(w1, w2, sec):
    """Net benefit of v9a: n1*(2*w1 - 1) + n2*(1 - 2*w2); w1 = wrong share v9-only, w2 = wrong share v9a-only."""
    n1, n2 = N_ONLY_V9A[sec]
    return n1 * (2 * w1 - 1) + n2 * (1 - 2 * w2)


# sides -> (X, Y, rule, statistic, name): statistic(wrong rate X, wrong rate Y, sector)
RULES = {frozenset({"v8", "v9"}): ("v9", "v8", rule_v8_v9, diff, "D = v9 - v8"),
         frozenset({"haiku", "sonnet"}): ("haiku", "sonnet", rule_haiku, diff, "D = haiku - sonnet"),
         frozenset({"opus", "sonnet"}): ("sonnet", "opus", rule_opus, diff, "D = sonnet - opus"),
         frozenset({"v9", "v9a"}): ("v9", "v9a", rule_v9a, net_v9a, "net benefit of v9a")}


def rates(df, sides):
    """Wrong rate per side on rows with a correct/wrong verdict."""
    out = []
    for p in sides:
        g = df[df.side == p]
        cw = g.verdict.isin(["correct", "wrong"]).sum()
        out.append((g.verdict == "wrong").sum() / cw if cw else np.nan)
    return out


def boot(df, sides, rng, stat, sec):
    """Bootstrap the statistic over postings, stratified by sector so each sector keeps its posting count."""
    groups = {s: [g for _, g in d.groupby("posting_id")] for s, d in df.groupby("sector")}
    ds = []
    for _ in range(N_BOOT):
        parts = []
        for gs in groups.values():
            idx = rng.integers(0, len(gs), len(gs))
            parts += [gs[i] for i in idx]
        rx, ry = rates(pd.concat(parts), sides)
        if not (np.isnan(rx) or np.isnan(ry)):
            ds.append(stat(rx, ry, sec))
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
    X, Y, rule, stat, dname = RULES[pair]
    sides = (X, Y)
    df["verdict"] = df.verdict.fillna("").astype(str).str.strip().str.lower()
    bad = ~df.verdict.isin(["", "correct", "wrong", "unsure"])
    if bad.any():
        raise SystemExit(f"{bad.sum()} rows have a verdict other than correct / wrong / unsure: fix them first")
    rng = np.random.default_rng(SEED)
    rows = []
    for sec in sorted(df.sector.unique()) + ["All"]:
        d = df if sec == "All" else df[df.sector == sec]
        rx, ry = rates(d, sides)
        lo, hi = boot(d, sides, rng, stat, sec)
        row = {"sector": sec, "postings": d.posting_id.nunique()}
        for p in sorted(sides):
            g = d[d.side == p]
            row.update({f"{p} rows": len(g), f"{p} correct": (g.verdict == "correct").sum(),
                        f"{p} wrong": (g.verdict == "wrong").sum(), f"{p} unsure": (g.verdict == "unsure").sum(),
                        f"{p} blank": (g.verdict == "").sum()})
        row.update({f"{X} wrong rate": rx, f"{Y} wrong rate": ry, dname: stat(rx, ry, sec), "95% CI low": lo,
                    "95% CI high": hi})
        rows.append(row)
    t = pd.DataFrame(rows).set_index("sector")
    o = t.loc["All"]
    decision = "not enough verdicts to score" if np.isnan(o["95% CI low"]) else rule(o["95% CI low"],
                                                                                     o["95% CI high"], o[dname])
    blank = int(t.loc["All", [f"{p} blank" for p in sides]].sum())
    md = [f"# Review score: {a.sheet.name}", "",
          f"Wrong rate = wrong / (correct + wrong); unsure and blank rows are not in the rate. Statistic: {dname}; "
          f"bootstrap 95% CI over postings ({N_BOOT:,} resamples, seed {SEED}, stratified by sector).", "",
          t.round(3).to_markdown(), "",
          f"Blank verdicts: {blank}" + (" (score is PARTIAL)" if blank else ""), "",
          f"**Pre-registered decision (data/eval/LOG.md): {decision}**"]
    out = ROOT / "reports" / "eval180" / f"score_review_{a.sheet.stem}.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
