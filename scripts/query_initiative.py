"""Initiative -> tasks -> skills query path (plan: docs/task_skill_map_plan.md, section 4). Local only, no paid calls.

  python scripts/query_initiative.py "Migrate our data warehouse to the cloud" [--sector AI/Data] [--json out.json]
  python scripts/query_initiative.py --gold data/gold/initiatives_30.csv --out <file>   # run all 30 (for scoring)

1. Embed the initiative with bge-small (BGE retrieval query instruction); tasks are passages (tasks/task_vectors.npy).
2. Top N_TASKS tasks by cosine (sector filter if given). No LLM re-rank (paid; demo option later).
3. Topics: sum over the top tasks of task cosine x task->topic score (tasks/task_topic_map.csv).
4. Skills: members of the top topics, ranked by role_postings x lift^w_spec_skill (role specificity; lift =
   P(skill | role groups) / P(skill | all postings)) from tasks/role_skill_counts.csv;
   tool vs concept and cross-sector flags from sprint4_er_final/skill_membership.csv.
5. Supporting postings: postings of those role groups with >= 2 of the top skills, with the evidence quotes (local).
Weights are the PROVISIONAL ones in config/task_map_weights.json (not tuned).
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from task_map import CER, FIN, RUN, TASKS, model  # noqa: E402

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
N_TASKS, N_TOPICS, N_SKILLS, N_POSTINGS = 10, 8, 15, 3


class Index:
    def __init__(self):
        self.m = model()
        self.tasks = pd.read_csv(TASKS / "tasks.csv", keep_default_na=False)
        self.tv = np.load(TASKS / "task_vectors.npy")
        self.tmap = pd.read_csv(TASKS / "task_topic_map.csv", keep_default_na=False)
        self.counts = pd.read_csv(TASKS / "role_skill_counts.csv", keep_default_na=False)
        sk = pd.read_csv(FIN / "skill_membership.csv", keep_default_na=False)
        er = pd.read_csv(CER / "entity_resolution.csv", keep_default_na=False).drop_duplicates("canonical_name")
        sk["canonical_skill_id"] = sk.skill_key.map(er.set_index("canonical_name").canonical_skill_id)
        self.sk = sk
        men = pd.read_csv(RUN / "prepared_mentions.csv", keep_default_na=False, usecols=["posting_id", "skill_key", "evidence"])
        al = pd.read_csv(CER / "aliases.csv", keep_default_na=False).set_index("skill_key").canonical_key
        self.men = men.assign(er=men.skill_key.map(al))
        ids = pd.read_csv(ROOT / "data/batch/batch3s_2000_ids.csv")
        rm = pd.read_csv(ROOT / "config/role_onet_map.csv").drop_duplicates("role_group").set_index("role_group").task_role_group
        self.w = json.loads((ROOT / "config/task_map_weights.json").read_text(encoding="utf-8"))
        self.role_of = ids.assign(r=ids.role_group.map(rm)).set_index("posting_id").r

    def query(self, text, sector=None):
        q = self.m.encode([QUERY_PREFIX + text], normalize_embeddings=True, convert_to_numpy=True)[0]
        cos = self.tv @ q
        keep = (self.tasks.sector == sector).to_numpy() if sector else np.ones(len(cos), bool)
        order = [i for i in np.argsort(-cos) if keep[i]][:N_TASKS]
        tasks = self.tasks.iloc[order].assign(cos=cos[order].round(4))
        tm = self.tmap[self.tmap.task_id.isin(tasks.task_id)].merge(tasks[["task_id", "cos"]], on="task_id")
        tm["w"] = tm.cos * tm.score
        topics = (tm.groupby(["topic_id", "topic_name", "node"]).w.sum().sort_values(ascending=False)
                  .head(N_TOPICS).round(4).reset_index())
        roles = {r.strip() for g in tasks.role_groups for r in g.split(";")}
        rc = self.counts[self.counts.task_role.isin(roles)].groupby("er").postings.sum()
        mem = self.sk[self.sk.topic_id.isin(topics.topic_id)].copy()
        mem["role_postings"] = mem.skill_key.map(rc).fillna(0).astype(int)
        mem["topic_weight"] = mem.topic_id.map(topics.set_index("topic_id").w)
        # role specificity (lift): P(skill | role groups) / P(skill | all postings); generic hubs stay near 1
        n_roles = int(self.role_of.isin(roles).sum())
        allc = self.counts.groupby("er").postings.sum()
        mem["lift"] = ((mem.role_postings / max(1, n_roles)) / (mem.skill_key.map(allc).fillna(1) / len(self.role_of))).round(3)
        mem["rank_score"] = mem.role_postings * mem.lift ** self.w.get("w_spec_skill", 0.0)
        skills = mem[mem.role_postings > 0].sort_values(["rank_score", "topic_weight"], ascending=False).head(N_SKILLS)
        top = set(skills.skill_key)
        hits = self.men[self.men.er.isin(top) & self.men.posting_id.map(self.role_of).isin(roles)]
        per = hits.groupby("posting_id").er.nunique()
        best = per[per >= 2].sort_values(ascending=False).head(N_POSTINGS).index
        postings = [{"posting_id": p, "n_skills": int(per[p]),
                     "evidence": hits[hits.posting_id == p].drop_duplicates("er")[["er", "evidence"]].head(5).values.tolist()}
                    for p in best]
        return {"initiative": text, "sector": sector,
                "tasks": tasks[["task_id", "role_or_occupation", "cos", "task_text"]].to_dict("records"),
                "topics": topics.to_dict("records"),
                "skills": skills[["canonical_skill_id", "display_label", "tree", "topic_id", "cross_sector",
                                  "role_postings", "lift", "rank_score"]].to_dict("records"),
                "supporting_postings": postings}


def show(r):
    print(f"\nINITIATIVE: {r['initiative']}  [{r['sector'] or 'all sectors'}]")
    print("Tasks:")
    for t in r["tasks"][:5]:
        print(f"  {t['cos']:.3f}  {t['task_text'][:90]}  ({t['role_or_occupation'][11:]})")
    print("Topics: " + "; ".join(f"{t['topic_name']} ({t['w']:.2f})" for t in r["topics"]))
    print("Skills: " + ", ".join(f"{s['display_label']}{' [tool]' if s['tree'] == 'Tools' else ''}" for s in r["skills"]))
    print("Supporting postings: " + ", ".join(f"{p['posting_id']} ({p['n_skills']} skills)" for p in r["supporting_postings"]))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", nargs="?")
    ap.add_argument("--sector")
    ap.add_argument("--json")
    ap.add_argument("--gold", help="run every initiative of this CSV (initiative_id, sector, initiative_text)")
    ap.add_argument("--out", help="JSON file for --gold results")
    a = ap.parse_args()
    ix = Index()
    if a.gold:
        g = pd.read_csv(a.gold, keep_default_na=False)
        res = {r.initiative_id: ix.query(r.initiative_text, r.sector) for r in g.itertuples()}
        Path(a.out).write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
        print(f"{len(res)} initiatives -> {a.out}")
        return
    r = ix.query(a.text, a.sector)
    show(r)
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
