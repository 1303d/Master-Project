"""Compare Opus vs Qwen ONLY on postings both models completed. Run after evaluate_outputs.py for both models.

    .venv/bin/python reports/it_ai_data_validation/2026-11-15_1218/scripts/compare_models.py

Inputs: results_qwen/, results_opus/ (extraction_results.jsonl, extraction_scores_per_posting.csv)
Outputs (comparison/): scores_common.csv (pooled P/R/F1 per source x expectation x sector, both models),
per_posting_common.csv (per-posting F1 and which model is higher), quality_common.csv (evidence / flag rates),
skill_overlap_common.csv (agreement between the two models' skill lists, strict matching).
Real postings are scored against HUMAN gold; synthetic postings against AI-REVIEWED expectations (Claude).
"""
import json
import sys
from pathlib import Path

import pandas as pd

AUDIT = Path(__file__).resolve().parents[1]
ROOT = AUDIT.parents[2]
sys.path.insert(0, str(ROOT / "src"))
from evaluate import match, prf  # noqa: E402

OUT = AUDIT / "comparison"
OUT.mkdir(exist_ok=True)
MODELS = {"qwen": "qwen/qwen3.8-27b", "opus": "claude-opus-5-5"}


def load(m):
    res = {json.loads(l)["posting_id"]: json.loads(l)
           for l in (AUDIT / f"results_{m}" / "extraction_results.jsonl").read_text(encoding="utf-8").splitlines()}
    sc = pd.read_csv(AUDIT / f"results_{m}" / "extraction_scores_per_posting.csv")
    return res, sc


def f1(tp, pred, gold):
    return prf(tp, pred, gold)[2]


def main():
    data = {m: load(m) for m in MODELS}
    done = {m: {pid for pid, r in data[m][0].items() if "model_output" in r} for m in MODELS}
    common = sorted(done["qwen"] & done["opus"])
    only = {m: sorted(done[m] - set(common)) for m in MODELS}
    info = {"common_postings": common, "n_common": len(common), "completed_only_by": only}
    (OUT / "common_postings.json").write_text(json.dumps(info, indent=1), encoding="utf-8")

    # pooled scores on common postings
    rows, per = [], []
    for m, (res, sc) in data.items():
        s = sc[sc.posting_id.isin(common)]
        for (src, exp, sector), g in s.groupby(["source", "expectation", "sector"]):
            ps, rs, fs = prf(g.tp_strict.sum(), g.pred.sum(), g.gold.sum())
            pl, rl, fl = prf(g.tp_lenient.sum(), g.pred.sum(), g.gold.sum())
            rows.append({"model": MODELS[m], "source": src, "expectation": exp, "sector": sector, "postings": len(g),
                         "gold_items": int(g.gold.sum()), "pred_items": int(g.pred.sum()),
                         "P_strict": round(ps, 3), "R_strict": round(rs, 3), "F1_strict": round(fs, 3),
                         "P_lenient": round(pl, 3), "R_lenient": round(rl, 3), "F1_lenient": round(fl, 3),
                         "excluded_hits": int(g.excluded_hits.sum()) if "excluded_hits" in g and g.excluded_hits.notna().any() else None})
    pd.DataFrame(rows).sort_values(["source", "expectation", "sector", "model"]).to_csv(OUT / "scores_common.csv", index=False)

    # per posting (primary expectation only: gold v2 for real, AI-reviewed for synthetic)
    q, o = data["qwen"][1], data["opus"][1]
    prim = lambda d: d[d.expectation.isin(["v2 (human; primary)", "AI-reviewed (Claude)"])].set_index("posting_id")
    q, o = prim(q), prim(o)
    for pid in common:
        a, b = q.loc[pid], o.loc[pid]
        fa, fb = f1(a.tp_strict, a.pred, a.gold), f1(b.tp_strict, b.pred, b.gold)
        la, lb = f1(a.tp_lenient, a.pred, a.gold), f1(b.tp_lenient, b.pred, b.gold)
        per.append({"posting_id": pid, "sector": a.sector, "source": a.source, "expectation": a.expectation,
                    "gold_items": int(a.gold), "qwen_pred": int(a.pred), "opus_pred": int(b.pred),
                    "qwen_F1_strict": round(fa, 3), "opus_F1_strict": round(fb, 3),
                    "qwen_F1_lenient": round(la, 3), "opus_F1_lenient": round(lb, 3),
                    "higher_strict": "opus" if fb > fa else "qwen" if fa > fb else "tie"})
    pd.DataFrame(per).to_csv(OUT / "per_posting_common.csv", index=False)

    # output quality on common postings
    qual, overlap = [], []
    for m, (res, _) in data.items():
        for pid in common:
            r = res[pid]
            items = r["items"]
            fl = lambda key: sum(any(f.startswith(key) for f in it["flags"]) for it in items)
            qual.append({"model": MODELS[m], "posting_id": pid, "sector": r["sector"], "source": r["source"],
                         "items": len(items), "structure_valid": r["structure"]["valid"],
                         "evidence_exact": sum(it["evidence_exact"] for it in items),
                         "duplicates": fl("duplicate_of"), "trait": fl("rule5_trait"), "certification": fl("rule5_certification"),
                         "degree_years": fl("rule5_degree"), "filler": fl("rule2_filler"), "over_4_words": fl("rule2_longer"),
                         "name_not_in_posting": fl("skill_name_not_fully"),
                         "ref_exact": sum(it["reference_match"] == "exact" for it in items),
                         "ref_normalised": sum(it["reference_match"] == "normalised" for it in items),
                         "ref_possible_alias": sum(it["reference_match"] == "possible alias" for it in items),
                         "ref_unmatched": sum(it["reference_match"] == "unmatched" for it in items),
                         "tokens_in": (r.get("tokens") or {}).get("in"), "tokens_out": (r.get("tokens") or {}).get("out")})
    for pid in common:
        a = [it["skill"] for it in data["qwen"][0][pid]["items"]]
        b = [it["skill"] for it in data["opus"][0][pid]["items"]]
        tp, only_q, only_o = match(a, b, lenient=False)
        overlap.append({"posting_id": pid, "sector": data["qwen"][0][pid]["sector"], "source": data["qwen"][0][pid]["source"],
                        "qwen_items": len(a), "opus_items": len(b), "shared_strict": tp,
                        "only_qwen": "; ".join(only_q), "only_opus": "; ".join(only_o)})
    qd = pd.DataFrame(qual)
    qd.to_csv(OUT / "quality_common.csv", index=False)
    pd.DataFrame(overlap).to_csv(OUT / "skill_overlap_common.csv", index=False)

    print(json.dumps(info))
    print(pd.DataFrame(rows).sort_values(["source", "expectation", "sector", "model"])
          [["model", "source", "expectation", "sector", "postings", "gold_items", "pred_items", "P_strict", "R_strict",
            "F1_strict", "P_lenient", "R_lenient", "F1_lenient", "excluded_hits"]].to_string(index=False))
    agg = qd.groupby(["model", "source", "sector"])[[c for c in qd.columns if c not in
                                                     ("model", "posting_id", "sector", "source", "structure_valid")]].sum()
    print(agg.to_string())
    print(pd.DataFrame(per).groupby(["source", "sector", "higher_strict"]).size().to_string())


if __name__ == "__main__":
    main()
