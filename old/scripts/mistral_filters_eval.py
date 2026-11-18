"""Mistral v8 precision fixes on dev: three output filters and two-run agreement (rule: mistral_filters_decision_rule.md).

    py scripts/mistral_filters_eval.py

Needs finished runs mistral-large-4-0_v8 and mistral-large-4-0_v8_r1 (all 50 dev postings). No API calls.
Gold v4 without model hints (dev only); scoring = src/evaluate.py. Writes
reports/v8_dev_evaluation_2026-10-30/mistral_filters_result.md, mistral_filters_*.csv.
"""
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from dev_diagnosis import DUTY_OBJ, SETTING, TRAIT  # noqa: E402
from evaluate import load_aliases, match, norm, paired_bootstrap, prf, score  # noqa: E402
from link_reference import link, reference  # noqa: E402
from miss_zones import locate, segments  # noqa: E402
from v4_addendum import dev_gold, no_model_hints, table  # noqa: E402

OUT = ROOT / "reports" / "v8_dev_evaluation_2026-10-30"
G, P = ROOT / "data" / "gold", ROOT / "data" / "processed"
BASE, REP = "mistral-large-4-0_v8", "mistral-large-4-0_v8_r1"
OTHERS = ["claude-haiku-5-5_v8", "qwen_qwen3.8-27b_v8"]

# F2: company / benefits / EEO text (heading of the segment, or cue words in the segment itself)
OFF_HEAD = re.compile(r"^about (?!you|the role|the job|the position|this role)|who we are|our (company|mission|story|culture|values)"
                      r"|company (overview|description)|benefits|perks|what we offer|we offer|compensation|why (join|work)"
                      r"|equal opportunity|eeo", re.I)
OFF_CUE = re.compile(r"equal (employment )?opportunity|\beeo\b|affirmative action|without regard to|regardless of (race|sex|age)"
                     r"|reasonable accommodation|veteran status|e-verify|401\(?k\)?|paid time off|\bpto\b|health insurance"
                     r"|dental|vision insurance|tuition reimbursement|(salary|pay) range|benefits (include|package)"
                     r"|is a leading|we are a (leading|global)|founded in", re.I)


def rule_examples():
    """Quoted examples in prompt v8 rules 9-11 (rule 10: only the part before its 'Include ...' exception)."""
    text = (ROOT / "prompts" / "skill_extraction_v8.txt").read_text(encoding="utf-8").splitlines()
    out = {}
    for line in text:
        m = re.match(r"\s*(9|10|11)\.\s", line)
        if m:
            part = line.split("Include a field only")[0]
            for q in re.findall(r'"([^"]+)"', part):
                out[norm(q)] = m[1]
    return out


def find_segments(skill, evidence, segs):
    """Every segment holding the evidence as whole words ("Excel" not in "excellence"); else the best located one."""
    ev = str(evidence).strip()
    if ev and ev != "nan":
        pat = re.compile(r"(?<!\w)" + re.escape(ev[:60]) + r"(?!\w)", re.I)
        hits = [(s, head) for s, head in segs if pat.search(s)]
        if hits:
            return hits
    s, head, _ = locate(skill, segs)
    return [(s, head)] if s is not None else []


WINDOW = 150  # characters on each side; some postings are one long line, so a whole segment is too wide


def off_zone(skill, evidence, segs):
    """True only when every place the evidence appears is company / benefits / EEO text: its heading says so,
    or a cue word sits within WINDOW characters of it."""
    hits = find_segments(skill, evidence, segs)
    ev = str(evidence).strip()
    pat = re.compile(r"(?<!\w)" + re.escape(ev[:60]) + r"(?!\w)", re.I) if ev and ev != "nan" else None

    def off(s, head):
        if OFF_HEAD.search(head or ""):
            return True
        spots = [m.span() for m in pat.finditer(s)] if pat else []
        if not spots:  # located by skill words, not by evidence: use the segment start
            spots = [(0, 0)]
        def piece(a, b):  # the window, cut at bullet marks so a neighbouring bullet does not count
            left, right = s[max(0, a - WINDOW): a], s[b: b + WINDOW]
            return re.split(r"[•·▪]", left)[-1] + s[a:b] + re.split(r"[•·▪]", right)[0]
        return all(OFF_CUE.search(piece(a, b)) for a, b in spots)

    return bool(hits) and all(off(s, head) for s, head in hits)


def agree(base, rep):
    """Items of base that the repeat run also produced (strict one-to-one); base wording kept."""
    gone = Counter(match(base, rep, False)[1])
    keep = []
    for x in base:
        if gone[x]:
            gone[x] -= 1
        else:
            keep.append(x)
    return keep


def violation(x, traits, ex):
    n, low = norm(x), x.strip().lower()
    if low in TRAIT or low in traits:
        return "trait"
    if ex.get(n) == "11" or re.search(r"(revenue|business|sales) growth|profitability|operational efficiency|safety culture"
                                      r"|customer satisfaction", low):
        return "business outcome"
    if ex.get(n) == "10" or SETTING.search(x):
        return "setting / industry"
    if ex.get(n) == "9" or (len(n) <= 3 and DUTY_OBJ.search(x)):
        return "routine duty object"
    return ""


