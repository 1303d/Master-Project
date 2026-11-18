"""Sprint 4 on the batch3s rerun (406 HDBSCAN topics): topic naming with Claude, Ward hierarchy, Cross-sector branch.

  python scripts/sprint4_3s.py name --dry-run    # payloads + projected cost, no API call
  python scripts/sprint4_3s.py name              # submit (Batch API), wait, collect (cached; a re-run costs nothing)
  python scripts/sprint4_3s.py hierarchy         # Ward tree, cut by the pre-set rule, Cross-sector branch, review flags

Input: data/processed/sprint3_batch3s_2026-11-18/canonical/ (embeddings, clusters/hdbscan_10_umap10_ms1, skill_links.csv
= ESCO/O*NET only, library_3s/library.csv, stability_topics_*.csv). Lightcast is never shown or written here.
Naming: prompt prompts/topic_naming_batch_v1.txt (unchanged from Sprint 4 v1), 10 topics per request; payload as in
old/src/name_topics.py: 10 central skills (cosine to the topic centroid), up to 10 further members centre -> edge, up to 5
ESCO hints, central skills of the 3 nearest topics. claude-sonnet-5-5, effort medium, strict JSON schema, Batch API.
Cache: cache/anthropic/topic_naming_3s/<sha256(model|prompt sha|settings|payload)>.json; spend -> spend ledger.
Hierarchy: Ward on unit topic centroids (as old/src/build_hierarchy.py); candidate cuts A-D (L2/L3/L4 group counts as in
Sprint 4 v1); the cut is chosen by the pre-set rule: L2 in 40..80 and top level (L4) in 8..15.
Cross-sector branch: the library-3s skills (>= 2 of 3 sectors, >= 3 postings each) get branch = "Cross-sector".
Review flags: naming flag vague / mixed / not_a_skill.
Outputs: <run>/sprint4/ (gitignored) and reports/sprint4_3s/ (summary + topic names, no posting text).
"""
import argparse, hashlib, json, sys, time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import spend_tracker as S  # noqa: E402

RUN = ROOT / "data/processed/sprint3_batch3s_2026-11-18"
C = RUN / "canonical"
CL = C / "clusters/hdbscan_10_umap10_ms1"
OUT = RUN / "sprint4"
REP = ROOT / "reports/sprint4_3s"
PROMPT = ROOT / "prompts/topic_naming_batch_v1.txt"
CACHE = ROOT / "cache/anthropic/topic_naming_3s"
MODEL, EFFORT, MAX_TOKENS, BATCH = "claude-sonnet-5-5", "medium", 16000, 10
N_REP, N_EXTRA, N_REF, N_NB = 10, 10, 5, 3
FLAGS = ["ok", "vague", "mixed", "not_a_skill"]
CUTS = {"A": (100, 30, 10), "B": (80, 25, 8), "C": (60, 20, 6), "D": (40, 12, 5)}
RULE = dict(l2=(40, 80), top=(8, 15))
RUN_ID = "sprint4_3s_naming"
MAX_USD = 3.0
LIB = None   # library_3s folder (default C / "library_3s"); set by apply_topic_review.py
ONLY = None  # set of topic_ids to name (others come from CARRY); set by apply_topic_review.py
LIMIT = None  # submit only the first LIMIT uncached requests (first chunk); set by scripts/tool_layer.py
OUT_GUESS = 3000  # output tokens/request for the projection; tool_layer.py uses 1,500 (ledger-based, LOG.md)
LAST_PROJ = 0.0  # projected cost of the last name() call (read by scripts/final_compare.py)
CARRY = None  # DataFrame of carried-over names (topic_id, name, flag, reason, n_members, central_skills)
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["topics"], "properties": {"topics": {
    "type": "array", "items": {"type": "object", "additionalProperties": False,
                               "required": ["topic_id", "name", "flag", "reason"],
                               "properties": {"topic_id": {"type": "string"}, "name": {"type": "string"},
                                              "flag": {"type": "string", "enum": FLAGS},
                                              "reason": {"type": "string"}}}}}}


