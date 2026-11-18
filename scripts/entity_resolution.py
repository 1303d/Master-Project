"""Entity resolution (ER) of the 11,839 canonical skills before the final Sprint 3-4 rebuild (rules: data/eval/LOG.md,
"Final Sprint 3-4 iteration").

  python scripts/entity_resolution.py --dry-run   # candidate pairs + projected LLM cost, no API call
  python scripts/entity_resolution.py             # LLM check (Batch API, go if < $2), groups, outputs

Inputs (local): <run>/canonical_ev/ (unique_skills.csv, aliases.csv, embeddings/), <run>/prepared_mentions.csv.
Outputs (local, gitignored): <run>/canonical_er/entity_resolution.csv, er_pairs.csv, er_held_groups.csv,
er_check_50.xlsx, aliases.csv (raw key -> ER canonical), unique_skills.csv (name: most frequent evidence),
skill_links.csv (canonical_ev rows of the canonical names), embedding_model.json. Raw statements are never touched.
"""
import argparse, hashlib, json, re, shutil, sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import llm_batch as L  # noqa: E402

RUN = ROOT / "data/processed/sprint3_batch3s_2026-11-18"
SRC, OUT = RUN / "canonical_ev", RUN / "canonical_er"
PROMPT = ROOT / "prompts/entity_resolution_v1.txt"
CACHE = ROOT / "cache/anthropic/entity_resolution"
FUZZ, COS, COS_GROUP, MAX_GROUP, PER_REQ, MAX_USD = 90, 0.92, 0.85, 5, 25, 2.0
OUT_GUESS, FIRST_CHUNK = 1500, 20  # ledger-based projection; first chunk then measured (LOG.md)
AMBIG = {"ad", "mdm", "cas", "san", "epic"}
STOP = {"and", "of", "for", "the", "&", "in", "to"}
VERDICTS = ["same", "different", "unsure"]
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["pairs"], "properties": {"pairs": {
    "type": "array", "items": {"type": "object", "additionalProperties": False,
                               "required": ["pair_id", "verdict", "meaning", "reason"],
                               "properties": {"pair_id": {"type": "string"},
                                              "verdict": {"type": "string", "enum": VERDICTS},
                                              "meaning": {"type": "string"}, "reason": {"type": "string"}}}}}}


def plural(tok):
    if len(tok) <= 3:
        return tok
    if tok.endswith("ies"):
        return tok[:-3] + "y"
    if tok.endswith(("ches", "shes", "xes", "sses")):
        return tok[:-2]
    if tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
        return tok[:-1]
    return tok


def norm(s):
    return " ".join(plural(t) for t in re.sub(r"[^a-z0-9+#]+", " ", s.lower()).split())


def digits(s):
    return tuple(re.findall(r"\d+", s))


ACR = re.compile(r"\(\s*([A-Za-z][A-Za-z0-9&/]{1,11})\s*\)")


def expansions(text):
    """(acronym, full name) pairs for 'Full Name (ACR)' where the content-word initials spell the acronym."""
    out = []
    for m in ACR.finditer(text):
        acr = m.group(1)
        letters = re.sub(r"[^a-z]", "", acr.lower())
        if len(letters) < 2 or re.search(r"\d", acr):
            continue
        words = [w for w in re.split(r"[\s/\-]+", text[:m.start()].strip()) if w]
        picked, i = [], len(words) - 1
        while i >= 0 and len([w for w in picked if w.lower() not in STOP]) < len(letters):
            picked.insert(0, words[i])
            i -= 1
        content = [w for w in picked if w.lower() not in STOP]
        if len(content) == len(letters) and "".join(w[0].lower() for w in content) == letters:
            full = re.sub(r"[^\w&+# ]", "", " ".join(picked)).strip().lower()
            out.append((acr.lower(), full))
    return out


def load():
    u = pd.read_csv(SRC / "unique_skills.csv", keep_default_na=False)
    idx = pd.read_csv(SRC / "embeddings/skill_index.csv", keep_default_na=False)
    assert (idx.skill_key.values == u.skill_key.values).all(), "vector rows must follow unique_skills order"
    vec = np.load(SRC / "embeddings/vectors.npy")
    al = pd.read_csv(SRC / "aliases.csv", keep_default_na=False)
    men = pd.read_csv(RUN / "prepared_mentions.csv", keep_default_na=False, usecols=["posting_id", "skill_key", "evidence"])
    men["canon"] = men.skill_key.map(al.set_index("skill_key").canonical_key)
    assert men.canon.notna().all()
    return u, vec, al, men


