"""Final Sprint 3-4 iteration, steps 3-5 (rules fixed in data/eval/LOG.md, "Final Sprint 3-4 iteration").

  python scripts/final_compare.py base [--dry-run]      # new base on the ER-resolved skills (canonical_er/, sprint4_er/)
  python scripts/final_compare.py compare [--dry-run]   # A co-occurrence, B definitions, C-0.3 / C-0.5 combined vectors
  python scripts/final_compare.py report                # one table + 10 example changes per method, winner rule

Everything heavy (embeddings, UMAP/HDBSCAN, stability, library-3s) runs once and is reused from disk. Naming and
hierarchy go through scripts/sprint4_3s.py (same prompt, payload, Ward cut rule, Cross-sector branch). LLM calls use
the Batch API and are cached; the projected cost is printed first (base naming go if < $1; B + all renaming < $3).
Local outputs: <run>/canonical_er*/, <run>/sprint4_er*/. Report (no posting text): reports/sprint34_final/.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import llm_batch as L  # noqa: E402
import sprint4_3s as S4  # noqa: E402

RUN = S4.RUN
CEV, CER = RUN / "canonical_ev", RUN / "canonical_er"
CLN = "hdbscan_10_umap10_ms1"
REPF = ROOT / "reports/sprint34_final"
SECTORS = ROOT / "data/batch/batch3s_2000_ids.csv"
SECTOR_ORDER = ["AI/Data", "IT", "Legal"]
BUCKET = {9001: "AI/Data", 9002: "IT", 9003: "Legal"}
FLAGGED = {"vague", "mixed", "not_a_skill", "bucket"}
MIN_SHARED, MIN_SCORE, MIN_COS, SVD_DIM, PER_REQ = 3, 0.3, 0.5, 64, 25
WEIGHTS = {"c03": 0.3, "c05": 0.5}
ENVELOPE = 3.0  # B definitions + all renaming in step 4
DEF_PROMPT = ROOT / "prompts/skill_definition_v1.txt"
DEF_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["definitions"], "properties": {
    "definitions": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                               "required": ["skill_id", "definition"],
                                               "properties": {"skill_id": {"type": "string"},
                                                              "definition": {"type": "string"}}}}}}
PY = sys.executable


def sh(*args):
    subprocess.run([PY, *map(str, args)], check=True)


def sprint3(c):
    """cluster + stability + library-3s for a canonical-like folder c (with embeddings/), each step only once."""
    if not (c / "clusters" / CLN / "assignments.csv").exists():
        sh(ROOT / "src/cluster_skills.py", "--emb-dir", c / "embeddings", "--out-dir", c / "clusters", "--method",
           "hdbscan", "--param", 10, "--min-samples", 1, "--umap-dim", 10)
    if not (c / "stability.csv").exists():
        sh(ROOT / "src/cluster_stability.py", "--emb-dir", c / "embeddings", "--out", c / "stability.csv", "--method",
           "hdbscan", "--param", 10, "--min-samples", 1)
    library(c / "clusters" / CLN, c / "library_3s")


def library(run_dir, out_dir):
    if not (out_dir / "library.csv").exists():
        sh(ROOT / "src/build_library.py", "--mentions", RUN / "prepared_mentions.csv", "--aliases", CER / "aliases.csv",
           "--run", run_dir, "--out-dir", out_dir, "--sectors", SECTORS)


def set_s4(tag, c, cl, lib, max_usd, only=None, carry=None):
    sfx = "_er" + (f"_{tag}" if tag else "")
    S4.C, S4.CL, S4.LIB = c, cl, lib
    S4.OUT, S4.REP, S4.RUN_ID = RUN / f"sprint4{sfx}", ROOT / f"reports/sprint4_3s{sfx}", f"sprint4_3s_naming{sfx}"
    S4.MAX_USD, S4.ONLY, S4.CARRY = max_usd, only, carry


def members(asg):
    return {int(t): frozenset(g.skill_key) for t, g in asg[asg.cluster >= 0].groupby("cluster")}


def renames():
    """The 2 reviewed renames: old canonical_ev topic -> member set in ER keys (LOG.md: best Jaccard >= 0.5)."""
    v = pd.read_excel(RUN / "review_flagged_topics_FINAL.xlsx")
    v = v[v.final_verdict == "rename"]
    er = pd.read_csv(CER / "entity_resolution.csv", keep_default_na=False).drop_duplicates("alias_canonical")
    m = er.set_index("alias_canonical").canonical_name
    old = pd.read_csv(CEV / "clusters" / CLN / "assignments.csv", keep_default_na=False)
    return [(r.topic_id, r.new_name, frozenset(old[old.cluster == int(r.topic_id[1:])].skill_key.map(m)))
            for r in v.itertuples()]


def apply_renames(asg):
    f = S4.OUT / "topic_names.csv"
    names = pd.read_csv(f, keep_default_na=False)
    names["review_rename"] = ""
    mem = members(asg)
    for old_id, new_name, s in renames():
        best = max(mem, key=lambda t: len(mem[t] & s) / len(mem[t] | s))
        j = len(mem[best] & s) / len(mem[best] | s)
        if j >= 0.5:
            i = names.topic_id == S4.tid(best)
            names.loc[i, "name"], names.loc[i, "review_rename"] = new_name, f"{old_id} (Jaccard {j:.2f})"
        print(f"rename {old_id} -> {S4.tid(best)} Jaccard {j:.2f}: {'applied' if j >= 0.5 else 'not applied'}")
    names.to_csv(f, index=False)


def name_and_tree(asg, dry):
    S4.name(argparse.Namespace(dry_run=dry))
    if dry:
        return S4.LAST_PROJ
    apply_renames(asg)
    S4.hierarchy(argparse.Namespace())
    return S4.LAST_PROJ


# ---------------------------------------------------------------- step 3: new base
def base(dry):
    if not (CER / "embeddings/vectors.npy").exists():
        sh(ROOT / "src/embed_skills.py", "--skills", CER / "unique_skills.csv", "--model-config",
           CER / "embedding_model.json", "--out-dir", CER / "embeddings")
    sprint3(CER)
    set_s4("", CER, CER / "clusters" / CLN, CER / "library_3s", 1.0)
    name_and_tree(base_asg(), dry)


def base_asg():
    return pd.read_csv(CER / "clusters" / CLN / "assignments.csv", keep_default_na=False)


def base_names():
    return pd.read_csv(RUN / "sprint4_er/topic_names.csv", keep_default_na=False)


# ---------------------------------------------------------------- step 4: shared pieces
def mentions():
    men = pd.read_csv(RUN / "prepared_mentions.csv", keep_default_na=False, usecols=["posting_id", "skill_key", "evidence"])
    al = pd.read_csv(CER / "aliases.csv", keep_default_na=False).set_index("skill_key").canonical_key
    men["er"] = men.skill_key.map(al)
    return men


def is_acronym(label):
    return sum(ch.isupper() for ch in label) >= 2 and not any(ch.islower() for ch in label)


def targets(asg, names):
    mixed = {int(t[1:]) for t in names[names.flag == "mixed"].topic_id}
    t = asg[asg.cluster.isin(mixed)]
    return t[(t.skill_key.str.len() <= 6) | t.display_label.map(is_acronym)], mixed


def sector_of(men):
    sec = pd.read_csv(SECTORS).set_index("posting_id").sector
    c = men.drop_duplicates(["er", "posting_id"]).assign(sector=lambda d: d.posting_id.map(sec))
    c = c.groupby(["er", "sector"]).size().unstack(fill_value=0).reindex(columns=SECTOR_ORDER, fill_value=0)
    return c.idxmax(axis=1)  # ties -> first in SECTOR_ORDER


def bucket_id(sector):
    return {v: k for k, v in BUCKET.items()}[sector]


def method_a(asg, names, men):
    tgt, mixed = targets(asg, names)
    posts = men.groupby("er").posting_id.agg(set)
    tp = {t: set().union(*(posts[k] for k in g.skill_key))
          for t, g in asg[(asg.cluster >= 0) & ~asg.cluster.isin(mixed)].groupby("cluster")}
    sec = sector_of(men)
    new, log = asg.copy(), []
    for r in tgt.itertuples():
        ps = posts[r.skill_key]
        sc = sorted(((len(ps & p), t) for t, p in tp.items()), key=lambda x: (-x[0] / len(ps), -x[0], x[1]))
        shared, t = sc[0]
        score = shared / len(ps)
        to = t if shared >= MIN_SHARED and score >= MIN_SCORE else bucket_id(sec[r.skill_key])
        new.loc[r.Index, "cluster"] = to
        log.append({"skill_key": r.skill_key, "from": r.cluster, "to": to, "shared": shared, "score": round(score, 3),
                    "bucket": to in BUCKET})
    return new, pd.DataFrame(log)


def top2_evidence(men):
    first = {}
    for n, (k, e) in enumerate(zip(men.er, men.evidence)):
        first.setdefault((k, e), n)
    c = men[men.evidence.str.strip() != ""].groupby(["er", "evidence"]).size().rename("n").reset_index()
    c["first"] = [first[(k, e)] for k, e in zip(c.er, c.evidence)]
    c = c.sort_values(["er", "n", "first"], ascending=[True, False, True])
    return c.groupby("er").evidence.agg(lambda s: list(s)[:2])


def definitions(tgt, men, dry, max_usd):
    ev = top2_evidence(men)
    t = tgt.reset_index(drop=True)
    t["skill_id"] = [f"S{n:05d}" for n in range(len(t))]
    payloads = {f"d{s // PER_REQ:04d}": {"skills": [{"skill_id": r.skill_id, "name": r.display_label,
                                                      "evidence": ev.get(r.skill_key, [])}
                                                     for r in t.iloc[s:s + PER_REQ].itertuples()]}
                for s in range(0, len(t), PER_REQ)}

    def check(ans, pl):
        return sorted(x["skill_id"] for x in ans.get("definitions", [])) == sorted(x["skill_id"] for x in pl["skills"])
    system = DEF_PROMPT.read_text(encoding="utf-8")
    if dry:
        import anthropic
        from env_file import load
        load()
        todo = [(c, p) for c, p in payloads.items()
                if not (ROOT / "cache/anthropic/skill_definition" / f"{L.key(system, p, DEF_SCHEMA)}.json").exists()]
        return L.projected(anthropic.Anthropic(), system, todo, DEF_SCHEMA, out_guess=3000), None
    res = L.run(system, payloads, DEF_SCHEMA, ROOT / "cache/anthropic/skill_definition", "skill_definition_v1",
                max_usd, False, check, out_guess=3000)
    got = {x["skill_id"]: x["definition"].strip() for a in res.values() if a for x in a["definitions"]}
    t["definition"] = t.skill_id.map(got).fillna("unknown")
    return None, t


def method_b(asg, names, men, defs):
    from sentence_transformers import SentenceTransformer
    cfg = json.loads((CER / "embedding_model.json").read_text(encoding="utf-8"))
    vec = np.load(CER / "embeddings/vectors.npy")
    _, mixed = targets(asg, names)
    good = asg[(asg.cluster >= 0) & ~asg.cluster.isin(mixed)]
    ids = sorted(good.cluster.unique())
    cent = np.stack([vec[good[good.cluster == t].vector_row].mean(axis=0) for t in ids])
    cent /= np.linalg.norm(cent, axis=1, keepdims=True)
    known = ~defs.definition.str.lower().str.strip(" .").eq("unknown")
    model = SentenceTransformer(cfg["model_id"], revision=cfg["revision"], device=cfg["device"])
    texts = (defs.skill_key + ": " + defs.definition).tolist()
    dv = model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
    sim = dv @ cent.T
    sec = sector_of(men)
    new, log = asg.copy(), []
    pos = asg.reset_index().set_index("skill_key")["index"]
    for n, r in enumerate(defs.itertuples()):
        j = int(np.argmax(sim[n]))
        cos = float(sim[n, j])
        to = ids[j] if known.iloc[n] and cos >= MIN_COS else bucket_id(sec[r.skill_key])
        new.loc[pos[r.skill_key], "cluster"] = to
        log.append({"skill_key": r.skill_key, "definition": r.definition, "from": r.cluster, "to": to,
                    "cos": round(cos, 3), "unknown": not known.iloc[n], "bucket": to in BUCKET})
    return new, pd.DataFrame(log)


def combined(w):
    """[sqrt(1-w) bge, sqrt(w) PPMI-SVD co-occurrence], L2-normalised -> <run>/canonical_er_c0X/embeddings."""
    from scipy import sparse
    from sklearn.decomposition import TruncatedSVD
    c = RUN / f"canonical_er_c{int(w * 10):02d}"
    if (c / "embeddings/vectors.npy").exists():
        return c
    idx = pd.read_csv(CER / "embeddings/skill_index.csv", keep_default_na=False)
    bge = np.load(CER / "embeddings/vectors.npy")
    men = mentions().drop_duplicates(["er", "posting_id"])
    row = idx.set_index("skill_key").vector_row
    pid = {p: n for n, p in enumerate(sorted(men.posting_id.unique()))}
    X = sparse.csr_matrix((np.ones(len(men)), (men.er.map(row).to_numpy(), men.posting_id.map(pid).to_numpy())),
                          shape=(len(idx), len(pid)))
    Co = (X @ X.T).tocsr().astype(np.float64)
    Co.setdiag(0)
    Co.eliminate_zeros()
    total, rs = Co.sum(), np.asarray(Co.sum(axis=1)).ravel()
    Co = Co.tocoo()
    pmi = np.log(Co.data * total / (rs[Co.row] * rs[Co.col]))
    keep = pmi > 0
    P = sparse.csr_matrix((pmi[keep], (Co.row[keep], Co.col[keep])), shape=Co.shape)
    Z = TruncatedSVD(SVD_DIM, random_state=42).fit_transform(P)
    nz = np.linalg.norm(Z, axis=1)
    Z[nz > 0] /= nz[nz > 0, None]
    V = np.hstack([np.sqrt(1 - w) * bge, np.sqrt(w) * Z])
    V = (V / np.linalg.norm(V, axis=1, keepdims=True)).astype(np.float32)
    (c / "embeddings").mkdir(parents=True, exist_ok=True)
    np.save(c / "embeddings/vectors.npy", V)
    idx.to_csv(c / "embeddings/skill_index.csv", index=False)
    (c / "embeddings/metadata.json").write_text(json.dumps({
        "base": "canonical_er/embeddings (bge-small-en-v1.5 @5c38ec7, name: evidence)", "cooc_weight": w,
        "cooc": f"binary skill x posting over {len(pid)} postings -> co-occurrence (diag 0) -> PPMI -> TruncatedSVD "
                f"{SVD_DIM} (seed 42) -> L2", "skills_without_cooc": int((nz == 0).sum()), "shape": list(V.shape)},
        indent=2), encoding="utf-8")
    for f in ("skill_links.csv", "unique_skills.csv"):
        (c / f).write_bytes((CER / f).read_bytes())
    return c


def carry_for(new_asg, names, base_mem, only_changed=True):
    """names of base topics whose member set is unchanged (mapped to the new topic id); the rest is renamed."""
    by_set = {s: t for t, s in base_mem.items()}
    nm = names.set_index("topic_id")
    rows, only = [], set()
    for t, s in members(new_asg).items():
        if t in BUCKET:
            rows.append({"topic_id": S4.tid(t), "name": f"Unsorted named tools ({BUCKET[t]})", "flag": "bucket",
                         "reason": "co-occurrence / definition reassignment found no topic", "n_members": len(s),
                         "central_skills": ""})
        elif s in by_set:
            r = nm.loc[S4.tid(by_set[s])]
            rows.append({"topic_id": S4.tid(t), **{k: r[k] for k in ("name", "flag", "reason", "central_skills")},
                         "n_members": len(s)})
        else:
            only.add(S4.tid(t))
    return pd.DataFrame(rows), only


def variant(tag, new_asg, c, dry, max_usd):
    """write assignments (A/B) or use c's own clusters (C), library-3s, names for changed topics, hierarchy."""
    if tag in ("A", "B"):
        cl = CER / "clusters" / tag
        cl.mkdir(parents=True, exist_ok=True)
        new_asg.to_csv(cl / "assignments.csv", index=False)
        lib = CER / f"library_3s_{tag}"
    else:
        cl, lib = c / "clusters" / CLN, c / "library_3s"
        new_asg = pd.read_csv(cl / "assignments.csv", keep_default_na=False)
    library(cl, lib)
    carry, only = carry_for(new_asg, base_names(), members(base_asg()))
    set_s4(tag.lower(), c, cl, lib, max_usd, only=only, carry=carry)
    print(f"[{tag}] {len(only)} topics to rename, {len(carry)} carried")
    return name_and_tree(new_asg, dry)


