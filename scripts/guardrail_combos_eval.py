"""EXPLORATORY (adopt nothing): label-evidence guardrail and model combinations on existing dev outputs. No API calls.

    py scripts/guardrail_combos_eval.py

Gold v4 without model hints (dev only); scoring = src/evaluate.py (strict and lenient), unchanged.
Guardrail: an item passes if every content-word Porter stem of its label is among the stems of its evidence
(content words = lowercase words minus evaluate.FILLER and sklearn English stopwords); a `tool` item whose label
appears verbatim in its evidence always passes. G1 flag only (= base score); G2 trim label words not in the
evidence (drop the item if no content word remains); G3 evidence as label if it has <= 4 words, else G2.
Combinations (lenient matcher, one-to-one): union Qwen v8 + Mistral run 1 without near-duplicates; intersection;
2-of-3 vote over Mistral run 1, Mistral run 2, Qwen v8.
Writes reports/v8_dev_evaluation_2026-10-30/exploratory_guardrail_combos.md and exploratory_*.csv.
"""
import re
from collections import Counter
import sys
from pathlib import Path

import pandas as pd
from nltk.stem import PorterStemmer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate import FILLER, load_aliases, match, paired_bootstrap, prf, score  # noqa: E402
from v4_addendum import dev_gold, no_model_hints, table  # noqa: E402

OUT = ROOT / "reports" / "v8_dev_evaluation_2026-10-30"
G, P = ROOT / "data" / "gold", ROOT / "data" / "processed"
M1, M2 = "mistral-large-4-0_v8", "mistral-large-4-0_v8_r1"
HAIKU, QWEN = "claude-haiku-5-5_v8", "qwen_qwen3.8-27b_v8"
STEM = PorterStemmer().stem
NONCONTENT = set(FILLER) | set(ENGLISH_STOP_WORDS)


def words(text):
    return [w.strip("./") for w in re.sub(r"[^\w+#./ ]", " ", str(text).lower().replace("&", " and ")).split()]


def stems(text):
    return {STEM(w) for w in words(text) if w and w not in NONCONTENT}


def passes(label, evidence, typ):
    if typ == "tool" and str(label).strip().lower() in str(evidence).lower():
        return True
    return stems(label) <= stems(evidence)


def trim(label, evidence):
    """G2: keep label words whose stem is in the evidence (and filler/stopwords between them); None if no content word."""
    ev = stems(evidence)
    toks = str(label).split()
    keep = [t for t in toks if (w := words(t)) and (all(x in NONCONTENT for x in w) or all(STEM(x) in ev for x in w if x
                                                                                             not in NONCONTENT))]
    while keep and all(x in NONCONTENT for x in words(keep[0])):
        keep.pop(0)
    while keep and all(x in NONCONTENT for x in words(keep[-1])):
        keep.pop()
    return " ".join(keep) if any(x not in NONCONTENT for t in keep for x in words(t)) else None


def variant(df, v):
    out = []
    for r in df.itertuples():
        if r.ok or v == "G1":
            out.append((r.posting_id, r.skill))
        elif v == "G3" and len(str(r.evidence).split()) <= 4:
            out.append((r.posting_id, str(r.evidence).strip()))
        else:
            t = trim(r.skill, r.evidence)
            if t:
                out.append((r.posting_id, t))
    return pd.DataFrame(out, columns=["posting_id", "skill"]).groupby("posting_id").skill.apply(list).to_dict()


def lists(r):
    return pd.read_csv(P / f"statements_{r}.csv").groupby("posting_id").skill.apply(list).to_dict()


def minus_matched(a, b):
    """Items of a not matched (lenient, one-to-one) to b, and items of a matched to b."""
    left = Counter(match(a, b, True)[1])
    rest, hit = [], []
    for x in a:
        if left[x]:
            left[x] -= 1
            rest.append(x)
        else:
            hit.append(x)
    return rest, hit


