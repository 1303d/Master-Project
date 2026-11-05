"""Free-tier models on prompt v8 (dev): Gemini 3.8 Flash and GPT-OSS 120B vs Haiku v8 and Qwen v8.

    py scripts/free_models_eval.py

Gold v4 and v4 without model hints (dev only); scoring = src/evaluate.py; rule in free_models_decision_rule.md.
Refuses to score a run that has not finished all 50 dev postings. Writes
reports/v8_dev_evaluation_2026-10-30/free_models_result.md and free_models_*.csv.
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate import f1_of, load_aliases, paired_bootstrap, prf, score  # noqa: E402
from v4_addendum import dev_gold, no_model_hints, table  # noqa: E402

OUT = ROOT / "reports" / "v8_dev_evaluation_2026-10-30"
G, P = ROOT / "data" / "gold", ROOT / "data" / "processed"
HAIKU, QWEN = "claude-haiku-5-5_v8", "qwen_qwen3.8-27b_v8"
FREE = {"gemini-3.8-flash_v8": "gemini-3.8-flash (Google AI Studio)", "openai_gpt-oss-120b_v8": "openai/gpt-oss-120b (Groq)",
        "mistral-large-4-0_v8": "mistral-large-4-0 (Mistral La Plateforme)"}
LIMITS = {"qwen_qwen3.8-27b_v8": OUT / "groq_limits_headers.json", "openai_gpt-oss-120b_v8": OUT / "groq_limits_gpt-oss-120b.json",
          "mistral-large-4-0_v8": OUT / "mistral_limits_headers.json"}
OBSERVED_TPD = 258_123  # Groq tokens in 24 h before Qwen's long 429s (v8 report, section 9)


def finished(r):
    f = P / f"extraction_postings_{r}.csv"
    return f.exists() and (pd.read_csv(f).status == "done").sum() == 50


def main():
    global FREE
    skipped = {r: FREE[r] for r in FREE if not finished(r)}  # never score a partial run
    FREE = {r: v for r, v in FREE.items() if r not in skipped}
    runs = [HAIKU, QWEN] + list(FREE)
    for r in runs:
        d = pd.read_csv(P / f"extraction_postings_{r}.csv")
        assert (d.status == "done").sum() == 50, f"{r}: not all 50 dev postings done; do not score"
    canon = load_aliases(ROOT / "config/skill_aliases_manual.csv")
    v4 = dev_gold(G / "gold_labels_v4_dev_proposed.csv")
    golds = {"v4": v4, "v4_no_model_hints": no_model_hints(v4, pd.read_csv(G / "changes_v3_to_v4.csv"))[0]}
    preds = {r: pd.read_csv(P / f"statements_{r}.csv").groupby("posting_id").skill.apply(list).to_dict() for r in runs}
    sc, rows = {}, []
    for gname, g in golds.items():
        for r in runs:
            s = sc[r, gname] = score(g, preds[r], canon)[0]
            ps, rs, fs = prf(s.tp_strict.sum(), s.pred.sum(), s.gold.sum())
            pl, rl, fl = prf(s.tp_lenient.sum(), s.pred.sum(), s.gold.sum())
            rows.append({"gold": gname, "run": r, "predicted": s.pred.sum(), "P_strict": ps, "R_strict": rs,
                         "F1_strict": fs, "P_lenient": pl, "R_lenient": rl, "F1_lenient": fl})
    scores = pd.DataFrame(rows)
    rows = []
    for gname in golds:
        for r in FREE:
            for base in (HAIKU, QWEN):
                for col, label in [("tp_strict", "strict"), ("tp_lenient", "lenient")]:
                    d, lo, hi = paired_bootstrap(sc[r, gname], sc[base, gname], col, 2000)
                    rows.append({"gold": gname, "this": r, "baseline": base, "metric": label, "diff": d,
                                 "ci95_low": lo, "ci95_high": hi, "contains_0": "yes" if lo <= 0 <= hi else "no"})
    paired = pd.DataFrame(rows)

    rows = []
    for r in [QWEN] + list(FREE):
        e = pd.read_csv(P / f"extraction_postings_{r}.csv")
        t = e.tokens_in + e.tokens_out
        lim = json.loads(LIMITS[r].read_text()) if r in LIMITS else {}
        rpd = int(lim.get("x-ratelimit-limit-requests", 0)) or None  # Groq: per day; Mistral exposes per minute only
        tpm = int(lim.get("x-ratelimit-limit-tokens") or lim.get("x-ratelimit-limit-tokens-minute") or 0) or None
        rows.append({"run": r, "tokens_in_mean": e.tokens_in.mean(), "tokens_out_mean": e.tokens_out.mean(),
                     "tokens_total_mean": t.mean(), "tokens_2000": round(t.mean() * 2000),
                     "requests_per_day": rpd or "not in headers", "tokens_per_min": tpm or "-",
                     "days_at_tokens_per_min": round(t.mean() * 2000 / (tpm * 1440), 2) if tpm else "",
                     "days_by_requests": round(2000 / rpd, 1) if rpd else "",
                     "days_at_observed_groq_TPD": round(t.mean() * 2000 / OBSERVED_TPD, 1) if "groq" in lim.get("model", "groq")
                     and "mistral" not in r else ""})
    tok = pd.DataFrame(rows)

    # pre-registered rule, on v4 without model hints, strict
    g = "v4_no_model_hints"
    f1 = scores[scores.gold == g].set_index("run").F1_strict
    vs_h = paired[(paired.gold == g) & (paired.baseline == HAIKU) & (paired.metric == "strict")].set_index("this")
    ok = [r for r in FREE if vs_h.loc[r, "contains_0"] == "yes"]
    if ok:
        pick = max(ok, key=lambda r: f1[r])
        verdict = f"{pick} is as good as Haiku v8 (interval contains 0)" + ("; both qualify, higher F1" if len(ok) > 1 else "")
    else:
        pick = max(list(FREE) + [QWEN], key=lambda r: f1[r])
        verdict = f"no free model reaches Haiku; best free model = {pick} (unless the professor approves Haiku)"
    for name, df in [("scores", scores), ("paired", paired), ("tokens", tok)]:
        df.to_csv(OUT / f"free_models_{name}.csv", index=False)
    md = ["# Free-tier models on prompt v8 (dev, 50 postings), 2026-11-04", "",
          "Rule: `free_models_decision_rule.md` (written before the runs). Gemini free tier: inputs may be used by "
          "Google to improve its products (public job postings only). Quotas are per project.", "",
          *([f"**Not scored (not all 50 dev postings done):** {', '.join(skipped)}. See the run notes below.", ""]
            if skipped else []),
          "## Scores", "", table(scores), "", "## Paired bootstrap (2,000 draws; this - baseline)", "", table(paired), "",
          "## Tokens and limits", "", table(tok), "", "## Decision (pre-registered rule)", "", f"**{verdict}.**", ""]
    (OUT / "free_models_result.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