def candidates(u, vec, men):
    keys = u.skill_key.tolist()
    pos = {k: i for i, k in enumerate(keys)}
    nm = [norm(k) for k in keys]
    by_norm = defaultdict(list)
    for i, n in enumerate(nm):
        by_norm[n].append(i)
    pairs = defaultdict(set)  # (i, j) -> sources
    for g in by_norm.values():
        for a in range(len(g)):
            for b in range(a + 1, len(g)):
                pairs[(g[a], g[b])].add("exact_norm")
    from rapidfuzz import fuzz, process
    for s in range(0, len(nm), 2000):
        M = process.cdist(nm[s:s + 2000], nm, scorer=fuzz.ratio, score_cutoff=FUZZ, dtype=np.uint8, workers=-1)
        for i, j in zip(*np.nonzero(M)):
            i += s
            if i < j:
                pairs[(i, j)].add("string")
    for s in range(0, len(keys), 2000):
        S = vec[s:s + 2000] @ vec.T
        for i, j in zip(*np.nonzero(S >= COS)):
            i += s
            if i < j:
                pairs[(i, j)].add("cosine")
    # acronym <-> full name, from skill names and every mention evidence
    texts = [(k, k) for k in u.display_label] + list(zip(men.canon, men.evidence))
    exp_by_acr = defaultdict(set)
    for owner, t in texts:
        for acr, full in expansions(t):
            exp_by_acr[acr].add(norm(full))
            ia = pos.get(acr, None) if acr in pos else (by_norm.get(norm(acr), [None])[0])
            ifu = pos.get(full, None) if full in pos else (by_norm.get(norm(full), [None])[0])
            for x, y in ((ia, ifu),):
                if x is not None and y is not None and x != y:
                    pairs[(min(x, y), max(x, y))].add("acronym")
            own = pos.get(str(owner).lower()) if isinstance(owner, str) else None
            if own is not None and t == owner:  # the skill name itself is 'full (acr)'
                for z in (ia, ifu):
                    if z is not None and z != own:
                        pairs[(min(own, z), max(own, z))].add("acronym")
    short = {i for i, k in enumerate(keys) if len(re.sub(r"[^a-z0-9]", "", k)) <= 3 or k in AMBIG
             or len(exp_by_acr.get(k, ())) >= 2}
    rows = []
    for (i, j), src in pairs.items():
        rows.append({"i": i, "j": j, "a": keys[i], "b": keys[j], "sources": ";".join(sorted(src)),
                     "cos": float(vec[i] @ vec[j]), "version_guard": digits(nm[i]) != digits(nm[j]),
                     "short_ambig": i in short or j in short})
    p = pd.DataFrame(rows)
    p["route"] = np.where(p.version_guard, "version_guard",
                          np.where(p.sources.str.contains("exact_norm") & ~p.short_ambig, "auto", "llm"))
    return p, short


def longest_evidence(men):
    ev = men[men.evidence.str.strip() != ""].groupby("canon").evidence.agg(lambda s: max(set(s), key=lambda x: (len(x), x)))
    return ev


