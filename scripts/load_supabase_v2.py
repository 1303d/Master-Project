"""Load the final run into Supabase schema v2 (public), see docs/data_model.md and sql/schema_v2.sql.

  python scripts/load_supabase_v2.py --dry-run   # build and check all tables locally, print row counts
  python scripts/load_supabase_v2.py             # create schema v2 in public (must be empty) + COPY the 9 tables

Never stores posting descriptions, company names, contacts or Lightcast labels. Evidence = extraction evidence with
contacts masked (gold_tool.hide_contacts) and the posting's company name replaced by "[company]".
The connection string comes from the secrets file (SUPABASE_DB_URL) and is never printed.
"""
import argparse, os, re, sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
RUN = ROOT / "data/processed/sprint3_batch3s_2026-11-18"
CER, FIN, TOOLS = RUN / "canonical_er", RUN / "sprint4_er_final", RUN / "sprint4_er_tools"
TYPED = ROOT / "data/batch/runs/batch3s_v9a_claude-sonnet-5-5_2026-11-17/typed_claude-sonnet-5-5_batch3s_v9a.csv"
ORDER = ["postings", "skills", "skill_statements", "entity_resolution", "reference_links", "topics",
         "topic_membership", "hierarchy", "skill_relations"]


def clean_evidence(ev, company):
    from gold_tool import hide_contacts
    out = hide_contacts(ev) if ev else ev
    if company and len(company) >= 3:
        out = re.sub(re.escape(company), "[company]", out, flags=re.I)
    return out


def build():
    ids = pd.read_csv(ROOT / "data/batch/batch3s_2000_ids.csv")
    raw = pd.read_csv(ROOT / "data/batch/batch3s_2000.csv", usecols=["posting_id", "title", "company_name"],
                      keep_default_na=False)
    rm = pd.read_csv(ROOT / "config/role_onet_map.csv").drop_duplicates("role_group").set_index("role_group").task_role_group
    postings = ids.merge(raw[["posting_id", "title"]], on="posting_id", how="left").assign(
        task_role_group=lambda d: d.role_group.map(rm), source="kaggle_linkedin_2024")[
        ["posting_id", "sector", "role_group", "task_role_group", "title", "source"]]

    er = pd.read_csv(CER / "entity_resolution.csv", keep_default_na=False)
    sid = er.drop_duplicates("canonical_name").set_index("canonical_name").canonical_skill_id
    u = pd.read_csv(CER / "unique_skills.csv", keep_default_na=False)
    import tool_layer as T
    share = T.tool_share(T.mentions())
    mem = pd.read_csv(FIN / "skill_membership.csv", keep_default_na=False)
    lib = set(pd.read_csv(CER / "library_3s_final/library.csv", keep_default_na=False).skill_key)
    tree = mem.drop_duplicates("skill_key").set_index("skill_key").tree
    skills = pd.DataFrame({"canonical_skill_id": u.skill_key.map(sid), "skill_key": u.skill_key,
                           "display_label": u.display_label, "mention_count": u.mention_count,
                           "posting_count": u.posting_count,
                           "kind": u.skill_key.map(share).gt(0.5).map({True: "tool", False: "concept"}),
                           "tree": u.skill_key.map(tree).fillna("Noise"), "cross_sector": u.skill_key.isin(lib)})

    typed = pd.read_csv(TYPED, keep_default_na=False)
    pm = pd.read_csv(RUN / "prepared_mentions.csv", keep_default_na=False, usecols=["statement_id", "skill_key"])
    al = pd.read_csv(CER / "aliases.csv", keep_default_na=False).set_index("skill_key").canonical_key
    st = typed.merge(pm, on="statement_id", how="inner")
    comp = raw.set_index("posting_id").company_name
    st["evidence_masked"] = [clean_evidence(e, comp.get(p, "")) for e, p in zip(st.evidence, st.posting_id)]
    st["canonical_skill_id"] = st.skill_key.map(al).map(sid)
    statements = st.rename(columns={"type": "skill_type"})[
        ["statement_id", "posting_id", "skill", "evidence_masked", "skill_type", "skill_key", "canonical_skill_id",
         "model", "prompt_version"]]

    entity = er.rename(columns={"group": "er_group"})[
        ["raw_name", "alias_rules", "alias_canonical", "canonical_skill_id", "method", "er_group", "llm_verdict",
         "stated_meaning"]]

    lk = pd.read_csv(CER / "skill_links.csv", keep_default_na=False)
    refs = pd.DataFrame({"canonical_skill_id": lk.skill.map(sid), "verdict": lk.verdict, "source": lk.source,
                         "ref_label": lk.ref_label, "ref_id": lk.ref_id, "match": lk.match,
                         "score": pd.to_numeric(lk.score, errors="coerce")})

    tn = pd.read_csv(FIN / "topic_names.csv", keep_default_na=False)
    rt = pd.read_csv(TOOLS / "tool_routes.csv", keep_default_na=False).drop_duplicates("cluster")
    route = dict(zip(rt.cluster.map(lambda c: f"T{int(c):04d}"), rt.route))
    topics = pd.DataFrame({"topic_id": tn.topic_id, "name": tn.name, "node": tn.node, "route": tn.topic_id.map(route),
                           "flag": tn.flag, "n_members": tn.n_members,
                           "parent_family": tn.parent_family.replace("", None)})

    nd = pd.read_csv(FIN / "noise_display.csv", keep_default_na=False)
    nd = nd[nd.status == "assigned"]
    membership = pd.concat([
        pd.DataFrame({"canonical_skill_id": mem.skill_key.map(sid), "topic_id": mem.topic_id, "low_confidence": False}),
        pd.DataFrame({"canonical_skill_id": nd.skill_key.map(sid), "topic_id": nd.display_topic_id, "low_confidence": True})],
        ignore_index=True)

    h = pd.read_csv(FIN / "hierarchy.csv", keep_default_na=False)
    tools_h = mem[mem.tree == "Tools"].drop_duplicates("topic_id")[["topic_id", "L2", "L3", "L4"]]
    hierarchy = pd.concat([h[["topic_id", "L2", "L3", "L4", "is_transversal"]],
                           tools_h.assign(is_transversal=None)], ignore_index=True)
    hierarchy.columns = ["topic_id", "l2", "l3", "l4", "is_transversal"]
    hierarchy["is_transversal"] = hierarchy.is_transversal.map(
        lambda v: None if v in (None, "") else str(v).lower() == "true")

    rel = pd.read_csv(RUN / "relations_draft/skill_relations_draft.csv", keep_default_na=False)
    po = pd.read_csv(RUN / "relations_draft/product_of_llm.csv", keep_default_na=False)
    po = po[po.matched_skill != ""]
    rel = pd.concat([rel[["source_skill_id", "target_skill_id", "relation_type", "score", "sector", "evidence_source"]],
                     pd.DataFrame({"source_skill_id": po.skill_key.map(sid), "target_skill_id": po.matched_skill.map(sid),
                                   "relation_type": "product_of", "score": 1.0, "sector": "", "evidence_source": "llm"})],
                    ignore_index=True)
    relations = rel.rename(columns={"target_skill_id": "target_id"}).assign(status="draft").drop_duplicates(
        ["source_skill_id", "target_id", "relation_type", "sector"])
    return dict(postings=postings, skills=skills, skill_statements=statements, entity_resolution=entity,
                reference_links=refs, topics=topics, topic_membership=membership, hierarchy=hierarchy,
                skill_relations=relations)


