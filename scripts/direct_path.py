"""Direct initiative -> skills path + fusion with the task path, compared on the 10 DEV initiatives only (rules:
data/eval/LOG.md, "Test v1 closed; direct path (dev only)"). Never reads or scores test.

  python scripts/direct_path.py tune                  # task-only / direct-only / fusion grids (no cost)
  python scripts/direct_path.py rerank [--dry-run]    # + claude-sonnet-5-5 re-rank of the best fusion (go if < $0.50)

Outputs: reports/initiatives/direct_dev_grid.csv, direct_dev_compare.md, best_fusion.json (local config for reranking).
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import llm_batch as L  # noqa: E402
import query_initiative as QI  # noqa: E402
import score_initiatives as SI  # noqa: E402
import task_map as TM  # noqa: E402

REP = SI.REP
N_CAND, RRF_K, PER_TOPIC = 50, 60, 5
BETAS, TOPS, WS = [0, 0.05, 0.1, 0.2], [3, 5, 8], [0, 0.5, 1]
PROMPT, CACHE, MAX_USD = ROOT / "prompts/skill_rerank_v1.txt", ROOT / "cache/anthropic/skill_rerank", 0.50
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["ranking"],
          "properties": {"ranking": {"type": "array", "items": {"type": "string"}}}}
ORDER = ["task-only", "direct-only", "fusion", "fusion + re-rank"]


class Direct:
    def __init__(self, ix):
        self.ix = ix
        er = pd.read_csv(TM.CER / "entity_resolution.csv", keep_default_na=False).drop_duplicates("canonical_name")
        self.sid = er.set_index("canonical_name").canonical_skill_id
        idx = pd.read_csv(TM.CER / "embeddings/skill_index.csv", keep_default_na=False)
        self.keys = idx.skill_key.to_numpy()
        self.vec = np.load(TM.CER / "embeddings/vectors.npy")
        men = ix.men.drop_duplicates(["er", "posting_id"])
        sec = pd.read_csv(ROOT / "data/batch/batch3s_2000_ids.csv").set_index("posting_id").sector
        self.sec_m = men.assign(s=men.posting_id.map(sec)).groupby(["s", "er"]).size()
        fin = pd.read_csv(TM.CER / "clusters/final/assignments.csv", keep_default_na=False)
        fin = fin[fin.cluster >= 0]
        self.fin = fin
        self.tids = sorted(fin.cluster.unique())
        C = np.stack([self.vec[fin[fin.cluster == c].vector_row].mean(axis=0) for c in self.tids])
        self.C = C / np.linalg.norm(C, axis=1, keepdims=True)

    def q(self, text):
        return self.ix.m.encode([QI.QUERY_PREFIX + text], normalize_embeddings=True, convert_to_numpy=True)[0]

    def mentions(self, sector):
        m = self.sec_m[sector] if sector in self.sec_m.index.get_level_values(0) else pd.Series(dtype=float)
        return pd.Series(self.keys).map(m).fillna(0).to_numpy()

    def skills(self, qv, sector, beta):
        m = np.log1p(self.mentions(sector))
        s = self.vec @ qv + beta * m / max(m.max(), 1e-9)
        return [self.sid[self.keys[i]] for i in np.argsort(-s)[:N_CAND]]

    def topics(self, qv, sector, top):
        order = np.argsort(-(self.C @ qv))[:top]
        m = pd.Series(self.mentions(sector), index=self.keys)
        out = []
        for j in order:
            mem = self.fin[self.fin.cluster == self.tids[j]].skill_key
            out += [self.sid[k] for k in m.reindex(mem).sort_values(ascending=False).index[:PER_TOPIC]]
        return out


def rrf(lists, weights):
    sc = {}
    for lst, w in zip(lists, weights):
        if w:
            for r, s in enumerate(lst):
                sc[s] = sc.get(s, 0) + w / (RRF_K + r + 1)
    return sorted(sc, key=lambda s: -sc[s])


def candidates():
    """per dev initiative: task-path list, direct-skill lists per beta, topic lists per T (computed once)."""
    w = json.loads((ROOT / "config/task_map_weights.json").read_text(encoding="utf-8"))
    dev, _, groups, comp, ix = SI.setup()
    SI.apply(ix, comp, w)
    QI.N_SKILLS = N_CAND
    d = Direct(ix)
    C = {}
    for r in dev.itertuples():
        qv = d.q(r.initiative_text)
        task = [s["canonical_skill_id"] for s in ix.query(r.initiative_text, r.sector)["skills"]]
        C[r.initiative_id] = dict(task=task, ds={b: d.skills(qv, r.sector, b) for b in BETAS},
                                  dt={t: d.topics(qv, r.sector, t) for t in TOPS},
                                  gold=SI.items(r.expected_skills), text=r.initiative_text, sector=r.sector)
    return C, groups, d


def score(ranked_by_id, C, groups):
    v = [SI.ndcg_recall(ranked_by_id[i], C[i]["gold"], lambda x, y: x in groups.get(y, {y})) for i in C]
    return float(np.mean([a for a, _ in v])), float(np.mean([b for _, b in v]))


def method(wt, wd, wtop):
    return "task-only" if not (wd or wtop) else "direct-only" if not wt else "fusion"


def tune():
    C, groups, _ = candidates()
    rows = []
    for b in BETAS:
        for t in TOPS:
            for wt in WS:
                for wd in WS:
                    for wtop in WS:
                        if not (wt or wd or wtop):
                            continue
                        ranked = {i: rrf([c["task"], c["ds"][b], c["dt"][t]], [wt, wd, wtop]) for i, c in C.items()}
                        n, rc = score(ranked, C, groups)
                        rows.append(dict(method=method(wt, wd, wtop), beta=b, top=t, w_task=wt, w_ds=wd, w_dt=wtop,
                                         skill_ndcg=round(n, 4), skill_recall=round(rc, 4)))
    g = pd.DataFrame(rows).drop_duplicates(["method", "skill_ndcg", "skill_recall", "w_task", "w_ds", "w_dt"])
    g = g.sort_values(["skill_ndcg", "skill_recall"], ascending=False)
    g.to_csv(REP / "direct_dev_grid.csv", index=False)
    best = g.groupby("method", sort=False).head(1).set_index("method").reindex(ORDER[:3])
    print(best.to_string())
    (REP / "best_fusion.json").write_text(best.loc["fusion"].to_json(), encoding="utf-8")
    write_md(best)


def write_md(best, rerank=None):
    md = ["# Direct path vs task path — DEV only (10 GPT-labelled initiatives)", "",
          "Choice rule (pre-registered): highest dev skill nDCG@10; tie → simpler. Alias sheet only. Test not touched.", "",
          "| method | skill nDCG@10 | skill Recall@10 | settings |", "|---|---|---|---|"]
    for m, r in best.iterrows():
        md.append(f"| {m} | {r.skill_ndcg:.3f} | {r.skill_recall:.3f} | β {r.beta}, T {int(r.top)}, w_task {r.w_task}, "
                  f"w_ds {r.w_ds}, w_dt {r.w_dt} |")
    if rerank is not None:
        md.append(f"| fusion + re-rank | {rerank[0]:.3f} | {rerank[1]:.3f} | best fusion + claude-sonnet-5-5 re-rank of top 50 |")
    (REP / "direct_dev_compare.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def rerank(dry):
    C, groups, d = candidates()
    bf = json.loads((REP / "best_fusion.json").read_text(encoding="utf-8"))
    fused = {i: rrf([c["task"], c["ds"][bf["beta"]], c["dt"][int(bf["top"])]], [bf["w_task"], bf["w_ds"], bf["w_dt"]])[:N_CAND]
             for i, c in C.items()}
    sk = d.ix.sk.drop_duplicates("canonical_skill_id").set_index("canonical_skill_id")
    nd = pd.read_csv(TM.FIN / "noise_display.csv", keep_default_na=False)
    lab = dict(zip(d.sid.reindex(nd.skill_key).values, nd.display_label))
    names = pd.read_csv(TM.FIN / "topic_names.csv", keep_default_na=False).set_index("topic_id").name
    payloads = {}
    for i, ids in fused.items():
        cand = [{"id": s, "name": sk.display_label.get(s, lab.get(s, s)),
                 "kind": "tool" if sk.tree.get(s) == "Tools" else "concept",
                 "topic": names.get(sk.topic_id.get(s, ""), "")} for s in ids]
        payloads[i] = {"initiative": C[i]["text"], "sector": C[i]["sector"], "candidates": cand}

    def check(ans, pl):
        ok = {c["id"] for c in pl["candidates"]}
        r = ans.get("ranking", [])
        return len(r) > 0 and set(r) <= ok and len(r) == len(set(r))
    res = L.run(PROMPT.read_text(encoding="utf-8"), payloads, SCHEMA, CACHE, "skill_rerank_v1_dev", MAX_USD, dry, check,
                out_guess=1500)
    if res is None:
        return
    ranked = {i: (res[i]["ranking"] if res[i] else []) + [s for s in fused[i] if not res[i] or s not in res[i]["ranking"]]
              for i in fused}
    n, rc = score(ranked, C, groups)
    best = pd.read_csv(REP / "direct_dev_grid.csv").groupby("method", sort=False).head(1).set_index("method").reindex(ORDER[:3])
    write_md(best, (n, rc))
    print(f"fusion + re-rank: skill nDCG@10 {n:.4f}, Recall@10 {rc:.4f}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["tune", "rerank"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    tune() if a.step == "tune" else rerank(a.dry_run)


if __name__ == "__main__":
    main()