def llm(p, u, ev, dry_run):
    lab = u.set_index("skill_key").display_label
    q = p[p.route == "llm"].reset_index(drop=True)
    q["pair_id"] = [f"P{n:05d}" for n in range(len(q))]
    payloads = {}
    for s in range(0, len(q), PER_REQ):
        chunk = q.iloc[s:s + PER_REQ]
        payloads[f"r{s // PER_REQ:04d}"] = {"pairs": [
            {"pair_id": r.pair_id, "a": {"name": lab[r.a], "evidence": ev.get(r.a, "")},
             "b": {"name": lab[r.b], "evidence": ev.get(r.b, "")}} for r in chunk.itertuples()]}

    def check(ans, pl):
        return sorted(x["pair_id"] for x in ans.get("pairs", [])) == sorted(x["pair_id"] for x in pl["pairs"])
    system = PROMPT.read_text(encoding="utf-8")
    args = (system, payloads, SCHEMA, CACHE, "entity_resolution_v1", MAX_USD)
    res = L.run(*args, dry_run, check, out_guess=OUT_GUESS, limit=FIRST_CHUNK)
    if res is None:
        return None
    # cost check after the first chunk (LOG.md): actual so far + remaining x measured cost/request must stay < $2
    done = [c for c, v in res.items() if v is not None]
    spent = sum(L.S.cost(L.MODEL, L.USAGE[c], batch=True) for c in done)
    rest = len(res) - len(done)
    total = spent + rest * spent / max(1, len(done))
    print(f"first chunk: {len(done)} requests, actual ${spent:.4f} (${spent / max(1, len(done)):.4f}/request); "
          f"projected total ${total:.4f}")
    if total >= MAX_USD:
        sys.exit(f"STOP: projected total ${total:.4f} is not under ${MAX_USD}.")
    if rest:
        res = L.run(*args, False, check, out_guess=OUT_GUESS)
    got = {x["pair_id"]: x for a in res.values() if a for x in a["pairs"]}
    q["llm_verdict"] = q.pair_id.map(lambda k: got.get(k, {}).get("verdict", "missing"))
    q["meaning"] = q.pair_id.map(lambda k: got.get(k, {}).get("meaning", ""))
    q["reason"] = q.pair_id.map(lambda k: got.get(k, {}).get("reason", ""))
    return q