def compare(dry):
    asg, names, men = base_asg(), base_names(), mentions()
    tgt, mixed = targets(asg, names)
    print(f"target set: {len(tgt)} skills in {tgt.cluster.nunique()} of {len(mixed)} mixed topics")
    a_asg, a_log = method_a(asg, names, men)
    cs = {tag: combined(w) for tag, w in WEIGHTS.items()}
    for c in cs.values():
        sprint3(c)
    # projections first (free): A, C renaming exact; B definitions exact; B renaming bounded by A's cost per topic
    pa = variant("A", a_asg, CER, True, ENVELOPE)
    na = len(S4.ONLY)
    pc = {tag: variant(tag, None, c, True, ENVELOPE) for tag, c in cs.items()}
    pdef, _ = definitions(tgt, men, True, ENVELOPE)
    pb = (pa / max(1, na)) * asg[asg.cluster >= 0].cluster.nunique()
    total = pa + sum(pc.values()) + pdef + pb
    print(f"projected step 4 cost: A rename ${pa:.4f}, C renames " + ", ".join(f"{k} ${v:.4f}" for k, v in pc.items())
          + f", B definitions ${pdef:.4f}, B rename (upper bound, all topics) ${pb:.4f}; total ${total:.4f} (go if < ${ENVELOPE})")
    if total >= ENVELOPE:
        sys.exit("STOP: projected step 4 cost is not under the go limit.")
    if dry:
        return
    step4 = ["sprint4_3s_naming_er_a", "sprint4_3s_naming_er_b", "skill_definition_v1"] +         [f"sprint4_3s_naming_er_{t}" for t in WEIGHTS]

    def left():  # actual step 4 spend so far (ledger) against the envelope
        return ENVELOPE - spend(*step4)
    variant("A", a_asg, CER, False, left())
    a_log.to_csv(RUN / "sprint4_er_a/reassignment_log.csv", index=False)
    _, defs = definitions(tgt, men, False, left())
    b_asg, b_log = method_b(asg, names, men, defs)
    variant("B", b_asg, CER, False, left())
    b_log.to_csv(RUN / "sprint4_er_b/reassignment_log.csv", index=False)
    for tag, c in cs.items():
        variant(tag, None, c, False, left())
    print(f"step 4 actual spend ${spend(*step4):.4f}")