def main():
    st = {r: pd.read_csv(P / f"statements_{r}.csv") for r in [BASE, REP] + OTHERS}
    for r in st:
        d = pd.read_csv(P / f"extraction_postings_{r}.csv")
        assert (d.status == "done").sum() == 50, f"{r}: not all 50 dev postings done; do not score"
    canon = load_aliases(ROOT / "config/skill_aliases_manual.csv")
    gold = no_model_hints(dev_gold(G / "gold_labels_v4_dev_proposed.csv"), pd.read_csv(G / "changes_v3_to_v4.csv"))[0]
    posts = pd.read_csv(G / "gold_postings_dev.csv", encoding="utf-8-sig").set_index("posting_id").description
    segs = {pid: segments(str(t)) for pid, t in posts.items()}
    ex = rule_examples()

    allskills = sorted({s.strip().lower() for d in st.values() for s in d.skill})
    links = link(allskills, reference(), 0.85, 0.88)  # link_reference.py defaults
    traits = set(links.loc[links.verdict == "trait", "skill"])

    b = st[BASE]
    b["f_trait"] = b.skill.str.strip().str.lower().isin(traits)
    b["f_zone"] = [off_zone(s, e, segs.get(p, [])) for s, e, p in zip(b.skill, b.evidence, b.posting_id)]
    b["f_rule"] = b.skill.map(lambda s: norm(s) in ex)
    b[["posting_id", "skill", "evidence", "f_trait", "f_zone", "f_rule"]].query("f_trait or f_zone or f_rule").to_csv(
        OUT / "mistral_filters_dropped.csv", index=False)

    def lists(df):
        return df.groupby("posting_id").skill.apply(list).to_dict()

    rep = lists(st[REP])
    base_l = lists(b)
    variants = {
        BASE: base_l,
        "F1 trait": lists(b[~b.f_trait]),
        "F2 zone": lists(b[~b.f_zone]),
        "F3 rule-list": lists(b[~b.f_rule]),
        "F123": lists(b[~(b.f_trait | b.f_zone | b.f_rule)]),
        "A agree": {p: agree(v, rep.get(p, [])) for p, v in base_l.items()},
    }
    f123 = lists(b[~(b.f_trait | b.f_zone | b.f_rule)])
    variants["A+F123"] = {p: agree(f123.get(p, []), rep.get(p, [])) for p in base_l}
    for r in [REP] + OTHERS:
        variants[r] = lists(st[r])

    sc, rows = {}, []
    for name, pr in variants.items():
        s = sc[name] = score(gold, pr, canon)[0]
        ps, rs, fs = prf(s.tp_strict.sum(), s.pred.sum(), s.gold.sum())
        items = [x for v in pr.values() for x in v]
        cats = Counter(violation(x, traits, ex) for x in items)
        rows.append({"variant": name, "predicted": len(items), "P_strict": ps, "R_strict": rs, "F1_strict": fs,
                     "rule_violation_share": (len(items) - cats[""]) / len(items),
                     **{f"viol_{k.split()[0]}": cats[k] for k in ["trait", "setting / industry", "business outcome",
                                                                    "routine duty object"]}})
    res = pd.DataFrame(rows)
    pb = sc[BASE]
    p0, r0 = res.set_index("variant").loc[BASE, ["P_strict", "R_strict"]]
    rows = []
    for name in ["F1 trait", "F2 zone", "F3 rule-list", "F123", "A agree", "A+F123"]:
        d, lo, hi = paired_bootstrap(sc[name], pb, "tp_strict", 2000)
        v = res.set_index("variant").loc[name]
        ok = v.P_strict - p0 >= 0.03 and r0 - v.R_strict <= 0.02
        rows.append({"variant": name, "dP": v.P_strict - p0, "dR": v.R_strict - r0, "dF1": d,
                     "F1_ci95_low": lo, "F1_ci95_high": hi, "passes_rule": "yes" if ok else "no"})
    dec = pd.DataFrame(rows)
    passed = dec[dec.passes_rule == "yes"]
    if len(passed):
        pick = res[res.variant.isin(passed.variant)].sort_values("F1_strict").variant.iloc[-1]
        verdict = f"adopt {pick} (passes the rule" + (", highest strict F1 of those that pass)" if len(passed) > 1 else ")")
    else:
        verdict = "no variant passes the rule; keep plain Mistral v8"
    hk = sc["claude-haiku-5-5_v8"]
    best = pick if len(passed) else BASE
    d, lo, hi = paired_bootstrap(sc[best], hk, "tp_strict", 2000)
    agree_rate = sum(len(agree(v, rep.get(p, []))) for p, v in base_l.items()) / sum(len(v) for v in base_l.values())

    for nm, df in [("scores", res), ("decision", dec)]:
        df.to_csv(OUT / f"mistral_filters_{nm}.csv", index=False)
    md = ["# Mistral v8 precision fixes (dev, 50 postings, gold v4 without model hints), 2026-11-05", "",
          "Rule: `mistral_filters_decision_rule.md` (written before the results). Strict scoring, `src/evaluate.py`.",
          "Rule-violation share is a gold-free heuristic (word lists): compare runs, not absolute values.", "",
          f"Dropped items per filter: trait {int(b.f_trait.sum())}, zone {int(b.f_zone.sum())}, rule-list "
          f"{int(b.f_rule.sum())} (of {len(b)}); list in `mistral_filters_dropped.csv`.",
          f"Two-run agreement: {agree_rate:.1%} of base items also in the repeat run (strict match).", "",
          "## Scores", "", table(res), "", "## Against the base (paired bootstrap, 2,000 draws)", "", table(dec), "",
          "## Decision (pre-registered rule)", "", f"**{verdict}.**", "",
          f"Chosen setup vs Haiku v8 (strict F1): {d:+.3f} [{lo:+.3f}, {hi:+.3f}].", ""]
    (OUT / "mistral_filters_result.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
