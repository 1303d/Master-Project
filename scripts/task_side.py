"""Task side (fallback A: O*NET 31.0 task statements) + low-confidence noise display (rules: data/eval/LOG.md,
"Task side (fallback A) + noise display"). No LLM, no cost.

  python scripts/task_side.py

Inputs: config/role_onet_map.csv, data/reference/onet_tasks/ (Task Statements, Occupation Data), the final layout
<run>/sprint4_er_final/ and canonical_er/ (embeddings, clusters/final*).
Outputs (local): <run>/tasks/tasks.csv (drop-in format), <run>/sprint4_er_final/noise_display.csv;
lookups for the initiative gold set: data/gold/lookups/tasks_lookup.csv, skills_lookup.csv, topics_lookup.csv.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "data/processed/sprint3_batch3s_2026-11-18"
CER, FIN = RUN / "canonical_er", RUN / "sprint4_er_final"
ONET = ROOT / "data/reference/onet_tasks"
LOOK = ROOT / "data/gold/lookups"
TASK_COLS = ["task_id", "task_text", "source", "role_or_occupation", "sector", "role_groups", "task_type", "soc"]


def tasks():
    m = pd.read_csv(ROOT / "config/role_onet_map.csv")
    occ = pd.read_csv(ONET / "Occupation Data.txt", sep="\t", dtype=str).set_index("O*NET-SOC Code").Title
    t = pd.read_csv(ONET / "Task Statements.txt", sep="\t", dtype=str)
    assert m.soc.isin(occ.index).all(), "unknown SOC code in config/role_onet_map.csv"
    roles = m.groupby(["sector", "soc"]).task_role_group.agg(lambda s: "; ".join(sorted(set(s)))).reset_index()
    x = t.merge(roles, left_on="O*NET-SOC Code", right_on="soc")
    out = pd.DataFrame({"task_id": "onet:" + x["Task ID"], "task_text": x.Task, "source": "onet",
                        "role_or_occupation": x.soc + " " + x.soc.map(occ), "sector": x.sector,
                        "role_groups": x.task_role_group, "task_type": x["Task Type"].fillna(""), "soc": x.soc})
    assert not out.duplicated(["task_id", "sector"]).any()
    (RUN / "tasks").mkdir(exist_ok=True)
    out[TASK_COLS].to_csv(RUN / "tasks/tasks.csv", index=False)
    print(f"tasks: {len(out)} rows, {out.task_id.nunique()} unique O*NET tasks, {out.soc.nunique()} occupations; "
          f"per sector {out.sector.value_counts().to_dict()}; core {int((out.task_type == 'Core').sum())}")
    return out


def noise_display():
    con = pd.read_csv(CER / "clusters/final_concept_only/assignments.csv", keep_default_na=False)
    fin = pd.read_csv(CER / "clusters/final/assignments.csv", keep_default_na=False)
    names = pd.read_csv(FIN / "topic_names.csv", keep_default_na=False).set_index("topic_id").name
    vec = np.load(CER / "embeddings/vectors.npy")
    c = con[con.cluster >= 0]
    ids = sorted(c.cluster.unique())
    C = np.stack([vec[c[c.cluster == t].vector_row].mean(axis=0) for t in ids])
    C /= np.linalg.norm(C, axis=1, keepdims=True)
    bar = np.array([np.percentile(vec[c[c.cluster == t].vector_row] @ C[i], 10) for i, t in enumerate(ids)])
    n = fin[fin.cluster == -1].copy()
    S = vec[n.vector_row.to_numpy()] @ C.T
    j = S.argmax(axis=1)
    s2 = np.sort(S, axis=1)
    n["nearest_topic_id"] = [f"T{ids[x]:04d}" for x in j]
    n["assign_cos"] = S[np.arange(len(S)), j].round(4)
    n["margin"] = (s2[:, -1] - s2[:, -2]).round(4)
    n["topic_bar_p10"] = bar[j].round(4)
    ok = n.assign_cos >= n.topic_bar_p10
    n["display_topic_id"] = np.where(ok, n.nearest_topic_id, "")
    n["display_topic_name"] = n.display_topic_id.map(names).fillna("Unassigned")
    n["status"] = np.where(ok, "assigned", "unassigned")
    n["low_confidence"] = True
    cols = ["skill_key", "display_label", "mention_count", "display_topic_id", "display_topic_name", "status",
            "assign_cos", "margin", "topic_bar_p10", "nearest_topic_id", "low_confidence"]
    n[cols].to_csv(FIN / "noise_display.csv", index=False)
    print(f"noise display: {len(n)} skills, assigned {int(ok.sum())}, unassigned {int((~ok).sum())}; "
          f"median margin {n.margin.median():.3f}")


def lookups(t):
    LOOK.mkdir(parents=True, exist_ok=True)
    t[["task_id", "sector", "role_or_occupation", "task_type", "task_text"]].to_csv(LOOK / "tasks_lookup.csv", index=False)
    sk = pd.read_csv(FIN / "skill_membership.csv", keep_default_na=False)
    er = pd.read_csv(CER / "entity_resolution.csv", keep_default_na=False).drop_duplicates("canonical_name")
    sk["canonical_skill_id"] = sk.skill_key.map(er.set_index("canonical_name").canonical_skill_id)
    names = pd.read_csv(FIN / "topic_names.csv", keep_default_na=False).set_index("topic_id").name
    sk["topic_name"] = sk.topic_id.map(names)
    nd = pd.read_csv(FIN / "noise_display.csv", keep_default_na=False)
    nd = nd.assign(canonical_skill_id=nd.skill_key.map(er.set_index("canonical_name").canonical_skill_id),
                   tree="Noise (display topic, low confidence)", topic_id=nd.display_topic_id,
                   topic_name=nd.display_topic_name)
    sk = pd.concat([sk, nd[sk.columns.intersection(nd.columns)]], ignore_index=True)
    sk[["canonical_skill_id", "display_label", "mention_count", "tree", "topic_id", "topic_name"]].sort_values(
        "mention_count", ascending=False).to_csv(LOOK / "skills_lookup.csv", index=False)
    tp = sk[sk.tree.isin(["Concept", "Tools"])].groupby(["topic_id", "topic_name", "tree"]).size().rename("n_skills").reset_index()
    tp.to_csv(LOOK / "topics_lookup.csv", index=False)
    print(f"lookups -> {LOOK}: {len(t)} tasks, {len(sk)} skills, {len(tp)} topics/nodes")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    t = tasks()
    noise_display()
    lookups(t)


if __name__ == "__main__":
    main()
