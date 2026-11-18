"""Tool layer reorganisation: a post-Sprint-4 presentation layer on the final run (rules: data/eval/LOG.md,
"Tool layer reorganisation"). The clustering run itself is unchanged.

  python scripts/tool_layer.py --dry-run   # routes, dissolved topics, naming cost projection (no API call)
  python scripts/tool_layer.py             # + naming (claude-sonnet-5-5, go if < $0.50), concept hierarchy, Tools branch

Outputs (local): <run>/sprint4_er_tools/ (topic_names.csv, hierarchy.csv, skill_membership.csv, tool_routes.csv),
canonical_er/clusters/tools/assignments.csv, canonical_er/library_3s_tools/. Report: reports/sprint4_3s_er_tools/.
"""
import argparse, subprocess, sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sprint4_3s as S4  # noqa: E402

RUN = S4.RUN
CER = RUN / "canonical_er"
BASE_CL = CER / "clusters/hdbscan_10_umap10_ms1"
TOOLS_CL, CONCEPT_CL = CER / "clusters/tools", CER / "clusters/tools_concept_only"
LIB = CER / "library_3s_tools"
OUT, REP = RUN / "sprint4_er_tools", ROOT / "reports/sprint4_3s_er_tools"
TYPED = ROOT / "data/batch/runs/batch3s_v9a_claude-sonnet-5-5_2026-11-17/typed_claude-sonnet-5-5_batch3s_v9a.csv"
SECTORS = ROOT / "data/batch/batch3s_2000_ids.csv"
SECTOR_ORDER = ["AI/Data", "IT", "Legal"]
MIN_TOPIC, MIN_NODE, FAMILY0, MAX_USD, FIRST_CHUNK = 5, 3, 20000, 0.50, 20
ROUTES = ["vendor family", "Lightcast sub-category", "ESCO group", "O*NET category", "other tools"]
FLAGGED = {"vague", "mixed", "not_a_skill", "bucket"}  # buckets count as flagged (LOG.md)
STATS = {}


def mentions():
    men = pd.read_csv(RUN / "prepared_mentions.csv", keep_default_na=False, usecols=["statement_id", "posting_id", "skill_key"])
    al = pd.read_csv(CER / "aliases.csv", keep_default_na=False).set_index("skill_key").canonical_key
    typ = pd.read_csv(TYPED, usecols=["statement_id", "type"]).set_index("statement_id")["type"]
    men["er"], men["type"] = men.skill_key.map(al), men.statement_id.map(typ)
    assert men.er.notna().all() and men.type.notna().all()
    return men


def tool_share(men):
    return men.assign(t=men.type == "tool").groupby("er").t.mean()


def sector_of(men):
    sec = pd.read_csv(SECTORS).set_index("posting_id").sector
    c = men.drop_duplicates(["er", "posting_id"]).assign(s=lambda d: d.posting_id.map(sec))
    return c.groupby(["er", "s"]).size().unstack(fill_value=0).reindex(columns=SECTOR_ORDER, fill_value=0).idxmax(axis=1)


def esco_groups():
    """ESCO concept uri -> label of the first SkillGroup above it (walking up through skills, max 6 steps)."""
    b = pd.read_csv(ROOT / "data/reference/esco_lochan/broaderRelationsSkillPillar_en.csv")
    up = {u: list(zip(g.broaderType, g.broaderUri, g.broaderLabel)) for u, g in b.groupby("conceptUri")}

    def group(uri):
        for _ in range(6):
            nxt = up.get(uri, [])
            sg = [lab for t, _, lab in nxt if t == "SkillGroup"]
            if sg:
                return sg[0]
            if not nxt:
                return None
            uri = nxt[0][1]
        return None
    return group


def lightcast_subcats():
    """(library sector, lowercased Lightcast name) -> sub-category. Reads sector, skill_name, lightcast_subcategory only
    (decision columns are never read). Labels stay local (LOG.md)."""
    out = {}
    for f in sorted((ROOT / "sprint-5").glob("lightcast_reference_library_*.xlsx")):
        d = pd.read_excel(f, sheet_name="Library", usecols=["sector", "skill_name", "lightcast_subcategory"])
        d = d.dropna(subset=["skill_name", "lightcast_subcategory"])
        d = d[~d.skill_name.astype(str).str.upper().str.startswith("EXAMPLE")]
        lib = f.stem.removeprefix("lightcast_reference_library_").replace("_", "/")
        for n, sc in zip(d.skill_name.astype(str), d.lightcast_subcategory.astype(str)):
            out.setdefault((lib, n.strip().lower()), sc.strip())
    return out