# ---------------------------------------------------------------- step 5: report
def hier_ami(rep):
    m = re.search(r"L2 ([\d.]+), L3 ([\d.]+), L4 ([\d.]+)", (rep / "summary.md").read_text(encoding="utf-8"))
    return [float(x) for x in m.groups()]


def spend(*run_ids):
    led = pd.read_csv(ROOT / "data/eval/spend_ledger.csv")
    return float(led[led.run_id.isin(run_ids)].usd.sum())


def metrics(label, asg, out, rep, stab_dir, run_ids, extra=""):
    h = pd.read_csv(out / "hierarchy.csv", keep_default_na=False)
    names = pd.read_csv(out / "topic_names.csv", keep_default_na=False).set_index("topic_id")
    flag = h.topic_id.map(names.flag)
    st = pd.read_csv(stab_dir / "stability.csv").iloc[-1]
    l2, l3, l4 = hier_ami(rep)
    return {"run": label, "skills": len(asg), "topics": len(h), "noise": f"{(asg.cluster == -1).mean():.1%}",
            "flagged": f"{int(flag.isin(FLAGGED).sum())}/{len(h)} = {flag.isin(FLAGGED).mean():.1%}",
            "flagged_share": float(flag.isin(FLAGGED).mean()), "sub_ami": float(st.sub_ami_mean),
            "hier_ami": f"{l2:.2f} / {l3:.2f} / {l4:.2f} (mean {np.mean([l2, l3, l4]):.3f})",
            "hier_ami_mean": float(np.mean([l2, l3, l4])), "reassigned / bucketed": extra,
            "cost": f"${spend(*run_ids):.3f}"}