def topics():
    """assignments (cluster >= 0), unit vectors, centroid per topic, members sorted by cosine to the centroid."""
    a = pd.read_csv(CL / "assignments.csv", keep_default_na=False)
    vec = np.load(C / "embeddings/vectors.npy")
    a = a[a.cluster >= 0]
    cent, members = {}, {}
    for t, g in a.groupby("cluster"):
        v = vec[g.vector_row.to_numpy()]
        c = v.mean(axis=0)
        cent[t] = c / np.linalg.norm(c)
        members[t] = g.assign(cos=v @ cent[t]).sort_values("cos", ascending=False)
    return a, cent, members


def tid(t):
    return f"T{int(t):04d}"


def payloads():
    _, cent, members = topics()
    ids = sorted(cent)
    M = np.stack([cent[t] for t in ids])
    sim = M @ M.T
    links = pd.read_csv(C / "skill_links.csv", keep_default_na=False).set_index("skill")
    out = []
    for i, t in enumerate(ids):
        m = members[t]
        rep = m.display_label.head(N_REP).tolist()
        rest = m.display_label.iloc[N_REP:].tolist()
        extra = [rest[int(j)] for j in np.linspace(0, len(rest) - 1, min(N_EXTRA, len(rest)))] if rest else []
        esco = [links.ref_label[k] for k in m.skill_key if k in links.index and links.verdict[k] == "known_skill"
                and links.source[k].startswith("ESCO")]
        esco = pd.Series(esco).value_counts().head(N_REF).index.tolist() if esco else []
        nbs = [ids[j] for j in np.argsort(-sim[i]) if ids[j] != t][:N_NB]
        out.append({"topic_id": tid(t), "n_members": len(m), "central_skills": rep,
                    "more_members_centre_to_edge": extra, "esco_hints": esco,
                    "neighbour_topics": [members[n].display_label.head(3).tolist() for n in nbs]})
    return out


