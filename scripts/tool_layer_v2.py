"""Tool layer v2: nested vendor families + "Other tools" bucket cleanup (rules: data/eval/LOG.md, "Tool layer v2").
Reads the tool layer outputs (<run>/sprint4_er_tools/, canonical_er/clusters/tools/) and writes a new layer; the
clustering run and the v1 tool layer are unchanged.

  python scripts/tool_layer_v2.py --dry-run   # nesting + bucket check projection (no API call)
  python scripts/tool_layer_v2.py             # + LLM bucket check (go if < $0.20), hierarchy, report

Outputs (local): <run>/sprint4_er_final/ (topic_names.csv, hierarchy.csv, skill_membership.csv, bucket_check.csv),
canonical_er/clusters/final{,_concept_only}/, canonical_er/library_3s_final/. Report: reports/sprint4_3s_er_final/.
"""
import argparse, subprocess, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import llm_batch as L  # noqa: E402
import sprint4_3s as S4  # noqa: E402
import tool_layer as T  # noqa: E402
from final_compare import top2_evidence, mentions as er_mentions  # noqa: E402

RUN, CER = T.RUN, T.CER
SRC = RUN / "sprint4_er_tools"
FIN_CL, FIN_CONCEPT = CER / "clusters/final", CER / "clusters/final_concept_only"
LIB = CER / "library_3s_final"
OUT, REP = RUN / "sprint4_er_final", ROOT / "reports/sprint4_3s_er_final"
PROMPT, CACHE = ROOT / "prompts/named_product_v1.txt", ROOT / "cache/anthropic/bucket_check"
PER_REQ, MAX_USD, OUT_GUESS, MIN_COS = 50, 0.20, 1500, 0.5
SKILL_BUCKET0 = 29001
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {"items": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["skill_id", "answer"],
                               "properties": {"skill_id": {"type": "string"},
                                              "answer": {"type": "string", "enum": ["yes", "no"]}}}}}}


def nest(routes, names):
    """vendor family F -> parent family P when F's platform skill is a product_of P (max 2 levels)."""
    keys = pd.read_csv(CER / "unique_skills.csv", keep_default_na=False).skill_key.tolist()
    v = routes[routes.route == "vendor family"]
    fam_id = v.drop_duplicates("family").set_index("family").cluster
    vend, _ = T.vendor_map(list(fam_id.index), keys)
    parent = {f: vend[f] for f in fam_id.index if vend.get(f) and vend[f] != f and vend[f] in fam_id.index}
    nested = {f: p for f, p in parent.items() if p not in parent}  # P must be top-level
    skipped = sorted(set(parent) - set(nested))
    # the skill named like the platform joins its own (sub-)family
    moved_self = []
    for f in fam_id.index:
        i = routes.index[(routes.skill_key == f) & (routes.route == "vendor family")]
        if len(i) and routes.loc[i[0], "family"] != f:
            moved_self.append((f, routes.loc[i[0], "family"]))
            routes.loc[i, ["family", "cluster"]] = [f, fam_id[f]]
    return routes, nested, skipped, moved_self, fam_id


def bucket_check(routes, dry):
    b = routes[routes.route == "other tools"].reset_index(drop=True)
    lab = pd.read_csv(CER / "unique_skills.csv", keep_default_na=False).set_index("skill_key").display_label
    ev = top2_evidence(er_mentions())
    b["skill_id"] = [f"B{n:05d}" for n in range(len(b))]
    payloads = {f"q{s // PER_REQ:04d}": {"skills": [{"skill_id": r.skill_id, "name": lab[r.skill_key],
                                                      "evidence": (ev.get(r.skill_key) or [""])[0]}
                                                     for r in b.iloc[s:s + PER_REQ].itertuples()]}
                for s in range(0, len(b), PER_REQ)}

    def check(ans, pl):
        return sorted(x["skill_id"] for x in ans.get("items", [])) == sorted(x["skill_id"] for x in pl["skills"])
    res = L.run(PROMPT.read_text(encoding="utf-8"), payloads, SCHEMA, CACHE, "bucket_check_v1", MAX_USD, dry, check,
                out_guess=OUT_GUESS)
    if res is None:
        return None
    got = {x["skill_id"]: x["answer"] for v in res.values() if v for x in v["items"]}
    b["answer"] = b.skill_id.map(got).fillna("yes")  # unanswered -> stays (no move)
    return b


