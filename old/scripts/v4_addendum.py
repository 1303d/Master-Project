"""Gold v4 (dev) rescore: addendum to the v8 dev report. No API calls; dev half only.

    py scripts/v4_addendum.py

Scores existing runs (Haiku v3, v8; Qwen v3, v8) against gold v2, v3-proposed and v4, plus v4 without the ADDs
that came from model review ("no model hints"). Scoring = src/evaluate.py functions, unchanged.
Writes reports/v8_dev_evaluation_2026-10-30/addendum_gold_v4.md and addendum_*.csv.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from evaluate import f1_of, load_aliases, match, norm, paired_bootstrap, prf, score, split  # noqa: E402

OUT = ROOT / "reports" / "v8_dev_evaluation_2026-10-30"
G = ROOT / "data" / "gold"
P = ROOT / "data" / "processed"
RUNS = ["claude-haiku-5-5_v3", "claude-haiku-5-5_v8", "qwen_qwen3.8-27b_v3", "qwen_qwen3.8-27b_v8"]


def dev_gold(path):
    g = pd.read_csv(path, encoding="utf-8-sig")
    halves = pd.read_csv(G / "gold_split.csv", encoding="utf-8-sig")
    g = g[g.posting_id.isin(halves.loc[halves.split == "dev", "posting_id"])].copy()  # never the test half
    g["sector_eval"] = g.posting_id.map(halves.set_index("posting_id").sector_eval)
    return g


def no_model_hints(v4, changes):
    """v4 without every ADD whose source starts with model_review (those came from Haiku false positives)."""
    drop = {(r.n, str(r.new_label).strip().lower()) for r in changes.itertuples()
            if r.action == "ADD" and str(r.source).startswith("model_review")}
    g = v4.copy()
    g["gold_skills"] = ["; ".join(x for x in split(s) if (n, x.strip().lower()) not in drop)
                        for n, s in zip(g.n, g.gold_skills)]
    return g, len(drop)


def table(df):
    df = df.copy()
    for c in df.columns:
        if df[c].dtype.kind == "f":
            df[c] = df[c].map(lambda v: f"{v:.3f}")
    return "\n".join(["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
                     + ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)])


def main():
    canon = load_aliases(ROOT / "config/skill_aliases_manual.csv")
    changes = pd.read_csv(G / "changes_v3_to_v4.csv")
    golds = {"v2": dev_gold(G / "gold_labels_v2.csv"), "v3_proposed": dev_gold(G / "gold_labels_v3_dev_proposed.csv"),
             "v4": dev_gold(G / "gold_labels_v4_dev_proposed.csv")}
    golds["v4_no_model_hints"], n_dropped = no_model_hints(golds["v4"], changes)
    preds = {r: pd.read_csv(P / f"statements_{r}.csv").groupby("posting_id").skill.apply(list).to_dict() for r in RUNS}
    for r in RUNS:
        d = pd.read_csv(P / f"extraction_postings_{r}.csv")
        assert (d.status == "done").sum() == 50, f"{r}: not all 50 dev postings done"

    scored, rows = {}, []
    for gname, g in golds.items():
        for r in RUNS:
            s = scored[r, gname] = score(g, preds[r], canon)[0]
            ps, rs, fs = prf(s.tp_strict.sum(), s.pred.sum(), s.gold.sum())
            pl, rl, fl = prf(s.tp_lenient.sum(), s.pred.sum(), s.gold.sum())
            rows.append({"gold": gname, "run": r, "gold_items": s.gold.sum(), "predicted": s.pred.sum(),
                         "P_strict": ps, "R_strict": rs, "F1_strict": fs, "P_lenient": pl, "R_lenient": rl,
                         "F1_lenient": fl, "F1_strict_alias": f1_of(s, "tp_alias")})
    main_t = pd.DataFrame(rows)
    main_t.to_csv(OUT / "addendum_v4_scores.csv", index=False)

    pairs = [("v4", "claude-haiku-5-5_v8", "claude-haiku-5-5_v3"), ("v4", "qwen_qwen3.8-27b_v8", "claude-haiku-5-5_v8"),
             ("v4_no_model_hints", "qwen_qwen3.8-27b_v8", "claude-haiku-5-5_v8")]
    rows = []
    for gname, cur, base in pairs:
        for col, label in [("tp_strict", "strict"), ("tp_lenient", "lenient")]:
            d, lo, hi = paired_bootstrap(scored[cur, gname], scored[base, gname], col, 2000)
            rows.append({"gold": gname, "this": cur, "baseline": base, "metric": label,
                         "baseline_F1": f1_of(scored[base, gname], col), "this_F1": f1_of(scored[cur, gname], col),
                         "diff": d, "ci95_low": lo, "ci95_high": hi, "contains_0": "yes" if lo <= 0 <= hi else "no"})
    paired = pd.DataFrame(rows)
    paired.to_csv(OUT / "addendum_v4_paired.csv", index=False)

    # independence: v4 labels split by v2 suggested_skills (bias_check.py reads gold_labels.csv only)
    v2 = golds["v2"].set_index("posting_id")
    rows = []
    for r in ["claude-haiku-5-5_v8", "qwen_qwen3.8-27b_v8"]:
        hit = {"accepted LLM suggestion": [0, 0], "human-added / rewritten / model-review": [0, 0]}
        for row in golds["v4"].itertuples():
            g = split(row.gold_skills)
            _, other, _ = match(g, split(v2.loc[row.posting_id, "suggested_skills"]), lenient=False)
            acc = [x for x in g if x not in other]
            for part, items in zip(hit, (acc, other)):
                hit[part][0] += match(items, preds[r].get(row.posting_id, []), True)[0]
                hit[part][1] += len(items)
        rows += [{"run": r, "gold_part": k, "items": n, "recall_lenient": h / n} for k, (h, n) in hit.items()]
    ind = pd.DataFrame(rows)
    ind.to_csv(OUT / "addendum_v4_independence.csv", index=False)

    cc = changes.groupby(["action", "source"]).size().reset_index(name="count")
    md = ["# Addendum: gold v4 (dev) rescore, 2026-11-04", "",
          "Dev half only (50 postings). No API calls. Scoring = `src/evaluate.py`, unchanged; sectors from "
          "`gold_split.csv`; aliases `config/skill_aliases_manual.csv`.", "",
          "**Gold v4 provenance:** the 77 v3 -> v4 changes were proposed by Claude and GPT and approved by Dhanush; "
          "they were **not labelled independently** (`human_verified` = \"approved, not independently labelled\"). "
          "18 items stay open (`data/gold/still_open_after_v4.csv`).", "",
          "**Not done: Haiku re-runs at temperature 0 (`v3_t0`, `v8_t0`).** (1) The Anthropic key in `.env` returns "
          "401 invalid x-api-key. (2) Even with a key, Claude Haiku 5.5 rejects non-default sampling values (400), "
          "and the installed SDK (1.16) has no `temperature` argument. The Haiku rows below are the existing "
          "default-sampling runs (v3, v8 from 2026-10-29/30).", "",
          "## Change counts (v3 -> v4)", "", table(cc), "",
          f"v4 without model hints drops {n_dropped} ADD labels whose source is model_review.", "",
          "## Scores (runs x gold versions)", "", table(main_t), "",
          "## Paired bootstrap (2,000 draws, same 50 postings)", "", table(paired), "",
          "## Independence (v4 labels split by v2 `suggested_skills`, lenient recall)", "",
          "`src/bias_check.py` reads only `gold_labels.csv` (v1) and has no gold option, so it cannot run on v4 "
          "unchanged; this table does the same split on v4. Model-review ADDs fall in the second part.", "",
          table(ind), ""]
    (OUT / "addendum_gold_v4.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
