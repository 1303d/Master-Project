"""Read-only diagnosis of the latest Haiku dev run (claude-haiku-5-5_v8+duties) against Haiku v8.

    py scripts/dev_diagnosis.py

Dev split only; scoring = src/evaluate.py functions (v3-proposed gold, gold_split sectors). Error categories are
keyword heuristics (listed in the report); every category keeps 3 examples so a human can check them.
Writes reports/dev_diagnosis_2026-11-02.md and reports/dev_diagnosis_2026-11-02/*.csv. Changes no other file.
"""
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate import f1_of, match, norm, pairs_ok, paired_bootstrap, prf, score, split  # noqa: E402
from miss_zones import locate, segments, tag  # noqa: E402

CUR, PREV = "claude-haiku-5-5_v8+duties", "claude-haiku-5-5_v8"
GOLD = ROOT / "data/gold/gold_labels_v3_dev_proposed.csv"
OUT = ROOT / "reports" / "dev_diagnosis_2026-11-02"
REPORT = ROOT / "reports" / "dev_diagnosis_2026-11-02.md"
P = ROOT / "data" / "processed"

GENERIC = {"reporting", "documentation", "deployment", "compliance", "troubleshooting", "planning", "scheduling",
           "testing", "maintenance", "operations", "administration", "management", "analysis", "research",
           "coordination", "support", "development", "design", "implementation", "monitoring", "auditing",
           "budgeting", "forecasting", "diagnostics", "inspection", "repair", "installation", "training",
           "documentation", "recordkeeping", "reconciliation", "processing", "oversight", "evaluation", "assessment"}
SETTING = re.compile(r"\b(market|markets|industry|industries|sector|product|products|client base|environment|"
                     r"setting|facility|portfolio|brand|business growth|company|organization's|services industry|"
                     r"commercial|residential|healthcare industry)\b", re.I)
TRAIT = {"attention to detail", "detail-oriented", "detail oriented", "self-starter", "self-motivated", "reliability",
         "dependability", "flexibility", "adaptability", "professionalism", "positive attitude", "integrity",
         "work ethic", "punctuality", "initiative", "accountability", "passion", "enthusiasm", "independence",
         "motivation", "patience", "empathy", "confidentiality", "accuracy", "efficiency"}
DUTY_OBJ = re.compile(r"\b(reports?|records?|orders?|documents?|files?|paperwork|shipments?|arrangements?|meetings?|"
                      r"invoices?|phones?|calls?|correspondence|requests?|inquiries|appointments?|events?|tasks?|"
                      r"supplies|deliveries|returns|forms?|logs?|tickets?|work orders?|materials?)\b", re.I)
LAW = re.compile(r"\b(act|law|laws|regulations?|regulatory|standards?|code|codes|rules|guidelines|compliance|"
                 r"statutes?|policy|policies)\b|\b(HIPAA|OSHA|GAAP|IFRS|ISO|FDA|SOX|GDPR|CMS|EEO|ADA|FMLA|DOT|"
                 r"NFPA|NEC|ASME|ANSI|AICPA|PCI|SOC)\b", re.I)
SOFT = re.compile(r"communication|teamwork|team player|leadership|problem[- ]solving|organization|organizational|"
                  r"time management|multitasking|interpersonal|collaboration|critical thinking|customer service|"
                  r"negotiation|presentation|decision[- ]making|analytical|prioriti|relationship", re.I)


def load():
    gold = pd.read_csv(GOLD, encoding="utf-8-sig")
    halves = pd.read_csv(ROOT / "data/gold/gold_split.csv", encoding="utf-8-sig")
    gold = gold[gold.posting_id.isin(halves.loc[halves.split == "dev", "posting_id"])].copy()  # never the test half
    gold["sector_eval"] = gold.posting_id.map(halves.set_index("posting_id").sector_eval)
    preds = {r: pd.read_csv(P / f"statements_{r}.csv").groupby("posting_id").skill.apply(list).to_dict() for r in (CUR, PREV)}
    posts = pd.read_csv(ROOT / "data/gold/gold_postings_dev.csv", encoding="utf-8-sig").set_index("posting_id")
    return gold, preds, posts