def params(system, batch):
    return {"model": MODEL, "max_tokens": MAX_TOKENS,
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": json.dumps({"topics": batch}, ensure_ascii=False)}],
            "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}}}


def key(system, batch):
    settings = {"effort": EFFORT, "max_tokens": MAX_TOKENS, "schema": SCHEMA, "batch": True}
    raw = "|".join([MODEL, hashlib.sha256(system.encode()).hexdigest(), json.dumps(settings, sort_keys=True),
                    json.dumps(batch, ensure_ascii=False, sort_keys=True)])
    return hashlib.sha256(raw.encode()).hexdigest()


def valid(ans, batch):
    want = [b["topic_id"] for b in batch]
    got = {x["topic_id"]: x for x in ans.get("topics", [])}
    return [got[t] for t in want] if all(t in got and got[t]["name"].strip() for t in want) else None


def name(a):
    from env_file import load
    load()
    import anthropic
    client = anthropic.Anthropic()
    system = PROMPT.read_text(encoding="utf-8")
    pl = payloads()
    if ONLY is not None:
        pl = [p for p in pl if p["topic_id"] in ONLY]
    batches = [pl[i:i + BATCH] for i in range(0, len(pl), BATCH)]
    todo = [(f"b{i:03d}", b) for i, b in enumerate(batches) if not (CACHE / f"{key(system, b)}.json").exists()]
    print(f"{len(pl)} topics, {len(batches)} requests, {len(todo)} not cached")
    global LAST_PROJ
    LAST_PROJ = 0.0
    if todo:
        n_in = [client.messages.count_tokens(**{k: v for k, v in params(system, b).items() if k != "max_tokens"})
                .input_tokens for _, b in todo]
        out_guess = OUT_GUESS  # default 3000: thinking + ~10 x 60 tokens of JSON; generous
        proj = sum(S.cost(MODEL, {"input_tokens": n, "cache_write_5m": 0, "cache_write_1h": 0, "cache_read": 0,
                                  "output_tokens": out_guess}, batch=True) for n in n_in)
        print(f"projected cost (Batch API, no cache hits, {out_guess} output tokens/request): ${proj:.4f}")
        LAST_PROJ = proj
        S.check_budget(proj)
        if proj > MAX_USD:
            sys.exit(f"STOP: projected cost is over ${MAX_USD} (go rule).")
        if a.dry_run:
            return
        from anthropic.types.messages.batch_create_params import Request
        todo = todo[:LIMIT] if LIMIT else todo
        b = client.messages.batches.create(requests=[Request(custom_id=c, params=params(system, x)) for c, x in todo])
        print(f"submitted {b.id}", flush=True)
        while client.messages.batches.retrieve(b.id).processing_status != "ended":
            time.sleep(30)
        by_id = dict(todo)
        CACHE.mkdir(parents=True, exist_ok=True)
        for r in client.messages.batches.results(b.id):
            if r.result.type != "succeeded":
                print(f"  {r.custom_id}: {r.result.type}")
                continue
            m = r.result.message
            S.record(RUN_ID, MODEL, r.custom_id, m.usage, batch=True)
            ans = json.loads(next(x.text for x in m.content if x.type == "text"))
            if m.stop_reason != "end_turn" or valid(ans, by_id[r.custom_id]) is None:
                print(f"  {r.custom_id}: invalid answer ({m.stop_reason})")
                continue
            (CACHE / f"{key(system, by_id[r.custom_id])}.json").write_text(json.dumps(
                {"batch_id": b.id, "custom_id": r.custom_id, "model": MODEL, "usage": S.split_usage(m.usage),
                 "output": ans}, ensure_ascii=False, indent=1), encoding="utf-8")
        S.write_md()
    rows, missing = [], 0
    for b in batches:
        f = CACHE / f"{key(system, b)}.json"
        if not f.exists():
            missing += len(b)
            continue
        ans = valid(json.loads(f.read_text(encoding="utf-8"))["output"], b)
        rows += [{**x, "n_members": p["n_members"], "central_skills": "; ".join(p["central_skills"])}
                 for x, p in zip(ans, b)]
    OUT.mkdir(parents=True, exist_ok=True)
    names = pd.DataFrame(rows)
    if CARRY is not None:
        names = pd.concat([CARRY, names], ignore_index=True).sort_values("topic_id")
    names.to_csv(OUT / "topic_names.csv", index=False)
    print(f"{len(rows)} topics named, {missing} missing -> {OUT / 'topic_names.csv'}")


def hierarchy(a):
    from scipy.cluster.hierarchy import fcluster, linkage
    from sklearn.metrics import adjusted_mutual_info_score as ami
    asg, cent, members = topics()
    ids = sorted(cent)
    M = np.stack([cent[t] for t in ids])
    Z = linkage(M, method="ward")
    fits = {c: n for c, n in CUTS.items() if RULE["l2"][0] <= n[0] <= RULE["l2"][1] and RULE["top"][0] <= n[2] <= RULE["top"][1]}
    if len(fits) != 1:
        sys.exit(f"pre-set rule fits {len(fits)} cuts ({list(fits)}): stop and ask")
    cut, (n2, n3, n4) = next(iter(fits.items()))
    h = pd.DataFrame({"topic_id": [tid(t) for t in ids], "cluster": ids,
                      "L2": fcluster(Z, n2, "maxclust"), "L3": fcluster(Z, n3, "maxclust"),
                      "L4": fcluster(Z, n4, "maxclust")})
    for lv in ("L2", "L3", "L4"):
        h[lv] = lv + "_" + h[lv].astype(str).str.zfill(3)
    # stability: each topic centroid rebuilt from a random 80% of its members, tree rebuilt (as build_hierarchy.py)
    vec = np.load(C / "embeddings/vectors.npy")
    rng = np.random.default_rng(0)
    stab = {lv: [] for lv in ("L2", "L3", "L4")}
    for _ in range(5):
        Ms = []
        for t in ids:
            rows = members[t].vector_row.to_numpy()
            v = vec[rng.choice(rows, max(1, int(0.8 * len(rows))), replace=False)].mean(axis=0)
            Ms.append(v / np.linalg.norm(v))
        Zs = linkage(np.stack(Ms), method="ward")
        for lv, n in zip(("L2", "L3", "L4"), (n2, n3, n4)):
            stab[lv].append(ami(h[lv], fcluster(Zs, n, "maxclust")))
    names = pd.read_csv(OUT / "topic_names.csv", keep_default_na=False)
    h = h.merge(names[["topic_id", "name", "flag", "reason", "n_members"]], on="topic_id", how="left")
    lib_dir = LIB or C / "library_3s"
    lib = set(pd.read_csv(lib_dir / "library.csv", keep_default_na=False).skill_key)
    groups = pd.read_csv(lib_dir / "groups.csv").set_index("group")
    st = C / "stability_topics_hdbscan_10_ms1.csv"
    jac = pd.read_csv(st).set_index("cluster").jaccard if st.exists() else pd.Series(dtype=float)
    h["is_transversal"] = h.cluster.map(groups.is_transversal)
    h["topic_jaccard"] = h.cluster.map(jac).round(3)
    sk = asg[["skill_key", "display_label", "mention_count", "cluster"]].merge(h[["cluster", "topic_id", "L2", "L3", "L4"]])
    sk["branch"] = np.where(sk.skill_key.isin(lib), "Cross-sector", "Sector tree")
    h["n_cross_sector_skills"] = h.cluster.map(sk[sk.branch == "Cross-sector"].groupby("cluster").size()).fillna(0).astype(int)
    # library skills that HDBSCAN left as noise still belong to the Cross-sector branch (no topic)
    noise_lib = sorted(lib - set(sk.skill_key))
    h["review"] = h.flag.isin(["vague", "mixed", "not_a_skill"])
    OUT.mkdir(parents=True, exist_ok=True)
    h.drop(columns="cluster").to_csv(OUT / "hierarchy.csv", index=False)
    sk.drop(columns="cluster").to_csv(OUT / "skill_membership.csv", index=False)
    pd.DataFrame({"skill_key": noise_lib, "branch": "Cross-sector", "topic_id": ""}).to_csv(OUT / "cross_sector_noise.csv", index=False)
    REP.mkdir(parents=True, exist_ok=True)
    h.drop(columns="cluster").to_csv(REP / "topics_hierarchy.csv", index=False)
    sizes = {lv: h.groupby(lv).size() for lv in ("L2", "L3", "L4")}
    flags = h.flag.value_counts().to_dict()
    md = [f"# Sprint 4 on batch3s (3 sectors): {len(h)} topics", "",
          f"- Cut {cut} chosen by the pre-set rule (L2 {RULE['l2'][0]}-{RULE['l2'][1]}, top {RULE['top'][0]}-{RULE['top'][1]}): "
          f"L2 {n2} / L3 {n3} / L4 {n4} groups (Ward on unit topic centroids). Other cuts: "
          + ", ".join(f"{c} {v}" for c, v in CUTS.items() if c != cut) + " (outside the rule).",
          "- Stability (AMI vs full tree, 5 skill resamples): " + ", ".join(f"{lv} {np.mean(v):.2f}" for lv, v in stab.items()),
          "- Group sizes (topics): " + "; ".join(f"{lv} median {s.median():.0f}, max {s.max()}" for lv, s in sizes.items()),
          f"- Naming: {MODEL}, prompt {PROMPT.name}; flags {flags}. Review: {int(h.review.sum())} topics (vague / mixed / not_a_skill).",
          f"- Cross-sector branch: {len(lib)} library-3s skills ({len(lib) - len(noise_lib)} in topics, {len(noise_lib)} HDBSCAN noise); "
          f"{int(h.is_transversal.sum())} topics are transversal (> 50% of mentions from library skills).",
          "", "## Top-level groups (L4)", ""]
    for g, d in h.groupby("L4"):
        md.append(f"- **{g}** ({len(d)} topics, {d.n_members.sum()} skills): "
                  + "; ".join(d.sort_values("topic_id").name.head(8)))
    md += ["", "## Topics to review", ""] + [f"- {r.topic_id} {r.name} [{r.flag}]: {r.reason}"
                                             for r in h[h.review].itertuples()]
    (REP / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:9]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["name", "hierarchy"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--canon", default="canonical",
                    help="canonical folder of the run (canonical_ev = 'name: evidence' embedding fix); outputs get the suffix")
    ap.add_argument("--max-usd", type=float, default=3.0, help="go rule: stop if the projected cost is above this")
    a = ap.parse_args()
    global C, CL, OUT, REP, RUN_ID, MAX_USD
    MAX_USD = a.max_usd
    if a.canon != "canonical":
        sfx = a.canon.removeprefix("canonical")
        C, OUT, REP, RUN_ID = RUN / a.canon, RUN / f"sprint4{sfx}", ROOT / f"reports/sprint4_3s{sfx}", RUN_ID + sfx
        CL = C / "clusters/hdbscan_10_umap10_ms1"
    name(a) if a.action == "name" else hierarchy(a)


if __name__ == "__main__":
    main()
