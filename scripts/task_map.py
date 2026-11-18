"""Task -> topic join (plan: docs/task_skill_map_plan.md, section 2). No LLM, no cost.

  python scripts/task_map.py

For every task (tasks.csv, drop-in format) and every topic / tool node of the final layout (sprint4_er_final/):
  sim         cosine(bge-small task statement, topic centroid of name + evidence vectors)
  role_prior  share of the task's role-group postings that contain a member of the topic (our 2,000 postings)
  onet_prior  share of the topic's mentions whose skill links to an O*NET software example listed for the task's SOC
  role_spec   log((role_prior + 0.01) / (overall_prior + 0.01)); overall_prior = share of all postings with a member
              (role specificity: > 0 when the topic is more typical of the task's roles than of postings overall)
  score       w_sim * sim + w_role * role_prior + w_onet * onet_prior + w_spec * role_spec (weights: config/task_map_weights.json,
              PROVISIONAL until the 10 dev initiatives are labelled; never tuned on test)
Outputs (local): <run>/tasks/task_vectors.npy (+ task_index.csv), <run>/tasks/task_topic_map.csv (top 10 topics per
task with all components and evidence), <run>/tasks/role_skill_counts.csv (postings per skill and role group).
"""
import json, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "data/processed/sprint3_batch3s_2026-11-18"
CER, FIN, TASKS = RUN / "canonical_er", RUN / "sprint4_er_final", RUN / "tasks"
TOP_K = 10
WEIGHTS = ROOT / "config/task_map_weights.json"


def model():
    from sentence_transformers import SentenceTransformer
    cfg = json.loads((CER / "embedding_model.json").read_text(encoding="utf-8"))
    return SentenceTransformer(cfg["model_id"], revision=cfg["revision"], device=cfg["device"])


def postings_by_role():
    """mentions -> ER skill, posting, task role group (contracts -> compliance, config/role_onet_map.csv)."""
    men = pd.read_csv(RUN / "prepared_mentions.csv", keep_default_na=False, usecols=["posting_id", "skill_key"])
    al = pd.read_csv(CER / "aliases.csv", keep_default_na=False).set_index("skill_key").canonical_key
    ids = pd.read_csv(ROOT / "data/batch/batch3s_2000_ids.csv")
    rm = pd.read_csv(ROOT / "config/role_onet_map.csv").drop_duplicates("role_group").set_index("role_group").task_role_group
    ids["task_role"] = ids.role_group.map(rm)
    men = men.assign(er=men.skill_key.map(al)).drop_duplicates(["er", "posting_id"])
    return men.merge(ids[["posting_id", "sector", "task_role"]], on="posting_id"), ids