def fp_category(x, labels, preds_here, lenient_fp, review):
    n = norm(x)
    if x not in lenient_fp:
        return "wording only (lenient match)"
    if x.strip().lower() in TRAIT:
        return "trait / soft quality the rules exclude"
    if re.search(r" and |/|,", x) or any(set(n) & set(norm(g)) and re.search(r" and |/|,", g) for g in labels):
        return "split/group mismatch"
    if len(n) == 1 and n[0] in GENERIC:
        return "generic word"
    if SETTING.search(x):
        return "setting/context, not a skill"
    if DUTY_OBJ.search(x):
        return "duty object, not a skill"
    if any(pairs_ok(n, norm(c), True) for c in review):
        return "plausible skill missing from gold (audit REVIEW item)"
    # shares a word stem (not a generic word) with a gold label of this posting: a rewording lenient misses
    # ("patient triage" ~ "triaging patients", "Amazon S3" ~ "S3"); the gold label is often matched already
    content = {w[:5] for w in n if w not in GENERIC and len(w) > 2}
    if any(content & {w[:5] for w in norm(g) if w not in GENERIC and len(w) > 2} for g in labels):
        return "rewording / near-duplicate of a gold label"
    return "plausible skill missing from gold (unreviewed)"


def miss_category(x, strict_fn, lenient_fn, segs):
    if x in strict_fn and x not in lenient_fn:
        return "wording only (lenient match)"
    if LAW.search(x):
        return "named law/standard"
    if SOFT.search(x):
        return "soft skill"
    seg, head, _ = locate(x, segs)
    zone, form = tag(x, seg, head)
    if zone == "duty":
        return "in a duty sentence"
    if form == "list":
        return "list item"
    return "other"