def place_no(b, asg, sec):
    """'no' skills -> nearest concept topic centroid (cos >= 0.5) else Other skills (<sector>)."""
    vec = np.load(CER / "embeddings/vectors.npy")
    row = pd.read_csv(CER / "embeddings/skill_index.csv", keep_default_na=False).set_index("skill_key").vector_row
    con = asg[(asg.cluster >= 0) & (asg.cluster < T.FAMILY0)]
    ids = sorted(con.cluster.unique())
    cent = np.stack([vec[con[con.cluster == t].vector_row].mean(axis=0) for t in ids])
    cent /= np.linalg.norm(cent, axis=1, keepdims=True)
    no = b[b.answer == "no"].copy()
    sim = vec[no.skill_key.map(row).to_numpy()] @ cent.T
    j = sim.argmax(axis=1)
    no["cos"] = sim[np.arange(len(no)), j].round(3)
    bucket = {s: SKILL_BUCKET0 + n for n, s in enumerate(T.SECTOR_ORDER)}
    no["to"] = np.where(no.cos >= MIN_COS, np.array(ids)[j], no.skill_key.map(sec).map(bucket))
    return no, bucket


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    routes = pd.read_csv(SRC / "tool_routes.csv", keep_default_na=False)
    names = pd.read_csv(SRC / "topic_names.csv", keep_default_na=False)
    asg = pd.read_csv(T.TOOLS_CL / "assignments.csv", keep_default_na=False)
    routes, nested, skipped, moved_self, fam_id = nest(routes, names)
    print(f"nested families {len(nested)} (skipped, parent nested: {len(skipped)}); platform skills moved to their own "
          f"family {len(moved_self)}: {moved_self[:10]}")
    b = bucket_check(routes, a.dry_run)
    if b is None:
        return
    sec = T.sector_of(T.mentions())
    no, bucket = place_no(b, asg, sec)
    OUT.mkdir(parents=True, exist_ok=True)
    b.merge(no[["skill_key", "cos", "to"]], on="skill_key", how="left").to_csv(OUT / "bucket_check.csv", index=False)
    print(f"bucket check: yes {int((b.answer == 'yes').sum())}, no {len(no)} -> concept topics "
          f"{int((no.to < T.FAMILY0).sum())}, Other skills {int((no.to >= SKILL_BUCKET0).sum())}")

    # final assignments
    new = asg.copy()
    r2 = routes.set_index("skill_key")
    new["cluster"] = [r2.cluster[k] if k in r2.index else c for k, c in zip(new.skill_key, new.cluster)]
    new.loc[new.skill_key.isin(no.skill_key), "cluster"] = new.skill_key.map(no.set_index("skill_key").to)
    for d in (FIN_CL, FIN_CONCEPT, REP):
        d.mkdir(parents=True, exist_ok=True)
    new.to_csv(FIN_CL / "assignments.csv", index=False)
    new.assign(cluster=new.cluster.where(new.cluster < T.FAMILY0, -1)).to_csv(FIN_CONCEPT / "assignments.csv", index=False)
    if not (LIB / "library.csv").exists():
        subprocess.run([sys.executable, str(ROOT / "src/build_library.py"), "--mentions", str(RUN / "prepared_mentions.csv"),
                        "--aliases", str(CER / "aliases.csv"), "--run", str(FIN_CL), "--out-dir", str(LIB),
                        "--sectors", str(T.SECTORS)], check=True)
    size = new[new.cluster >= 0].groupby("cluster").size()
    tid_of = {v: k for k, v in fam_id.items()}
    nm = names[names.topic_id.map(lambda t: int(t[1:])).isin(size.index)].copy()
    nm["n_members"] = nm.topic_id.map(lambda t: int(size[int(t[1:])]))
    nm["parent_family"] = nm.topic_id.map(lambda t: S4.tid(fam_id[nested[tid_of[int(t[1:])]]])
                                          if int(t[1:]) in tid_of and tid_of[int(t[1:])] in nested else "")
    extra = [{"topic_id": S4.tid(c), "name": f"Other skills ({s})", "flag": "bucket",
              "reason": "not a named product; no concept topic within cosine 0.5", "n_members": int(size.get(c, 0)),
              "central_skills": "", "node": "skill bucket"} for s, c in bucket.items() if size.get(c, 0)]
    nm = pd.concat([nm, pd.DataFrame(extra)], ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    nm.to_csv(OUT / "topic_names.csv", index=False)

    # hierarchy: Ward on concept topics only (buckets and tool nodes excluded)
    S4.C, S4.LIB, S4.OUT, S4.REP = CER, LIB, OUT, REP
    S4.CL = FIN_CONCEPT
    cc = pd.read_csv(FIN_CONCEPT / "assignments.csv", keep_default_na=False)
    cc.assign(cluster=cc.cluster.where(cc.cluster < SKILL_BUCKET0, -1)).to_csv(FIN_CONCEPT / "assignments.csv", index=False)
    S4.hierarchy(argparse.Namespace())
    lib = set(pd.read_csv(LIB / "library.csv", keep_default_na=False).skill_key)
    sk = pd.read_csv(OUT / "skill_membership.csv", keep_default_na=False).assign(tree="Concept")
    nmi = nm.set_index("topic_id")
    rest = new[new.cluster >= T.FAMILY0].copy()  # tool nodes (>= 20000) and skill buckets (>= 29001)
    rest["topic_id"] = rest.cluster.map(S4.tid)
    rt = routes.set_index("cluster").route.groupby(level=0).first()
    rest["L2"] = np.where(rest.cluster >= SKILL_BUCKET0, "Unsorted skills", "Tools: " + rest.cluster.map(rt).fillna(""))
    rest["L3"] = rest.topic_id.map(lambda t: nmi.parent_family.get(t) or t)
    rest["L4"] = np.where(rest.cluster >= SKILL_BUCKET0, "Unsorted skills", "Tools")
    rest["branch"] = np.where(rest.cluster >= SKILL_BUCKET0, "Sector tree", "Tools")
    rest["tree"] = np.where(rest.cluster >= SKILL_BUCKET0, "Concept", "Tools")
    sk = pd.concat([sk, rest[sk.columns]], ignore_index=True)
    sk["cross_sector"] = sk.skill_key.isin(lib)
    sk.to_csv(OUT / "skill_membership.csv", index=False)

    # report
    old = pd.read_csv(SRC / "topic_names.csv", keep_default_na=False)
    pct = lambda s: f"{int(s.sum())}/{len(s)} = {s.mean():.1%}"
    con_old, con_new = old[old.node == "concept topic"], nm[nm.node == "concept topic"]
    led = pd.read_csv(ROOT / "data/eval/spend_ledger.csv")
    cost = float(led[led.run_id == "bucket_check_v1"].usd.sum())
    stab = next(l for l in (REP / "summary.md").read_text(encoding="utf-8").splitlines() if l.startswith("- Stability"))
    dest = no.assign(dest=np.where(no.to >= SKILL_BUCKET0, "Other skills", "concept topic"))
    lab = sk.set_index("skill_key").display_label
    top_to = dest[dest.dest == "concept topic"].to.map(lambda t: nmi.name[S4.tid(t)]).value_counts().head(8)
    ot = {f: int(size.get(c, 0)) for f, c in
          routes[routes.route == "other tools"].drop_duplicates("cluster")[["family", "cluster"]].itertuples(index=False)}
    md = ["# Tool layer v2: nested families + bucket cleanup", "",
          "Rules: data/eval/LOG.md (\"Tool layer v2\"). Clustering and the v1 tool layer unchanged.", "",
          f"- **Nested families:** {len(nested)} sub-families: " + "; ".join(
              f"{nmi.name[S4.tid(fam_id[p])]} → {nmi.name[S4.tid(fam_id[f])]}" for f, p in sorted(nested.items(), key=lambda x: x[1]))
          + (f". Not nested (parent is itself a sub-family): {', '.join(skipped)}." if skipped else "."),
          f"- Platform skills moved into their own family: {len(moved_self)} ("
          + ", ".join(f"{lab.get(f, f)} from {nmi.name.get(S4.tid(fam_id.get(o, -1)), o)}" for f, o in moved_self[:10]) + ").",
          f"- **Bucket check** (claude-sonnet-5-5, {len(b)} skills, ${cost:.3f}): named product yes {int((b.answer == 'yes').sum())}, "
          f"no {len(no)} → concept topics {int((dest.dest == 'concept topic').sum())}, Other skills "
          f"{int((dest.dest == 'Other skills').sum())}. Most common receiving topics: "
          + "; ".join(f"{k} ({v})" for k, v in top_to.items()) + ".",
          "- **Bucket sizes:** Other tools " + ", ".join(f"{k} {v}" for k, v in ot.items()) + "; Other skills "
          + ", ".join(f"{s} {int(size.get(c, 0))}" for s, c in bucket.items()) + ".",
          "", "| flagged | before (v1 tool layer) | after (v2) |", "|---|---|---|",
          f"| concept topics only | {pct(con_old.flag.isin(T.FLAGGED))} | {pct(con_new.flag.isin(T.FLAGGED))} |",
          f"| overall (all nodes; buckets flagged, vendor not) | {pct(old.flag.isin(T.FLAGGED))} | {pct(nm.flag.isin(T.FLAGGED))} |",
          "", f"- Concept hierarchy (Ward, cut rule unchanged): {stab.removeprefix('- ')}",
          f"- Nodes: {len(con_new)} concept topics, {int((nm.node == 'tools family').sum())} tool nodes, "
          f"{len(extra)} Other-skills buckets. Cross-sector flag on {int(sk.cross_sector.sum())} skills.",
          "", "Examples of 'no' moves:", ""]
    ex = dest.sample(min(10, len(dest)), random_state=42)
    md += [f"- {lab.get(k, k)} → " + (nmi.name[S4.tid(t)] if t < SKILL_BUCKET0 else f"Other skills (cos {c})")
           for k, t, c in zip(ex.skill_key, ex.to, ex.cos)]
    (REP / "tools_v2_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