def components(write=True):
    """all score components as task x topic matrices (no weights); write=True also saves the task vectors etc."""
    t = pd.read_csv(TASKS / "tasks.csv", keep_default_na=False)
    m = model()
    tv = m.encode(t.task_text.tolist(), normalize_embeddings=True, convert_to_numpy=True).astype(np.float32)
    if write:
        np.save(TASKS / "task_vectors.npy", tv)
        t[["task_id", "sector"]].to_csv(TASKS / "task_index.csv", index=False)

    # topic / node centroids (concept topics and tool nodes) from the final assignments
    fin = pd.read_csv(CER / "clusters/final/assignments.csv", keep_default_na=False)
    fin = fin[fin.cluster >= 0]
    vec = np.load(CER / "embeddings/vectors.npy")
    names = pd.read_csv(FIN / "topic_names.csv", keep_default_na=False).set_index("topic_id")
    ids = sorted(fin.cluster.unique())
    tid = [f"T{c:04d}" for c in ids]
    C = np.stack([vec[fin[fin.cluster == c].vector_row].mean(axis=0) for c in ids])
    C /= np.linalg.norm(C, axis=1, keepdims=True)
    sim = tv @ C.T

    # role prior: share of the task's role-group postings with a member of the topic
    men, post = postings_by_role()
    topic_of = fin.set_index("skill_key").cluster
    men["topic"] = men.er.map(topic_of)
    men = men.dropna(subset=["topic"])
    n_role = post.groupby("task_role").size()
    pt = men.drop_duplicates(["posting_id", "topic"]).groupby(["task_role", "topic"]).size()
    role_prior = np.zeros_like(sim)
    col = {c: j for j, c in enumerate(ids)}
    for i, roles in enumerate(t.role_groups):
        rs = [r.strip() for r in roles.split(";")]
        tot = sum(n_role.get(r, 0) for r in rs)
        for r in rs:
            if r in pt.index.get_level_values(0):
                for c, n in pt[r].items():
                    role_prior[i, col[int(c)]] += n / tot
    if write:
        men.groupby(["er", "task_role"]).posting_id.nunique().rename("postings").reset_index().to_csv(
            TASKS / "role_skill_counts.csv", index=False)

    # O*NET prior: share of the topic's mentions whose skill links to an O*NET software example of the task's SOC
    links = pd.read_csv(CER / "skill_links.csv", keep_default_na=False)
    links = links[(links.verdict == "known_skill") & (links.source == "O*NET software")].set_index("skill").ref_label
    sw = pd.read_csv(ROOT / "data/reference/onet/Software Skills.txt", sep="\t", dtype=str)
    ex_by_soc = sw.groupby("O*NET-SOC Code")["Workplace Example"].agg(set)
    mc = fin.set_index("skill_key").mention_count
    onet_prior = np.zeros_like(sim)
    for soc in t.soc.unique():
        ex = ex_by_soc.get(soc, set())
        hit = fin.skill_key.map(lambda k: k in links.index and links[k] in ex)
        share = (fin.assign(h=hit * fin.mention_count).groupby("cluster").h.sum() / fin.groupby("cluster").mention_count.sum())
        onet_prior[(t.soc == soc).to_numpy()] = share.reindex(ids).fillna(0).to_numpy()

    overall = men.drop_duplicates(["posting_id", "topic"]).groupby("topic").size() / len(post)
    overall_prior = overall.reindex(ids).fillna(0).to_numpy()[None, :]
    role_spec = np.log((role_prior + 0.01) / (overall_prior + 0.01))
    top_members = fin.sort_values("mention_count", ascending=False).groupby("cluster").skill_key.agg(lambda s: "; ".join(s.head(5)))
    return dict(t=t, ids=ids, tid=tid, names=names, top_members=top_members, sim=sim, role_prior=role_prior,
                onet_prior=onet_prior, role_spec=role_spec)


def table(c, w):
    """top TOP_K topics per task for weights w -> the task_topic_map DataFrame."""
    t, ids, tid, names, top_members = c["t"], c["ids"], c["tid"], c["names"], c["top_members"]
    sim, role_prior, onet_prior, role_spec = c["sim"], c["role_prior"], c["onet_prior"], c["role_spec"]
    score = (w["w_sim"] * sim + w["w_role"] * role_prior + w["w_onet"] * onet_prior
             + w.get("w_spec", 0.0) * role_spec)
    rows = []
    for i in range(len(t)):
        for j in np.argsort(-score[i])[:TOP_K]:
            rows.append({"task_id": t.task_id[i], "sector": t.sector[i], "topic_id": tid[j],
                         "topic_name": names.name.get(tid[j], ""), "node": names.node.get(tid[j], ""),
                         "score": round(float(score[i, j]), 4), "sim": round(float(sim[i, j]), 4),
                         "role_prior": round(float(role_prior[i, j]), 4), "onet_prior": round(float(onet_prior[i, j]), 4),
                         "role_spec": round(float(role_spec[i, j]), 4),
                         "evidence_top_skills": top_members[ids[j]]})
    return pd.DataFrame(rows)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    w = json.loads(WEIGHTS.read_text(encoding="utf-8"))
    c = components()
    t, ids = c["t"], c["ids"]
    out = table(c, w)
    out.to_csv(TASKS / "task_topic_map.csv", index=False)
    print(f"{len(t)} tasks x {len(ids)} topics/nodes -> top {TOP_K} each ({len(out)} rows); weights {w}")
    print(f"mean sim of the top topic {out.groupby('task_id').sim.max().mean():.3f}; "
          f"tasks whose top topic has role_prior > 0: {(out.groupby('task_id').role_prior.max() > 0).mean():.0%}")


if __name__ == "__main__":
    main()