def main():
    gold = no_model_hints(dev_gold(G / "gold_labels_v4_dev_proposed.csv"), pd.read_csv(G / "changes_v3_to_v4.csv"))[0]
    canon = load_aliases(ROOT / "config/skill_aliases_manual.csv")
    for r in [M1, M2, HAIKU, QWEN]:
        d = pd.read_csv(P / f"extraction_postings_{r}.csv")
        assert (d.status == "done").sum() == 50, f"{r}: not all 50 dev postings done"
    nmap = gold.set_index("posting_id").n

    def prf_row(name, pr):
        s = score(gold, pr, canon)[0]
        ps, rs, fs = prf(s.tp_strict.sum(), s.pred.sum(), s.gold.sum())
        pl, rl, fl = prf(s.tp_lenient.sum(), s.pred.sum(), s.gold.sum())
        return s, {"setup": name, "predicted": int(s.pred.sum()), "P_strict": ps, "R_strict": rs, "F1_strict": fs,
                   "P_lenient": pl, "R_lenient": rl, "F1_lenient": fl}

    # 3. guardrail
    rows, sc, flag = [], {}, []
    for r in [M1, HAIKU, QWEN]:
        t = pd.read_csv(P / f"typed_{r}.csv")
        st = pd.read_csv(P / f"statements_{r}.csv")
        assert len(t) == len(st), f"{r}: typed and statements differ"
        t["ok"] = [passes(a, b, c) for a, b, c in zip(t.skill, t.evidence, t.type)]
        flag.append({"run": r, "items": len(t), "flagged": int((~t.ok).sum()), "flagged_share": (~t.ok).mean()})
        if r == M1:
            smp = t[~t.ok].sample(min(20, (~t.ok).sum()), random_state=0)
            pd.DataFrame({"n": smp.posting_id.map(nmap), "label": smp.skill, "evidence": smp.evidence,
                          "type": smp.type}).to_csv(OUT / "exploratory_guardrail_flagged_mistral_20.csv", index=False)
        for v in ["G1", "G2", "G3"]:
            sc[r, v], row = prf_row(v, variant(t, v))
            rows.append({"run": r, **row})
    gs = pd.DataFrame(rows)
    rows = []
    for r in [M1, HAIKU, QWEN]:
        for v in ["G2", "G3"]:
            for col, m in [("tp_strict", "strict"), ("tp_lenient", "lenient")]:
                d, lo, hi = paired_bootstrap(sc[r, v], sc[r, "G1"], col, 2000)
                rows.append({"comparison": f"{r} {v} - base", "metric": m, "diff": d, "ci95_low": lo, "ci95_high": hi,
                             "contains_0": "yes" if lo <= 0 <= hi else "no"})
    for v in ["G1", "G2", "G3"]:
        for col, m in [("tp_strict", "strict"), ("tp_lenient", "lenient")]:
            d, lo, hi = paired_bootstrap(sc[M1, v], sc[HAIKU, v], col, 2000)
            rows.append({"comparison": f"Mistral {v} - Haiku {v}", "metric": m, "diff": d, "ci95_low": lo,
                         "ci95_high": hi, "contains_0": "yes" if lo <= 0 <= hi else "no"})
    gp = pd.DataFrame(rows)

    # 4. combinations
    m1, m2, q, hk = lists(M1), lists(M2), lists(QWEN), lists(HAIKU)
    ids = sorted(set(m1) | set(q) | set(m2))
    union = {p: m1.get(p, []) + minus_matched(q.get(p, []), m1.get(p, []))[0] for p in ids}
    inter = {p: minus_matched(m1.get(p, []), q.get(p, []))[1] for p in ids}
    vote = {}
    for p in ids:
        a, b, c = m1.get(p, []), m2.get(p, []), q.get(p, [])
        a_out, _ = minus_matched(a, b)  # M1 items without an M2 match
        keep = [x for x in a if x not in a_out] + minus_matched(a_out, c)[1]  # M1 in M2, or else in Qwen
        b_new, _ = minus_matched(b, a)  # M2 items not in M1: need Qwen
        vote[p] = keep + minus_matched(b_new, c)[1]
    rows, csc = [], {}
    for name, pr in [("Mistral run 1", m1), ("Haiku v8", hk), ("Qwen v8", q), ("(a) union Qwen + Mistral", union),
                     ("(b) intersection Qwen & Mistral", inter), ("(c) 2-of-3 vote M1, M2, Qwen", vote)]:
        csc[name], row = prf_row(name, pr)
        rows.append(row)
    cs = pd.DataFrame(rows)
    rows = []
    for name in ["(a) union Qwen + Mistral", "(b) intersection Qwen & Mistral", "(c) 2-of-3 vote M1, M2, Qwen"]:
        for base in ["Mistral run 1", "Haiku v8"]:
            for col, m in [("tp_strict", "strict"), ("tp_lenient", "lenient")]:
                d, lo, hi = paired_bootstrap(csc[name], csc[base], col, 2000)
                rows.append({"this": name, "baseline": base, "metric": m, "diff": d, "ci95_low": lo, "ci95_high": hi,
                             "contains_0": "yes" if lo <= 0 <= hi else "no"})
    cp = pd.DataFrame(rows)

    fl = pd.DataFrame(flag)
    for nm, df in [("guardrail_flags", fl), ("guardrail_scores", gs), ("guardrail_paired", gp),
                   ("combos_scores", cs), ("combos_paired", cp)]:
        df.to_csv(OUT / f"exploratory_{nm}.csv", index=False)
    md = ["# EXPLORATORY: label-evidence guardrail and model combinations (dev, 50 postings), 2026-11-05", "",
          "**Exploratory only: nothing here is adopted.** These ideas were chosen after many dev experiments, so any "
          "gain may be luck; a real test needs a rule written first and fresh postings. Gold v4 without model hints; "
          "`src/evaluate.py` unchanged; no API calls.", "",
          "## Guardrail: items flagged (label word stems not all in the evidence)", "", table(fl), "",
          "20 random flagged Mistral items: `exploratory_guardrail_flagged_mistral_20.csv`.", "",
          "## Guardrail scores (G1 = flag only = base)", "", table(gs), "",
          "## Guardrail paired bootstrap (2,000 draws)", "", table(gp), "",
          "## Combinations (lenient one-to-one matcher for near-duplicates)", "", table(cs), "",
          "## Combinations paired bootstrap (2,000 draws)", "", table(cp), ""]
    (OUT / "exploratory_guardrail_combos.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