def vendor_map(skills, keys):
    """skill -> vendor family key: name pattern first, then the LLM parent (a matched skill, or a parent named by >= 3 tools)."""
    from entity_resolution import norm
    from skill_relations import VENDORS
    rel = pd.read_csv(RUN / "relations_draft/skill_relations_draft.csv", keep_default_na=False)
    po = rel[(rel.relation_type == "product_of") & rel.evidence_source.str.startswith("name_pattern")]
    fam = dict(zip(po.source_name, po.target_name))
    f = RUN / "relations_draft/product_of_llm.csv"
    if f.exists():
        llm = pd.read_csv(f, keep_default_na=False)
        llm = llm[~llm.parent.str.lower().isin(["", "none"])].copy()
        ks = set(keys)

        def key(p, m):
            n = norm(p)
            if n in VENDORS:  # same family key as the name pattern (e.g. "Microsoft Azure" -> azure)
                return next((c for c in VENDORS[n] if c in ks), m or p)
            return m or n
        llm["fam"] = [key(p, m) for p, m in zip(llm.parent, llm.matched_skill)]
        n_by = llm.groupby("fam").size()
        llm = llm[(llm.matched_skill != "") | llm.fam.map(n_by).ge(3) | llm.fam.isin(ks)]
        for k, v in zip(llm.skill_key, llm.fam):
            fam.setdefault(k, v)
        spell = llm.groupby("fam").parent.agg(lambda x: x.mode().iloc[0]).to_dict()
    else:
        spell = {}
    platforms = set(fam.values())
    lab = pd.read_csv(CER / "unique_skills.csv", keep_default_na=False).set_index("skill_key").display_label
    labels = {v: (lab[v] if v in lab.index else spell.get(v, v)) for v in platforms}
    return {k: (fam.get(k) or (k if k in platforms else None)) for k in skills}, labels


def routes(skills, sec):
    """skills: canonical keys -> [(skill_key, [(route, family), ...])] in LOG.md order, and vendor labels."""
    keys = pd.read_csv(CER / "unique_skills.csv", keep_default_na=False).skill_key.tolist()
    vend, vlabels = vendor_map(skills, keys)
    lc = pd.read_csv(RUN / "canonical/skill_links_3ref.csv", keep_default_na=False).set_index("skill")
    lc = lc[lc.lc_match != "none"]
    subcat = lightcast_subcats()
    libs = sorted({l for l, _ in subcat})
    links = pd.read_csv(CER / "skill_links.csv", keep_default_na=False)
    links = links[links.verdict == "known_skill"].set_index("skill")
    group = esco_groups()
    sw = pd.read_csv(ROOT / "data/reference/onet/Software Skills.txt", sep="	", dtype=str)
    onet_cat = sw.groupby("Workplace Example")["Element Name"].agg(lambda s: s.mode().iloc[0])
    out = []
    for k in skills:  # every available route in LOG.md order; the last one is always the sector bucket
        c = []
        if vend.get(k):
            c.append(("vendor family", vend[k]))
        if k in lc.index:
            name = lc.lc_ref_label[k].strip().lower()
            order = [sec[k]] + [l for l in libs if l != sec[k]]
            sc = next((subcat[(l, name)] for l in order if (l, name) in subcat), None)
            if sc:
                c.append(("Lightcast sub-category", sc))
        if k in links.index:
            l = links.loc[k]
            if l.source.startswith("ESCO") and group(l.ref_id):
                c.append(("ESCO group", group(l.ref_id)))
            elif l.source == "O*NET software" and l.ref_label in onet_cat.index:
                c.append(("O*NET category", onet_cat[l.ref_label]))
            elif l.source == "O*NET software category":
                c.append(("O*NET category", l.ref_label))
        c.append(("other tools", f"Other tools ({sec[k]})"))
        out.append((k, c))
    return out, vlabels


