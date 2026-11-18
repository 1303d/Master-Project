"""Score the initiative -> tasks -> skills path against the LLM gold (rules: data/eval/LOG.md, "Initiative gold
(LLM labels) + scorer + weight tuning"). No paid calls.

  python scripts/score_initiatives.py tune    # grid on the 10 dev initiatives only -> reports/initiatives/dev_tuning.csv
  python scripts/score_initiatives.py test    # ONE run on the 20 test initiatives with config/task_map_weights.json
                                              # (refuses if reports/initiatives/test_score.md exists)

nDCG@10 and Recall@10 for tasks and skills; gain = grade; each gold item counts once; a returned skill hits a gold
skill through its equivalence group (sheet "Alias groups" + normalised / no-space / acronym duplicates, listed in
reports/initiatives/alias_candidates.csv for review).
"""
import argparse, itertools, json, re, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import task_map as TM  # noqa: E402
from entity_resolution import STOP, norm  # noqa: E402
from query_initiative import Index  # noqa: E402

DEV, TEST = ROOT / "data/gold/initiatives_dev_10_gpt.csv", ROOT / "data/gold/initiatives_test_20_final.csv"
ALIAS_XLSX = ROOT / "data/gold/labelling/Dhanush_all/initiatives_test_20_FINAL_comparison.xlsx"
REP = ROOT / "reports/initiatives"
K = 10
GRID = dict(w_role=[0, 0.15, 0.3, 0.6], w_onet=[0, 0.1, 0.3], w_spec=[0, 0.1, 0.3], w_spec_skill=[0, 0.5, 1, 2])


def items(s):
    out = {}
    for x in s.split(";"):
        if x.strip():
            i, g = x.strip().rsplit(":", 1)
            out[i.strip()] = max(out.get(i.strip(), 0), int(g))
    return out


def compact(s):
    return re.sub(r"[^a-z0-9+#]", "", norm(s))


def initials(s):
    w = [x for x in re.split(r"[\s/\-]+", s.lower()) if x and x not in STOP]
    return "".join(x[0] for x in w) if len(w) >= 2 else None


def equivalence(gold_ids, strict=False):
    """gold skill id -> set of ids counted as the same skill; + review list."""
    er = pd.read_csv(TM.CER / "entity_resolution.csv", keep_default_na=False).drop_duplicates("canonical_name")
    key = er.set_index("canonical_skill_id").canonical_name
    by = {}
    for i, k in key.items():
        for kind, v in (("norm", norm(k)), ("no_space", compact(k))):
            by.setdefault((kind, v), set()).add(i)
        a = initials(k)
        if a and 2 <= len(a) <= 6:
            by.setdefault(("acronym", a), set()).add(i)
    rows = []
    groups = {g: {g} for g in gold_ids}
    al = pd.read_excel(ALIAS_XLSX, sheet_name="Alias groups", dtype=str)
    name_to_id = {}
    for i, k in key.items():
        name_to_id.setdefault(norm(k), i)
    for r in al.itertuples():
        j = name_to_id.get(norm(r.equivalent_to))
        for a, b in ((r.removed_id, j), (j, r.removed_id)):
            if a in groups and b:
                groups[a].add(b)
        rows.append({"gold_id": r.removed_id, "gold_name": r.removed_name, "equiv_id": j or "", "equiv_name": r.equivalent_to,
                     "source": "alias_sheet", "review": ""})
    for g in ([] if strict else gold_ids):
        k = key.get(g)
        if k is None:
            continue
        found = {}
        for kind, v in (("norm", norm(k)), ("no_space", compact(k))):
            for j in by.get((kind, v), ()):
                found.setdefault(j, kind)
        for j in by.get(("acronym", compact(k)), ()):  # g is an acronym of j
            found.setdefault(j, "acronym")
        a = initials(k)
        if a:
            for j in by.get(("no_space", a), ()):  # j is the acronym of g
                found.setdefault(j, "acronym")
        for j, kind in found.items():
            if j != g and j not in groups[g]:
                groups[g].add(j)
                rows.append({"gold_id": g, "gold_name": k, "equiv_id": j, "equiv_name": key.get(j, ""), "source": kind,
                             "review": ""})
    return groups, pd.DataFrame(rows)


def ndcg_recall(ranked, gold, match=lambda r, g: r == g):
    used, gains = set(), []
    for r in ranked[:K]:
        hit = next((g for g in gold if g not in used and match(r, g)), None)
        gains.append(gold[hit] if hit else 0)
        if hit:
            used.add(hit)
    dcg = sum(x / np.log2(i + 2) for i, x in enumerate(gains))
    ideal = sorted(gold.values(), reverse=True)[:K]
    idcg = sum(x / np.log2(i + 2) for i, x in enumerate(ideal))
    return (dcg / idcg if idcg else 0.0), (len(used) / len(gold) if gold else 0.0)