def groups(edges, vec, n):
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i, j in edges:
        parent[find(i)] = find(j)
    comp = defaultdict(list)
    for x in {i for e in edges for i in e}:
        comp[find(x)].append(x)
    merged, held = [], []
    for g in comp.values():
        g = sorted(g)
        V = vec[g]
        min_cos = float((V @ V.T).min())
        (held if len(g) > MAX_GROUP or min_cos < COS_GROUP else merged).append((g, min_cos))
    return merged, held


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    u, vec, al, men = load()
    p, short = candidates(u, vec, men)
    print(f"{len(u)} skills; {len(p)} candidate pairs: " + ", ".join(f"{k} {v}" for k, v in p.route.value_counts().items())
          + f"; sources: {p.sources.str.split(';').explode().value_counts().to_dict()}; short/ambiguous names {len(short)}")
    ev = longest_evidence(men)
    q = llm(p, u, ev, a.dry_run)
    if q is None:
        return
    p = p.merge(q[["i", "j", "pair_id", "llm_verdict", "meaning", "reason"]], on=["i", "j"], how="left")
    p["do_merge"] = (p.route == "auto") | ((p.route == "llm") & (p.llm_verdict == "same")
                                        & ~(p.short_ambig & (p.meaning.fillna("").str.strip() == "")))
    print("LLM verdicts:", q.llm_verdict.value_counts().to_dict())
    merged, held = groups(list(zip(p[p.do_merge].i, p[p.do_merge].j)), vec, len(u))

    keys, mc = u.skill_key.tolist(), u.mention_count.tolist()
    canon = {k: k for k in keys}
    gid = {}
    for n, (g, _) in enumerate(merged):
        best = min(g, key=lambda x: (-mc[x], len(keys[x]), keys[x]))
        for x in g:
            canon[keys[x]], gid[keys[x]] = keys[best], f"G{n:04d}"
    held_keys = {keys[x]: f"H{n:03d}" for n, (g, _) in enumerate(held) for x in g}
    inc = defaultdict(list)
    for r in p[p.do_merge].itertuples():
        for x in (r.a, r.b):
            inc[x].append(r)

    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in al.itertuples():
        c = r.canonical_key
        e = inc.get(c, [])
        method = ("held_for_review" if c in held_keys else
                  ";".join(sorted({"exact_norm" if x.route == "auto" else "llm_same" for x in e})) if canon[c] != c or c in gid else "self")
        llm_e = [x for x in e if x.route == "llm"]
        rows.append({"raw_name": r.skill_key, "alias_rules": r.rules, "alias_canonical": c, "canonical_name": canon[c],
                     "canonical_skill_id": "SK" + hashlib.sha1(canon[c].encode()).hexdigest()[:10],
                     "method": method, "group": gid.get(c, held_keys.get(c, "")),
                     "llm_verdict": llm_e[0].llm_verdict if llm_e else "",
                     "stated_meaning": next((x.meaning for x in llm_e if x.meaning), "")})
    er = pd.DataFrame(rows)
    er.to_csv(OUT / "entity_resolution.csv", index=False)
    p.drop(columns=["i", "j"]).to_csv(OUT / "er_pairs.csv", index=False)
    hrows = [{"held_group": f"H{n:03d}", "n_names": len(g), "min_cos": round(mc_, 3), "names": " | ".join(keys[x] for x in g)}
             for n, (g, mc_) in enumerate(held)]
    pd.DataFrame(hrows, columns=["held_group", "n_names", "min_cos", "names"]).to_csv(OUT / "er_held_groups.csv", index=False)

    # resolved bundle: aliases (raw key -> ER canonical), unique skills (name: most frequent evidence), links
    m2 = er.set_index("raw_name").canonical_name
    al2 = al.assign(canonical_key=al.skill_key.map(m2),
                    rules=[(r + ";ER" if r else "ER") if c != k else r for r, c, k in zip(al.rules, al.skill_key.map(m2), al.canonical_key)])
    al2.to_csv(OUT / "aliases.csv", index=False)
    men["er"] = men.skill_key.map(m2)
    first = {}
    for n, (k, e) in enumerate(zip(men.er, men.evidence)):
        first.setdefault((k, e), n)
    cnt = men.groupby(["er", "evidence"]).size().rename("n").reset_index()
    cnt["first"] = [first[(k, e)] for k, e in zip(cnt.er, cnt.evidence)]
    top = cnt.sort_values(["er", "n", "first"], ascending=[True, False, True]).drop_duplicates("er").set_index("er").evidence
    lab = u.set_index("skill_key").display_label
    nu = (men.groupby("er").agg(mention_count=("posting_id", "size"), posting_count=("posting_id", "nunique"))
          .reset_index().rename(columns={"er": "skill_key"}))
    nu.insert(1, "display_label", nu.skill_key.map(lab))
    nu["evidence_phrase"] = nu.skill_key.map(top)
    nu["embed_text"] = nu.skill_key + ": " + nu.evidence_phrase
    nu = nu.sort_values("skill_key").reset_index(drop=True)
    # check: unchanged skills must reproduce canonical_ev exactly
    same = u.merge(nu, on="skill_key", suffixes=("", "_new"))
    same = same[~same.skill_key.isin(gid)]
    bad = (same.embed_text != same.embed_text_new) | (same.mention_count != same.mention_count_new)
    assert bad.mean() < 0.001, f"{int(bad.sum())} unchanged skills do not reproduce canonical_ev"
    nu.to_csv(OUT / "unique_skills.csv", index=False)
    links = pd.read_csv(SRC / "skill_links.csv", keep_default_na=False)
    links[links.skill.isin(set(nu.skill_key))].to_csv(OUT / "skill_links.csv", index=False)
    shutil.copy(SRC / "embedding_model.json", OUT / "embedding_model.json")

    # 50 random merges for review
    mg = er[(er.alias_canonical != er.canonical_name)].drop_duplicates("alias_canonical")
    s = mg.sample(min(50, len(mg)), random_state=42)
    s = s.assign(evidence_name=s.alias_canonical.map(ev), evidence_canonical=s.canonical_name.map(ev), check="")
    s = s[["alias_canonical", "canonical_name", "method", "llm_verdict", "stated_meaning", "evidence_name",
           "evidence_canonical", "check"]].rename(columns={"alias_canonical": "name"})
    xl = OUT / "er_check_50.xlsx"
    with pd.ExcelWriter(xl, engine="openpyxl") as w:
        s.to_excel(w, index=False, sheet_name="check")
        from openpyxl.worksheet.datavalidation import DataValidation
        ws = w.sheets["check"]
        dv = DataValidation(type="list", formula1='"correct,wrong"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"H2:H{len(s) + 1}")
        for col, wd in zip("ABCDEFGH", (28, 28, 14, 12, 34, 50, 50, 10)):
            ws.column_dimensions[col].width = wd
    n_after = nu.shape[0]
    print(f"skills {len(u)} -> {n_after} ({len(u) - n_after} merged away); merge groups {len(merged)} "
          f"(sizes {Counter(len(g) for g, _ in merged)}); held for review {len(held)} groups "
          f"({sum(len(g) for g, _ in held)} names); methods {er.drop_duplicates('alias_canonical').method.value_counts().to_dict()}")


if __name__ == "__main__":
    main()