def check(t):
    sk = set(t["skills"].canonical_skill_id)
    assert t["skills"].canonical_skill_id.notna().all() and t["skills"].canonical_skill_id.is_unique
    for name, col in (("skill_statements", "canonical_skill_id"), ("entity_resolution", "canonical_skill_id"),
                      ("reference_links", "canonical_skill_id"), ("topic_membership", "canonical_skill_id")):
        bad = ~t[name][col].isin(sk)
        assert not bad.any(), f"{name}: {int(bad.sum())} rows with unknown {col}"
    assert t["skill_statements"].posting_id.isin(set(t["postings"].posting_id)).all()
    tp = set(t["topics"].topic_id)
    assert t["topic_membership"].topic_id.isin(tp).all() and t["hierarchy"].topic_id.isin(tp).all()
    assert t["topics"].parent_family.dropna().isin(tp).all()
    assert t["skill_statements"].evidence_masked.str.contains(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", regex=True).sum() == 0
    assert not t["topic_membership"].duplicated(["canonical_skill_id", "topic_id"]).any()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    t = build()
    check(t)
    print("built: " + ", ".join(f"{k} {len(v):,}" for k, v in t.items()))
    if a.dry_run:
        return
    from env_file import load
    load("SUPABASE_DB_URL")
    import psycopg
    with psycopg.connect(os.environ["SUPABASE_DB_URL"]) as c:
        n = c.execute("select count(*) from information_schema.tables where table_schema = 'public'").fetchone()[0]
        if n:
            sys.exit(f"public has {n} tables/views: refusing to create schema v2 on top of them")
        c.execute((ROOT / "sql/schema_v2.sql").read_text(encoding="utf-8"))
        for name in ORDER:
            df = t[name].astype(object).where(t[name].notna(), None)
            cols = ", ".join(df.columns)
            with c.cursor().copy(f"COPY {name} ({cols}) FROM STDIN") as cp:
                for row in df.itertuples(index=False):
                    cp.write_row(row)
        c.commit()
        counts = {k: c.execute(f"select count(*) from {k}").fetchone()[0] for k in ORDER}
    print("loaded: " + ", ".join(f"{k} {v:,}" for k, v in counts.items()))
    assert all(counts[k] == len(t[k]) for k in ORDER), "row count mismatch after load"


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    import egress_guard
    if not egress_guard.take_flag():
        raise SystemExit(f"STOP: Supabase v2 load uses Supabase egress. {egress_guard.WHY}")
    main()