def table(df, fmt=3):
    df = df.copy()
    for c in df.columns:
        if df[c].dtype.kind == "f":
            df[c] = df[c].map(lambda v: f"{v:.{fmt}f}")
    return "\n".join(["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
                     + ["| " + " | ".join(str(v).replace("|", "/") for v in r) + " |" for r in df.itertuples(index=False)])


def per_post_f1(d):
    p = d.tp_strict / d.pred.where(d.pred > 0)
    r = d.tp_strict / d.gold.where(d.gold > 0)
    return (2 * p * r / (p + r)).fillna(0)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    gold, preds, posts = load()
    find = pd.read_excel(ROOT / "data/gold/audit/gold_audit_dev_v3_proposed.xlsx", "Audit Findings")
    review = find[find.recommended_action == "REVIEW"].groupby("n").recommended_skill.apply(
        lambda s: [str(x) for x in s if pd.notna(x)]).to_dict()
    s_cur, s_prev = score(gold, preds[CUR])[0], score(gold, preds[PREV])[0]
    md = ["# Dev diagnosis: latest Haiku run (v8 + duties pass) vs Haiku v8, 2026-11-02", "",
          "Read-only. Dev half only (50 postings); test half not opened. Scoring = `src/evaluate.py`, unchanged.", ""]

    # 1. run identity (facts checked in the session; see report text)
    md += ["## 1. The run", "",
           "| item | value |", "|---|---|",
           f"| run | `{CUR}` = `{PREV}` merged with `claude-haiku-5-5_v8_duties` (`scripts/merge_runs.py`, norm() dedupe) |",
           "| newest Haiku run? | yes: no Haiku API call after 2026-10-30T19:43Z (`reports/token_usage.csv`) |",
           "| prompts | `prompts/skill_extraction_v8.txt` (pass 1) + `prompts/skill_extraction_v8_duties.txt` (pass 2) |",
           "| commit | runs made at `768d388`; duties prompt + merge committed in `cc5c789` (prompt hash in cache = file hash) |",
           "| date | pass 1 2026-10-30 05:22-05:29Z; pass 2 19:35-19:43Z; merged 19:58Z |",
           "| gold | `data/gold/gold_labels_v3_dev_proposed.csv` (sha 47496d96...) |",
           "| cache key | new format: sha256(model + prompt sha + call settings + text); 0 keys shared with v8: fresh outputs |",
           "| settings | typed, types skill/knowledge/tool, temperature None (Anthropic default) |", "",
           "**Rules-version mismatch (flag):** `LABELING_RULES.md` has rules A-E only, still headed \"PROPOSED "
           "2026-10-18\"; rules F-G exist only in `data/gold/rules_F_G_proposal.md` (not adopted). The v3-proposed gold "
           "audit cites F1/F1b/F2 (139 of 152 findings depend on a proposed rule). Prompt v8 carries F-style context "
           "rules (13-16) but not G (sector examples). So prompt and gold both follow A-F *proposed*; neither follows "
           "an adopted A-G.", ""]

    # 2. scores
    rows = []
    for name, d in [("Haiku v8 (previous)", s_prev), ("Haiku v8+duties (latest)", s_cur)]:
        ps, rs, fs = prf(d.tp_strict.sum(), d.pred.sum(), d.gold.sum())
        pl, rl, fl = prf(d.tp_lenient.sum(), d.pred.sum(), d.gold.sum())
        rows.append({"run": name, "predicted": d.pred.sum(), "gold": d.gold.sum(), "matched_strict": d.tp_strict.sum(),
                     "FP_strict": d.pred.sum() - d.tp_strict.sum(), "misses_strict": d.gold.sum() - d.tp_strict.sum(),
                     "P_strict": ps, "R_strict": rs, "F1_strict": fs, "P_lenient": pl, "R_lenient": rl, "F1_lenient": fl})
    sc = pd.DataFrame(rows)
    sc.to_csv(OUT / "scores.csv", index=False)
    boot = []
    for col, label in [("tp_strict", "strict"), ("tp_lenient", "lenient")]:
        dlt, lo, hi = paired_bootstrap(s_cur, s_prev, col, 2000)
        boot.append({"metric": label, "F1_prev": f1_of(s_prev, col), "F1_latest": f1_of(s_cur, col), "diff": dlt,
                     "ci95_low": lo, "ci95_high": hi, "contains_0": "yes" if lo <= 0 <= hi else "no"})
    bt = pd.DataFrame(boot)
    bt.to_csv(OUT / "paired_bootstrap.csv", index=False)
    md += ["## 2. Scores vs the previous run", "", "Previous = `reports/v8_dev_evaluation_2026-10-30.md` Haiku v8 "
           "(P .759, R .718, F1 .738 strict); reproduced exactly below.", "", table(sc), "",
           "Paired bootstrap (2,000 draws, seed 0, same 50 postings):", "", table(bt), ""]

    # 3 + 4. false positives and misses of the latest run
    fps, misses = [], []
    for g in gold.itertuples():
        labels, pr = split(g.gold_skills), preds[CUR].get(g.posting_id, [])
        _, sfn, sfp = match(labels, pr, False)
        _, lfn, lfp = match(labels, pr, True)
        in_prev = {x.strip().lower() for x in preds[PREV].get(g.posting_id, [])}
        for x in sfp:
            fps.append({"n": g.n, "item": x, "from_pass": "v8" if x.strip().lower() in in_prev else "duties",
                        "category": fp_category(x, labels, pr, lfp, review.get(g.n, []))})
        segs = segments(posts.loc[g.posting_id, "description"])
        for x in sfn:
            misses.append({"n": g.n, "label": x, "category": miss_category(x, sfn, lfn, segs)})
    fp, ms = pd.DataFrame(fps), pd.DataFrame(misses)
    fp.to_csv(OUT / "false_positives.csv", index=False)
    ms.to_csv(OUT / "misses.csv", index=False)

    def cat_table(df, key):
        rows = []
        for c, d in df.groupby("category"):
            ex = d.sample(min(3, len(d)), random_state=0)
            r = {"category": c, "count": len(d), "share": len(d) / len(df)}
            if "from_pass" in d:
                r["from_duties_pass"] = int((d.from_pass == "duties").sum())
            r["examples"] = "; ".join(f"#{e.n} {getattr(e, key)}" for e in ex.itertuples())
            rows.append(r)
        return pd.DataFrame(rows).sort_values("count", ascending=False)
    fpt, mst = cat_table(fp, "item"), cat_table(ms, "label")
    fpt.to_csv(OUT / "fp_categories.csv", index=False)
    mst.to_csv(OUT / "miss_categories.csv", index=False)
    md += ["## 3. False positives (strict), latest run", "",
           f"{len(fp)} strict FPs; {int((fp.from_pass == 'duties').sum())} come from the duties pass. Categories are "
           "checked in this order: wording only, trait, split/group, generic word, setting, duty object, REVIEW item, rewording, plausible "
           "skill. Keyword heuristics: check the examples.", "", table(fpt), "",
           "Hand check (Claude Code, 2026-11-02) of 30 random items from the catch-all bucket before the "
           "'rewording' category existed: about 8 were rewordings of a gold label that lenient matching misses "
           "('patient triage' ~ 'triaging patients', 'Amazon S3' ~ 'S3', 'Sarbanes-Oxley (SOX) compliance' ~ 'SOX'), "
           "about 16 looked like real skills the gold lacks ('solution architecture', 'mentoring', 'injection "
           "administration', 'sales tax compliance'), about 6 were duties or settings ('inventory receiving', "
           "'customer fitting', 'supply chain'). So 'plausible skill' counts are an upper bound.", "",
           "## 4. Misses (strict), latest run", "",
           f"{len(ms)} strict misses. Order: wording only, named law/standard, soft skill, duty sentence, list item, "
           "other (duty / list from `scripts/miss_zones.py`; its duty tags undercount, see the v8 report).", "",
           table(mst), ""]

    # 5. where it changed
    rows = []
    for sec in sorted(set(s_cur.sector)):
        a, b = s_prev[s_prev.sector == sec], s_cur[s_cur.sector == sec]
        rows.append({"sector": sec, "postings": len(a), "F1_strict_v8": f1_of(a, "tp_strict"),
                     "F1_strict_latest": f1_of(b, "tp_strict"), "diff": f1_of(b, "tp_strict") - f1_of(a, "tp_strict"),
                     "note": "fewer than 5 postings" if len(a) < 5 else ""})
    secs = pd.DataFrame(rows)
    secs.to_csv(OUT / "per_sector.csv", index=False)
    pp = s_prev[["n", "sector", "gold", "pred", "tp_strict"]].merge(
        s_cur[["n", "pred", "tp_strict"]], on="n", suffixes=("_v8", "_latest"))
    pp["F1_v8"] = per_post_f1(s_prev).values
    pp["F1_latest"] = per_post_f1(s_cur).values
    pp["F1_drop"] = pp.F1_v8 - pp.F1_latest
    reasons = []
    for r in pp.itertuples():
        added = r.pred_latest - r.pred_v8
        gained = r.tp_strict_latest - r.tp_strict_v8
        top = fp[(fp.n == r.n) & (fp.from_pass == "duties")].category.value_counts()
        reasons.append(f"+{added} items from duties pass, +{gained} matched"
                       + (f"; most new FPs: {top.index[0]} ({top.iloc[0]})" if len(top) else ""))
    pp["main_reason"] = reasons
    top10 = pp.sort_values("F1_drop", ascending=False).head(10)
    top10.to_csv(OUT / "top10_drops.csv", index=False)
    md += ["## 5. Where it changed", "", table(secs), "", "Top 10 postings by strict F1 drop:", "",
           table(top10[["n", "sector", "gold", "pred_v8", "pred_latest", "F1_v8", "F1_latest", "F1_drop", "main_reason"]]), ""]

    # 6. summary + candidate gold errors
    cand = fp[fp.category.str.startswith("plausible")]
    cand.to_csv(OUT / "candidate_gold_errors.csv", index=False)
    d_fp = (fp.from_pass == "duties").sum()
    md += ["## 6. Summary", "",
           f"1. Precision fell {sc.P_strict[0]:.3f} -> {sc.P_strict[1]:.3f}: the duties pass added "
           f"{sc.predicted[1] - sc.predicted[0]} items, of which {sc.matched_strict[1] - sc.matched_strict[0]} match gold "
           f"strictly; {d_fp} of the {len(fp)} strict FPs come from that pass.",
           f"2. Recall rose only {sc.R_strict[0]:.3f} -> {sc.R_strict[1]:.3f}; the gain is too small to pay for the new FPs "
           f"(strict F1 {bt['diff'][0]:+.3f}, 95% interval [{bt.ci95_low[0]:+.3f}, {bt.ci95_high[0]:+.3f}]).",
           f"3. The largest FP group is `{fpt.category.iloc[0]}` ({fpt['count'].iloc[0]}); see section 3.",
           "4. Cause = the prompt (second pass). Gold and scoring are identical for both runs (same gold file, same "
           "evaluate.py), and the v8 numbers reproduce exactly.",
           "5. Rules note: prompt and gold follow proposed rules A-F; adopt F-G in LABELING_RULES.md before the next gold freeze.",
           "", "### Candidate gold errors (not changed; for human review)", "",
           f"{len(cand)} strict FPs look like plausible skills that the gold lacks (all in `candidate_gold_errors.csv`); "
           f"{int(cand.category.str.contains('REVIEW').sum())} of them match an open audit REVIEW item. First 20:", "",
           table(cand.head(20)), "", "## Files", "", f"- `reports/dev_diagnosis_2026-11-02.md`",
           f"- `reports/dev_diagnosis_2026-11-02/` (scores, paired_bootstrap, false_positives, misses, fp_categories, "
           "miss_categories, per_sector, top10_drops, candidate_gold_errors)", "- `scripts/dev_diagnosis.py`"]
    REPORT.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Report -> {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