def resolve(cands):
    """first route per skill; nodes (not buckets) with < MIN_NODE members push their members to the next route."""
    from collections import Counter
    pos = {k: 0 for k, _ in cands}
    cd = dict(cands)
    first = Counter(c[0] for _, c in cands)
    while True:
        cur = {k: cd[k][pos[k]] for k in pos}
        size = Counter(cur.values())
        small = {f for f, n in size.items() if n < MIN_NODE and f[0] != "other tools"}
        if not small:
            break
        for k, f in cur.items():
            if f in small:
                pos[k] += 1
                while cd[k][pos[k]][0] == "vendor family":  # merge into a reference route or the bucket only
                    pos[k] += 1
    r = pd.DataFrame([(k, *cur[k], cd[k][0][0]) for k in pos], columns=["skill_key", "route", "family", "first_route"])
    return r, len(first), r.groupby(["route", "family"]).ngroups


def build(dry):
    asg = pd.read_csv(BASE_CL / "assignments.csv", keep_default_na=False)
    names = pd.read_csv(RUN / "sprint4_er/topic_names.csv", keep_default_na=False)
    men = mentions()
    share = tool_share(men)
    asg["is_tool"] = asg.skill_key.map(share) > 0.5
    sec = sector_of(men)
    # tools leave their topics; topics left with < 5 members dissolve and their remaining members are routed too
    left = asg[(asg.cluster >= 0) & ~asg.is_tool].groupby("cluster").size()
    lost = asg[(asg.cluster >= 0) & asg.is_tool].groupby("cluster").size()
    dissolved = set(lost.index) - set(left[left >= MIN_TOPIC].index)
    move = asg.is_tool | asg.cluster.isin(dissolved)
    cands, vlabels = routes(asg.skill_key[move].tolist(), sec)
    r, n_before, n_after = resolve(cands)
    print(f"tool nodes before merge {n_before}, after {n_after}")
    STATS.update(nodes_before=n_before, nodes_after=n_after)
    fam = {f: FAMILY0 + n for n, f in enumerate(sorted(set(zip(r.route, r.family)), key=lambda x: (ROUTES.index(x[0]), x[1])))}
    r["cluster"] = [fam[(a, b)] for a, b in zip(r.route, r.family)]
    r["from_topic"] = r.skill_key.map(asg.set_index("skill_key").cluster).map(lambda t: S4.tid(t) if t >= 0 else "noise")
    r["is_tool"] = r.skill_key.map(asg.set_index("skill_key").is_tool)
    new = asg.drop(columns="is_tool").copy()
    new.loc[move, "cluster"] = new.skill_key[move].map(r.set_index("skill_key").cluster).values
    changed = set(lost.index) - dissolved
    print(f"tools {int(asg.is_tool.sum())} of {len(asg)} skills ({int((asg.is_tool & (asg.cluster == -1)).sum())} were noise); "
          f"topics losing tools {len(lost)}, dissolved {len(dissolved)} (their {int((move & ~asg.is_tool).sum())} "
          f"concept members routed too); routes {r.route.value_counts().to_dict()}; family nodes {len(fam)}")
    for d in (TOOLS_CL, CONCEPT_CL, OUT):
        d.mkdir(parents=True, exist_ok=True)
    new.to_csv(TOOLS_CL / "assignments.csv", index=False)
    new.assign(cluster=new.cluster.where(new.cluster < FAMILY0, -1)).to_csv(CONCEPT_CL / "assignments.csv", index=False)
    r.to_csv(OUT / "tool_routes.csv", index=False)
    if not (LIB / "library.csv").exists():
        subprocess.run([sys.executable, str(ROOT / "src/build_library.py"), "--mentions", str(RUN / "prepared_mentions.csv"),
                        "--aliases", str(CER / "aliases.csv"), "--run", str(TOOLS_CL), "--out-dir", str(LIB),
                        "--sectors", str(SECTORS)], check=True)
    # naming: changed concept topics + reference-category nodes (LLM); vendor nodes = vendor name; buckets fixed
    size = r.groupby("cluster").size()
    fixed = [{"topic_id": S4.tid(c), "name": vlabels.get(f, f) if a == "vendor family" else f,
              "flag": "vendor" if a == "vendor family" else "bucket",
              "reason": "named by the vendor (no LLM)" if a == "vendor family" else "no vendor or reference category",
              "n_members": int(size[c]), "central_skills": ""}
             for (a, f), c in fam.items() if a in ("vendor family", "other tools")]
    only = {S4.tid(t) for t in changed} | {S4.tid(c) for (a, _), c in fam.items() if a not in ("vendor family", "other tools")}
    keep = names[names.topic_id.isin({S4.tid(t) for t in new.cluster.unique() if 0 <= t < FAMILY0}) & ~names.topic_id.isin(only)]
    keep = pd.concat([keep, pd.DataFrame(fixed)], ignore_index=True)
    S4.C, S4.CL, S4.LIB, S4.OUT, S4.REP = CER, TOOLS_CL, LIB, OUT, REP
    S4.RUN_ID, S4.MAX_USD, S4.ONLY, S4.CARRY = "sprint4_3s_naming_er_tools", MAX_USD, only, keep.copy()
    S4.OUT_GUESS = 1500  # ledger-based projection (LOG.md)
    if dry:
        S4.name(argparse.Namespace(dry_run=True))
        return asg, names, r, fam, changed, dissolved
    led = lambda: pd.read_csv(ROOT / "data/eval/spend_ledger.csv").query("run_id == @S4.RUN_ID").usd
    S4.LIMIT = FIRST_CHUNK
    S4.name(argparse.Namespace(dry_run=False))
    n_req = -(-len(only) // S4.BATCH)
    spent, done = float(led().sum()), len(led())
    total = spent + (n_req - done) * spent / max(1, done)
    print(f"naming first chunk: {done} requests ${spent:.4f}; projected total ${total:.4f} (go if < ${MAX_USD})")
    if total >= MAX_USD:
        sys.exit("STOP: projected naming total is not under the go limit.")
    S4.LIMIT = None
    S4.name(argparse.Namespace(dry_run=False))
    return asg, names, r, fam, changed, dissolved


def tree(asg, names, r, fam, changed, dissolved):
    S4.CL = CONCEPT_CL
    S4.hierarchy(argparse.Namespace())  # Ward + cut rule on concept topics only (tools are -1 in this file)
    tn = pd.read_csv(OUT / "topic_names.csv", keep_default_na=False)
    tn["family_key"] = tn.topic_id.map({S4.tid(c): f for (_, f), c in fam.items()}).fillna("")
    tn["node"] = tn.topic_id.map(lambda t: "tools family" if int(t[1:]) >= FAMILY0 else "concept topic")
    tn.to_csv(OUT / "topic_names.csv", index=False)
    lib = set(pd.read_csv(LIB / "library.csv", keep_default_na=False).skill_key)
    sk = pd.read_csv(OUT / "skill_membership.csv", keep_default_na=False).assign(tree="Concept")
    t = r.merge(asg[["skill_key", "display_label", "mention_count"]], on="skill_key")
    t = t.assign(topic_id=t.cluster.map(S4.tid), L2="Tools: " + t.route, L3="", L4="Tools", branch="Tools", tree="Tools")
    sk = pd.concat([sk, t[sk.columns.drop("tree").tolist() + ["tree"]]], ignore_index=True)
    sk["cross_sector"] = sk.skill_key.isin(lib)
    sk.to_csv(OUT / "skill_membership.csv", index=False)
    return tn, sk


def report(asg, names, r, fam, changed, dissolved, tn, sk):
    base_flag = names.set_index("topic_id").flag
    concept_after = tn[tn.node == "concept topic"]
    fam_after = tn[tn.node == "tools family"]
    concept_ids_before = set(concept_after.topic_id)
    fb = base_flag[base_flag.index.isin(concept_ids_before)].isin(FLAGGED)
    pct = lambda s: f"{int(s.sum())}/{len(s)} = {s.mean():.1%}"
    summ = (REP / "summary.md").read_text(encoding="utf-8")
    stab = next(l for l in summ.splitlines() if l.startswith("- Stability"))
    by_route = r.groupby("route").agg(skills=("skill_key", "size"), tools=("is_tool", "sum"), nodes=("cluster", "nunique"))
    md = ["# Tool layer reorganisation (presentation layer on the final run)", "",
          "Rules: data/eval/LOG.md (\"Tool layer reorganisation\"). Clustering unchanged; tools = extraction type 'tool' "
          "in > 50% of mentions.", "",
          f"- Tools: {int(asg.is_tool.sum())} of {len(asg)} skills ({int((asg.is_tool & (asg.cluster == -1)).sum())} were "
          f"HDBSCAN noise). Topics that lost tools: {len(changed) + len(dissolved)}; dissolved (< {MIN_TOPIC} left): "
          f"{len(dissolved)}, whose {int((~r.is_tool.astype(bool)).sum())} concept members were routed with the tools.",
          "", "| route | skills moved | of which tools | nodes |", "|---|---|---|---|"]
    md += [f"| {k} | {v.skills} | {int(v.tools)} | {v.nodes} |" for k, v in by_route.reindex(ROUTES).dropna().iterrows()]
    oth = sk[(sk.tree == "Tools") & (sk.L2 == "Tools: other tools")]
    md += ["", "- Still in 'Other tools (<sector>)': " + ", ".join(
        f"{n.removeprefix('Other tools (').rstrip(')')} {c}" for n, c in r[r.route == "other tools"].family.value_counts().sort_index().items())
        + f" (total {int((r.route == 'other tools').sum())}; of which tools {int(r[r.route == 'other tools'].is_tool.sum())})"]
    led = pd.read_csv(ROOT / "data/eval/spend_ledger.csv")
    cost = {k: float(led[led.run_id == k].usd.sum()) for k in ("product_of_v1", "sprint4_3s_naming_er_tools")}
    md += [f"- Tool nodes: {STATS['nodes_before']} before the < {MIN_NODE} merge, {STATS['nodes_after']} after "
           f"(vendor families named by the vendor; reference categories LLM-named).",
           f"- Cost: product_of ${cost['product_of_v1']:.3f} + naming ${cost['sprint4_3s_naming_er_tools']:.3f} = "
           f"${sum(cost.values()):.3f}."]
    md += ["", "| | before | after |", "|---|---|---|",
           f"| topics | {len(names)} | {len(concept_after)} concept topics + {len(fam_after)} tool nodes = {len(tn)} |",
           f"| flagged, concept topics only | {pct(fb)} (same topics, base names) | {pct(concept_after.flag.isin(FLAGGED))} |",
           f"| flagged, overall | {pct(base_flag.isin(FLAGGED))} | {pct(tn.flag.isin(FLAGGED))} |", "",
           f"- Concept hierarchy (Ward, cut rule unchanged): {stab.removeprefix('- ')}",
           f"- Cross-sector flag: {int(sk.cross_sector.sum())} skills ({int((sk.cross_sector & (sk.tree == 'Tools')).sum())} in the Tools branch).",
           "", "## 10 example families (largest vendor families first, then reference categories)", ""]
    sizes = sk[sk.tree == "Tools"].groupby("topic_id").size()
    ex = fam_after.assign(n=fam_after.topic_id.map(sizes), route=fam_after.topic_id.map(
        r.drop_duplicates("cluster").set_index(r.drop_duplicates("cluster").cluster.map(S4.tid)).route))
    pick = pd.concat([ex[ex.route == "vendor family"].nlargest(5, "n"), ex[~ex.route.isin(["vendor family", "other tools"])].nlargest(5, "n")])
    lab = sk.set_index("skill_key").display_label
    for f in pick.itertuples():
        m = sk[sk.topic_id == f.topic_id].sort_values("mention_count", ascending=False).skill_key
        key = "label hidden" if f.route == "Lightcast sub-category" else f.family_key
        md.append(f"- **{f.name}** [{f.route}: {key}; {f.n} skills; flag {f.flag}]: "
                  + ", ".join(lab[k] for k in m.head(12)) + (" …" if len(m) > 12 else ""))
    (REP / "tools_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    state = build(a.dry_run)
    if a.dry_run:
        return
    tn, sk = tree(*state)
    report(*state, tn, sk)


if __name__ == "__main__":
    main()
