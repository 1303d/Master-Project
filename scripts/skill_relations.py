"""Skill relationships on the final Sprint 3-4 run (plan: docs/skill_relations_plan.md). DRY RUN ONLY for now:
free edges are computed, the LLM step is only projected (count_tokens is free), nothing is submitted.

  python scripts/skill_relations.py --dry-run

Relation types: same_as (entity resolution), product_of (weak -> strong: vendor name pattern, ESCO broader links;
LLM later for the remaining tool-type skills), related_to (within-sector co-occurrence, >= 3 shared postings and
P(B|A) >= 0.3, directed), is_a (skill -> topic -> L2 -> L3 -> L4).
Output (local, gitignored): <run>/relations_draft/skill_relations_draft.csv, relations_sample_50.xlsx, counts.json.
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
RUN = ROOT / "data/processed/sprint3_batch3s_2026-11-18"
CER, S4 = RUN / "canonical_er", RUN / "sprint4_er"
OUT = RUN / "relations_draft"
SECTORS = ROOT / "data/batch/batch3s_2000_ids.csv"
MIN_SHARED, MIN_COND, PER_REQ = 3, 0.3, 25
# vendor prefix -> candidate platform skill keys (first that exists is the target)
VENDORS = {"aws": ["aws", "amazon web services"], "amazon": ["aws", "amazon web services"],
           "azure": ["azure", "microsoft azure"], "microsoft azure": ["azure", "microsoft azure"],
           "google cloud": ["google cloud platform", "gcp"], "gcp": ["google cloud platform", "gcp"],
           "sap": ["sap"], "oracle": ["oracle"], "salesforce": ["salesforce"], "ibm": ["ibm"],
           "cisco": ["cisco"], "vmware": ["vmware"], "adobe": ["adobe"], "apache": ["apache"],
           "atlassian": ["atlassian"], "servicenow": ["servicenow"], "snowflake": ["snowflake"],
           "databricks": ["databricks"], "red hat": ["red hat"], "palo alto": ["palo alto networks"]}


def sid(name):
    return "SK" + hashlib.sha1(name.encode()).hexdigest()[:10]


def edge(s, t, typ, score, sector, src):
    return {"source_skill_id": sid(s), "target_skill_id": sid(t), "relation_type": typ, "score": score,
            "sector": sector, "evidence_source": src, "source_name": s, "target_name": t}


def same_as():
    er = pd.read_csv(CER / "entity_resolution.csv", keep_default_na=False).drop_duplicates("alias_canonical")
    er = er[er.alias_canonical != er.canonical_name]
    return [edge(r.alias_canonical, r.canonical_name, "same_as", 1.0, "",
                 "entity_resolution:" + r.method) for r in er.itertuples()]


def product_of_names(keys):
    ks, out = set(keys), []
    for k in keys:
        for v in sorted(VENDORS, key=len, reverse=True):
            if k.startswith(v + " ") and len(k) > len(v) + 1:
                t = next((c for c in VENDORS[v] if c in ks), None)
                if t and t != k:
                    out.append(edge(k, t, "product_of", 1.0, "", f"name_pattern:{v}"))
                break
    return out


def product_of_esco(keys):
    """both skills linked exactly / normalised to ESCO concepts and ESCO lists one as broader of the other."""
    links = pd.read_csv(CER / "skill_links.csv", keep_default_na=False)
    links = links[(links.verdict == "known_skill") & links.source.str.startswith("ESCO") & (links.match != "meaning")]
    by_uri = links.groupby("ref_id").skill.agg(list)
    b = pd.read_csv(ROOT / "data/reference/esco_lochan/broaderRelationsSkillPillar_en.csv")
    b = b[b.conceptUri.isin(by_uri.index) & b.broaderUri.isin(by_uri.index)]
    return [edge(s, t, "product_of", 1.0, "", "esco_broader") for r in b.itertuples()
            for s in by_uri[r.conceptUri] for t in by_uri[r.broaderUri] if s != t]


def related_to():
    men = pd.read_csv(RUN / "prepared_mentions.csv", keep_default_na=False, usecols=["posting_id", "skill_key"])
    al = pd.read_csv(CER / "aliases.csv", keep_default_na=False).set_index("skill_key").canonical_key
    men = men.assign(er=men.skill_key.map(al)).drop_duplicates(["er", "posting_id"])
    sec = pd.read_csv(SECTORS).set_index("posting_id").sector
    men["sector"] = men.posting_id.map(sec)
    out = []
    for s, g in men.groupby("sector"):
        sk = sorted(g.er.unique())
        pos = {k: i for i, k in enumerate(sk)}
        pid = {p: i for i, p in enumerate(sorted(g.posting_id.unique()))}
        X = sparse.csr_matrix((np.ones(len(g)), (g.er.map(pos), g.posting_id.map(pid))), shape=(len(sk), len(pid)))
        n = np.asarray(X.sum(axis=1)).ravel()
        Co = (X @ X.T).tocoo()
        keep = (Co.row != Co.col) & (Co.data >= MIN_SHARED)
        r, c, d = Co.row[keep], Co.col[keep], Co.data[keep]
        cond = d / n[r]  # P(B | A) with A = row
        ok = cond >= MIN_COND
        out += [edge(sk[a], sk[b], "related_to", round(float(p), 3), s, f"cooccurrence:{int(x)}_shared")
                for a, b, p, x in zip(r[ok], c[ok], cond[ok], d[ok])]
    return out


def is_a():
    m = pd.read_csv(S4 / "skill_membership.csv", keep_default_na=False)
    h = pd.read_csv(S4 / "hierarchy.csv", keep_default_na=False)
    out = [{"source_skill_id": sid(r.skill_key), "target_skill_id": r.topic_id, "relation_type": "is_a", "score": 1.0,
            "sector": "", "evidence_source": "hdbscan_topic", "source_name": r.skill_key, "target_name": r.topic_id}
           for r in m.itertuples()]
    for a, b in (("topic_id", "L2"), ("L2", "L3"), ("L3", "L4")):
        for x, y in h[[a, b]].drop_duplicates().itertuples(index=False):
            out.append({"source_skill_id": x, "target_skill_id": y, "relation_type": "is_a", "score": 1.0, "sector": "",
                        "evidence_source": "ward_hierarchy", "source_name": x, "target_name": y})
    return out


def is_acronym(label):
    return sum(ch.isupper() for ch in label) >= 2 and not any(ch.islower() for ch in label)


def llm_projection(u, covered):
    """tool-type = linked to O*NET software, or an acronym label; not yet covered by a free product_of edge."""
    links = pd.read_csv(CER / "skill_links.csv", keep_default_na=False).set_index("skill")
    tool = u[u.skill_key.map(lambda k: k in links.index and links.verdict[k] == "known_skill"
                             and links.source[k].startswith("O*NET software")) | u.display_label.map(is_acronym)]
    todo = tool[~tool.skill_key.isin(covered)]
    import llm_batch as L
    from env_file import load
    load()
    import anthropic
    system = ("For each tool-type skill from job postings, name the broader product or platform it belongs to "
              "(e.g. EKS -> AWS), or 'none' if unsure. Input: skill name + 2 evidence quotes.")  # draft; final prompt file later
    schema = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {"items": {
        "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["skill_id", "parent"],
                                   "properties": {"skill_id": {"type": "string"}, "parent": {"type": "string"}}}}}}
    ev = u.set_index("skill_key").evidence_phrase
    pl = [(f"p{i // PER_REQ:04d}", {"skills": [{"skill_id": f"S{j:05d}", "name": r.display_label,
                                                "evidence": [ev[r.skill_key], ev[r.skill_key]]}
                                               for j, r in enumerate(todo.iloc[i:i + PER_REQ].itertuples(), i)]})
          for i in range(0, len(todo), PER_REQ)]
    cost = L.projected(anthropic.Anthropic(), system, pl, schema, out_guess=1500)
    return len(tool), len(todo), len(pl), cost


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", required=True, help="only mode for now (plan stage)")
    ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    u = pd.read_csv(CER / "unique_skills.csv", keep_default_na=False)
    keys = u.skill_key.tolist()
    parts = {"same_as": same_as(), "product_of (name pattern)": product_of_names(keys),
             "product_of (ESCO broader)": product_of_esco(keys), "related_to": related_to(), "is_a": is_a()}
    df = pd.DataFrame([e for v in parts.values() for e in v]).drop_duplicates(
        ["source_skill_id", "target_skill_id", "relation_type", "sector"])
    counts = {k: len(v) for k, v in parts.items()}
    rel = df[df.relation_type == "related_to"]
    top5 = rel.sort_values("score", ascending=False).groupby(["source_skill_id", "sector"]).head(5)
    counts["related_to after max-5 per skill and sector"] = len(top5)
    counts["related_to per sector"] = rel.sector.value_counts().to_dict()
    covered = set(df[df.relation_type == "product_of"].source_name)
    n_tool, n_todo, n_req, cost = llm_projection(u, covered)
    counts["llm_product_of"] = {"tool_type_skills": n_tool, "not_covered_by_free_edges": n_todo, "requests": n_req,
                                "projected_usd_at_1500_out": round(cost, 4)}
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "skill_relations_draft.csv", index=False)
    (OUT / "counts.json").write_text(json.dumps(counts, indent=2), encoding="utf-8")
    # 50-edge review sample (seed 42): 10 same_as, 15 product_of, 25 related_to
    s = pd.concat([df[df.relation_type == t].sample(min(n, (df.relation_type == t).sum()), random_state=42)
                   for t, n in (("same_as", 10), ("product_of", 15), ("related_to", 25))])
    s = s[["source_name", "relation_type", "target_name", "score", "sector", "evidence_source"]].assign(check="")
    with pd.ExcelWriter(OUT / "relations_sample_50.xlsx", engine="openpyxl") as w:
        s.to_excel(w, index=False, sheet_name="sample")
        from openpyxl.worksheet.datavalidation import DataValidation
        ws = w.sheets["sample"]
        dv = DataValidation(type="list", formula1='"correct,wrong"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"G2:G{len(s) + 1}")
        for col, wd in zip("ABCDEFG", (32, 12, 32, 8, 10, 28, 10)):
            ws.column_dimensions[col].width = wd
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