def report():
    REPF.mkdir(parents=True, exist_ok=True)
    asg, names = base_asg(), base_names()
    tname = names.set_index("topic_id").name
    old = pd.read_csv(CEV / "clusters" / CLN / "assignments.csv", keep_default_na=False)
    rows = [metrics("old base (name + evidence, 378)", old, RUN / "sprint4_ev", ROOT / "reports/sprint4_3s_ev", CEV,
                    ["sprint4_3s_naming_ev"]),
            metrics("new base (ER)", asg, RUN / "sprint4_er", ROOT / "reports/sprint4_3s_er", CER,
                    ["sprint4_3s_naming_er", "entity_resolution_v1"], "")]
    ex = {}
    for tag in ("A", "B"):
        t = tag.lower()
        log = pd.read_csv(RUN / f"sprint4_er_{t}/reassignment_log.csv", keep_default_na=False)
        a2 = pd.read_csv(CER / "clusters" / tag / "assignments.csv", keep_default_na=False)
        n2 = pd.read_csv(RUN / f"sprint4_er_{t}/topic_names.csv", keep_default_na=False).set_index("topic_id").name
        ids = ["sprint4_3s_naming_er_" + t] + (["skill_definition_v1"] if tag == "B" else [])
        extra = f"{int((~log.bucket).sum())} / {int(log.bucket.sum())}" + (f" ({int(log.unknown.sum())} unknown)" if tag == "B" else "")
        r = metrics(tag + (" co-occurrence" if tag == "A" else " definitions"), a2, RUN / f"sprint4_er_{t}",
                    ROOT / f"reports/sprint4_3s_er_{t}", CER, ids, extra)
        r["sub_ami"] = rows[1]["sub_ami"]  # same clustering as the new base (LOG.md)
        rows.append(r)
        s = log[~log.bucket].sample(min(10, int((~log.bucket).sum())), random_state=42)
        ex[tag] = [f"- {r.skill_key}: {tname.get(S4.tid(r['from']), '?')} → {n2.get(S4.tid(r.to), '?')} "
                   + (f"(score {r.score}, {r.shared} shared postings)" if tag == "A" else f"(cos {r.cos}; “{r.definition}”)")
                   for _, r in s.iterrows()]
    tgt, _ = targets(asg, names)
    for tag, w in WEIGHTS.items():
        c = RUN / f"canonical_er_{tag}"
        a2 = pd.read_csv(c / "clusters" / CLN / "assignments.csv", keep_default_na=False)
        n2 = pd.read_csv(RUN / f"sprint4_er_{tag}/topic_names.csv", keep_default_na=False).set_index("topic_id").name
        rows.append(metrics(f"C-{w}", a2, RUN / f"sprint4_er_{tag}", ROOT / f"reports/sprint4_3s_er_{tag}", c,
                            [f"sprint4_3s_naming_er_{tag}"], "n/a (all skills reclustered)"))
        m = a2.set_index("skill_key").cluster
        s = tgt.sample(10, random_state=42)
        ex[f"C-{w}"] = [f"- {k}: {tname.get(S4.tid(f), f)} → " + (n2.get(S4.tid(m[k]), "?") if m[k] >= 0 else "noise")
                        for k, f in zip(s.skill_key, s.cluster)]
    df = pd.DataFrame(rows)
    nb = df.iloc[1]
    ok = df.iloc[2:][(df.iloc[2:].flagged_share <= nb.flagged_share - 0.03) & (df.iloc[2:].hier_ami_mean >= nb.hier_ami_mean - 0.02)]
    winner = ok.sort_values("flagged_share").iloc[0].run if len(ok) else nb.run
    df.drop(columns=["flagged_share", "hier_ami_mean"]).to_csv(REPF / "comparison.csv", index=False)
    show = df.drop(columns=["flagged_share", "hier_ami_mean"]).assign(sub_ami=df.sub_ami.map("{:.3f}".format))
    md = ["# Final Sprint 3–4 iteration: comparison", "",
          "Rules: data/eval/LOG.md (\"Final Sprint 3–4 iteration\"). Flagged = topics flagged vague / mixed / "
          "not_a_skill by claude-sonnet-5-5 naming, plus 'Unsorted named tools' buckets. Hierarchy AMI = L2 / L3 / L4 "
          "(Ward, cut B rule, 5 skill resamples). A and B reuse the new base clustering (same noise and subsample AMI).", "",
          "| " + " | ".join(show.columns) + " |", "|" + "---|" * len(show.columns)]
    md += ["| " + " | ".join(str(v) for v in r) + " |" for r in show.itertuples(index=False)]
    md += ["", f"**Winner rule** (flagged ≥ 3 points below the new base and hierarchy AMI ≥ new base − 0.02): "
               f"qualifying runs: {', '.join(ok.run) if len(ok) else 'none'} → **final run: {winner}**.", ""]
    for k, v in ex.items():
        md += [f"## Example changes: {k}", ""] + v + [""]
    (REPF / "comparison.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["base", "compare", "report"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"base": lambda: base(a.dry_run), "compare": lambda: compare(a.dry_run), "report": report}[a.step]()


if __name__ == "__main__":
    main()