def evaluate(ix, g, groups):
    rows = []
    for r in g.itertuples():
        res = ix.query(r.initiative_text, r.sector)
        gt, gs = items(r.expected_tasks), items(r.expected_skills)
        tn, trc = ndcg_recall([t["task_id"] for t in res["tasks"]], gt)
        sn, src = ndcg_recall([s["canonical_skill_id"] for s in res["skills"]], gs,
                              lambda x, y: x in groups.get(y, {y}))
        rows.append({"initiative_id": r.initiative_id, "sector": r.sector, "task_ndcg": tn, "task_recall": trc,
                     "skill_ndcg": sn, "skill_recall": src})
    return pd.DataFrame(rows)


def setup():
    dev, test = (pd.read_csv(f, keep_default_na=False, dtype=str) for f in (DEV, TEST))
    gold_ids = {i for g in (dev, test) for s in g.expected_skills for i in items(s)}
    groups, cand = equivalence(gold_ids, strict=True)  # 2026-11-18: alias sheet only (automatic pairs dropped)
    REP.mkdir(parents=True, exist_ok=True)
    cand.to_csv(REP / "alias_candidates.csv", index=False)
    print(f"equivalence: {len(cand)} pairs ({cand.source.value_counts().to_dict()}) -> {REP / 'alias_candidates.csv'}")
    comp = TM.components(write=False)
    ix = Index()
    return dev, test, groups, comp, ix


def apply(ix, comp, w):
    ix.tmap = TM.table(comp, w)
    ix.w = w


def tune():
    dev, _, groups, comp, ix = setup()
    rows = []
    for vals in itertools.product(*GRID.values()):
        w = {"w_sim": 1.0, **dict(zip(GRID, vals))}
        apply(ix, comp, w)
        e = evaluate(ix, dev, groups)
        rows.append({**w, **e[["task_ndcg", "task_recall", "skill_ndcg", "skill_recall"]].mean().round(4).to_dict(),
                     "nonzero": sum(v != 0 for v in vals)})
    d = pd.DataFrame(rows).sort_values(["skill_ndcg", "skill_recall", "nonzero"], ascending=[False, False, True])
    d.to_csv(REP / "dev_tuning.csv", index=False)
    print(d.head(8).to_string(index=False))
    base = d[(d.w_spec == 0) & (d.w_spec_skill == 0)].iloc[0]
    print(f"\nbest without role specificity: skill nDCG {base.skill_ndcg:.4f}, recall {base.skill_recall:.4f}")
    best = d.iloc[0]
    print("CHOSEN (dev only):", {k: float(best[k]) for k in ["w_sim", *GRID]})


def test():
    out = REP / "test_score.md"
    if out.exists():
        sys.exit(f"{out} exists: the test set is scored once only.")
    w = json.loads((ROOT / "config/task_map_weights.json").read_text(encoding="utf-8"))
    if "tuned on dev" not in w.get("status", ""):
        sys.exit("config/task_map_weights.json is not marked as tuned on dev; stop.")
    _, test_g, groups, comp, ix = setup()
    apply(ix, comp, w)
    e = evaluate(ix, test_g, groups)
    strict, _ = equivalence(set(groups), strict=True)
    es = evaluate(ix, test_g, strict)
    e = e.merge(es[["initiative_id", "skill_ndcg", "skill_recall"]].rename(
        columns={"skill_ndcg": "skill_ndcg_strict", "skill_recall": "skill_recall_strict"}), on="initiative_id")
    e.to_csv(REP / "test_per_initiative.csv", index=False)
    cols = ["task_ndcg", "task_recall", "skill_ndcg", "skill_recall", "skill_ndcg_strict", "skill_recall_strict"]
    by = e.groupby("sector")[cols].mean()
    by.loc["overall"] = e[cols].mean()
    by.insert(0, "n", e.groupby("sector").size().reindex(by.index).fillna(len(e)).astype(int))
    md = ["# Initiative → tasks → skills: test score (20 initiatives, scored once)", "",
          f"Weights (tuned on the 10 dev initiatives only): " + ", ".join(f"{k} {w[k]}" for k in ["w_sim", *GRID]) + ".",
          "Gold = LLM labels (Claude draft → GPT review, 10% edit rate → Claude adjudication), not human; dev weights were "
          "chosen on GPT draft labels (unverified). Sector filter on (the initiative's sector). @10 = top 10 returned.", "",
          "Skill columns: primary = logged equivalence (alias sheet + automatic norm / no-space / acronym pairs); "
          "strict = alias sheet only (sensitivity; the acronym rule adds some false pairs).", "",
          "| sector | n | task nDCG@10 | task Recall@10 | skill nDCG@10 | skill Recall@10 | skill nDCG@10 strict | skill Recall@10 strict |",
          "|---|---|---|---|---|---|---|---|"]
    md += [f"| {s} | {int(r.n)} | {r.task_ndcg:.3f} | {r.task_recall:.3f} | {r.skill_ndcg:.3f} | {r.skill_recall:.3f} | "
           f"{r.skill_ndcg_strict:.3f} | {r.skill_recall_strict:.3f} |" for s, r in by.iterrows()]
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["tune", "test"])
    a = ap.parse_args()
    tune() if a.step == "tune" else test()


if __name__ == "__main__":
    main()
