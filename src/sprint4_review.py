"""Sprint 4 naming report, cut B group names, misfit skills and the three review sheets (gpt-oss-120b names).

    py src/sprint4_review.py            # live Groq calls for the 33 cut B groups (cached: a re-run costs nothing)

Needs `py src/name_topics.py --model gpt-oss` to have finished (reports/sprint4_naming/topic_names.csv).
No gold / test data is read. Nothing here is a review decision: the sheets are for the three reviewers.
Outputs in reports/sprint4_naming/: naming_report.md, group_names.csv, agreement_with_qwen.csv, misfits.csv,
review_<name>.xlsx, review_allocation.csv.
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import name_topics as nt  # noqa: E402

ROOT = nt.ROOT
nt.MODEL, nt.SETTINGS, OUT = nt.MODELS["gpt-oss"]
HIER = ROOT / "reports/sprint4_hierarchy/hierarchy_B.csv"
GPROMPT = ROOT / "prompts/group_naming_batch_v1.txt"
GCACHE = ROOT / "cache/groq/group_naming"
QCACHE = ROOT / "cache/groq/topic_naming"
FUNCS = ROOT / "data/raw/linkedin/jobs/job_skills.csv"
MENTIONS = ROOT / "data/processed/sprint3_full_2026-10-22/prepared_mentions.csv"
SEED = 20261105
PEOPLE = ["Dhanush", "Priyanka", "Lochan"]
# Reviewer areas -> LinkedIn job-function codes of the postings a topic's skills come from (our mapping)
AREAS = {"Priyanka": {"SALE", "MRKT", "ADVR", "BD", "IT"},
         "Lochan": {"HCPR", "ENG", "MNFC", "PROD", "SUPL", "DIST", "QA", "PRCH"}}
AREA_MIN = 0.5      # a topic belongs to an area when >= half its postings carry that area's codes (and more than the other)
N_TOP_MISFIT = 30
DECISIONS = "keep,rename,not_a_skill,mixed"


def tokens(prompt_version):
    t = pd.read_csv(ROOT / "reports/token_calls.csv")
    t = t[(t.model == nt.MODEL) & (t.prompt_version == prompt_version)]
    return len(t), int(t.tokens_in.sum()), int(t.tokens_out.sum())


def name_groups(names, hb):
    system = GPROMPT.read_text(encoding="utf-8")
    psha = hashlib.sha256(system.encode()).hexdigest()
    nm = names.set_index("topic_id").name
    items = []
    for lv in ("L4", "L3"):
        for g, sub in hb.groupby(lv):
            items.append({"topic_id": g, "level": lv, "n_topics": len(sub),
                          "child_topic_names": sorted(nm[sub.topic_id].tolist())})
    l4 = [x for x in items if x["level"] == "L4"]
    l3 = [x for x in items if x["level"] == "L3"]
    batches = [l4] + [list(b) for b in np.array_split(np.array(l3, dtype=object), int(np.ceil(len(l3) / nt.BATCH)))]
    rows = []
    for x, b in name_batches(batches):
        rows.append({"level": b["level"], "group_id": b["topic_id"], "new_name": x["name"].strip(),
                     "flag": x["flag"], "reason": x.get("reason", ""), "n_topics": b["n_topics"],
                     "child_topic_names": "; ".join(b["child_topic_names"])})
    g = pd.DataFrame(rows)
    g.to_csv(OUT / "group_names.csv", index=False)
    return g, psha


def name_items(items, tag="rebuild_group_batch"):
    """Name upper-level groups (dicts with topic_id = group id, level, n_topics, child_topic_names), <= 10 per call."""
    batches = []
    for lv in ("L4", "L3", "L2"):
        it = [x for x in items if x["level"] == lv]
        if it:
            batches += [list(b) for b in np.array_split(np.array(it, dtype=object), int(np.ceil(len(it) / nt.BATCH)))]
    return [x for x, _ in name_batches(batches, tag)]


def name_batches(batches, tag="group_batch"):
    system = GPROMPT.read_text(encoding="utf-8")
    psha = hashlib.sha256(system.encode()).hexdigest()
    load_dotenv(ROOT / ".env")
    key = os.getenv("GROQ_API_KEY")
    GCACHE.mkdir(parents=True, exist_ok=True)
    pairs = []
    for i, batch in enumerate(batches):
        text = json.dumps({"topics": batch}, ensure_ascii=False, sort_keys=True)
        ck = hashlib.sha256(f"{nt.MODEL}|{psha}|{json.dumps(nt.SETTINGS, sort_keys=True)}|{text}".encode()).hexdigest()
        f = GCACHE / f"{ck}.json"
        ans = json.loads(f.read_text(encoding="utf-8"))["answer"] if f.exists() else None
        for attempt in range(3 if ans is None else 0):
            a, u = nt.call(system, batch, key)
            with open(nt.CALLS_LOG, "a", encoding="utf-8") as fh:
                fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())},groq,{nt.MODEL},"
                         f"group_naming_batch_v1,{tag}_{i:02d},{u.get('prompt_tokens', 0)},"
                         f"{u.get('completion_tokens', 0)}\n")
            if nt.valid(a, batch):
                ans = a
                f.write_text(json.dumps({"model": nt.MODEL, "prompt_sha256": psha, "settings": nt.SETTINGS,
                                         "groups": [b["topic_id"] for b in batch], "usage": u, "answer": a},
                                        ensure_ascii=False, indent=1), encoding="utf-8")
                break
            print(f"group batch {i}: invalid answer (attempt {attempt + 1})")
            time.sleep(3)
        if ans is None:
            sys.exit(f"group batch {i} not named")
        pairs += list(zip(nt.valid(ans, batch), batch))
    return pairs


def qwen_agreement(names):
    from sentence_transformers import SentenceTransformer
    q = []
    for f in QCACHE.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d["model"] == nt.MODELS["qwen"][0]:
            q += [{"topic_id": x["topic_id"], "qwen_name": x["name"].strip(), "qwen_flag": x["flag"]}
                  for x in d["answer"]["topics"]]
    q = pd.DataFrame(q).merge(names[["topic_id", "name", "flag"]], on="topic_id")
    m = SentenceTransformer("BAAI/bge-small-en-v1.5")
    a = m.encode(q.name.tolist(), normalize_embeddings=True)
    b = m.encode(q.qwen_name.tolist(), normalize_embeddings=True)
    q["cosine"] = (a * b).sum(axis=1).round(3)
    q["agreement"] = np.where(q.name.map(nt.norm) == q.qwen_name.map(nt.norm), "exact",
                              np.where(q.cosine >= 0.80, "close", "different"))
    q.to_csv(OUT / "agreement_with_qwen.csv", index=False)
    return q


def topic_areas(mem):
    men = pd.read_csv(MENTIONS, usecols=["posting_id", "skill_key"])
    men = men[men.posting_id.str.startswith("li_")]
    men["job_id"] = men.posting_id.str[3:].astype("int64")
    fn = pd.read_csv(FUNCS).groupby("job_id").skill_abr.apply(set)
    tp = mem[["skill_key", "topic_id"]].merge(men[["skill_key", "job_id"]], on="skill_key").drop_duplicates(
        ["topic_id", "job_id"])
    tp["codes"] = tp.job_id.map(fn)
    tp = tp.dropna(subset=["codes"])
    out = {}
    for t, g in tp.groupby("topic_id"):
        sh = {p: float(g.codes.map(lambda c: bool(c & s)).mean()) for p, s in AREAS.items()}
        best = max(sh, key=sh.get)
        out[t] = best if sh[best] >= AREA_MIN and sh[best] > min(sh.values()) else None
    return out


def misfits(mem, hb, nm, show):
    keys = pd.read_csv(nt.SNAP / "skills.csv", keep_default_na=False).set_index("skill_key").vector_row
    V = np.load(nt.SNAP / "vectors.npy")
    C = np.load(nt.FEAT / "topic_centroids.npy")
    tid = pd.read_csv(nt.FEAT / "topic_ids.csv").topic_id.tolist()
    h = [t for t in tid if t in set(hb.topic_id)]
    Ch = C[[tid.index(t) for t in h]]
    Ch = Ch / np.linalg.norm(Ch, axis=1, keepdims=True)
    m = mem[mem.topic_id.isin(h)].copy()
    S = (V[keys[m.skill_key].to_numpy()] / np.linalg.norm(V[keys[m.skill_key].to_numpy()], axis=1, keepdims=True)) @ Ch.T
    own = np.array([h.index(t) for t in m.topic_id])
    m["cos_own"] = S[np.arange(len(m)), own]
    S[np.arange(len(m)), own] = -np.inf
    near = S.argmax(axis=1)
    m["nearest_topic_id"] = [h[i] for i in near]
    m["cos_nearest"] = S[np.arange(len(m)), near]
    m["margin"] = m.cos_own - m.cos_nearest
    cut = m.cos_own.quantile(0.05)
    closer, low = m.margin < 0, m.cos_own <= cut
    m["reason"] = np.select([closer & low, closer, low], ["both", "closer_to_other", "low_own_5pct"], "")
    m = m[m.reason != ""].sort_values("margin")
    m.insert(0, "skill", m.skill_key.map(lambda k: show.get(k, k)))
    m["topic_name"] = m.topic_id.map(nm)
    m["nearest_topic_name"] = m.nearest_topic_id.map(nm)
    for c in ("cos_own", "cos_nearest", "margin"):
        m[c] = m[c].round(4)
    m = m[["skill", "skill_key", "topic_id", "topic_name", "cos_own", "nearest_topic_id", "nearest_topic_name",
           "cos_nearest", "margin", "reason"]]
    m.to_csv(OUT / "misfits.csv", index=False)
    return m, len(mem[mem.topic_id.isin(h)]), int(closer.sum()), int(low.sum()), int((closer & low).sum()), float(cut)


def write_sheet(path, topics, groups, mis):
    def tidy(ws, cols, widths):
        for c, w in zip(cols, widths):
            ws.column_dimensions[c].width = w
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        for cell in ws[1]:
            cell.font = Font(bold=True)
        ws.freeze_panes = "A2"

    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in (("topics", topics), ("groups", groups), ("misfits", mis)):
            df.to_excel(xw, sheet_name=name, index=False)
        wb = xw.book
        tidy(wb["topics"], "ABCDEFGHIJKL", [9, 13, 8, 9, 30, 30, 11, 60, 12, 14, 26, 30])
        tidy(wb["groups"], "ABCDEFGHI", [9, 7, 10, 30, 9, 70, 14, 26, 30])
        tidy(wb["misfits"], "ABCDEFGHIJKLMNO", [9, 10, 28, 9, 26, 9, 9, 26, 10, 14, 11, 26, 10, 30, 30])
        for ws, col, n in ((wb["topics"], "J", len(topics)), (wb["groups"], "G", len(groups))):
            dv = DataValidation(type="list", formula1=f'"{DECISIONS}"', allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{col}2:{col}{n + 1}")


def main():
    names = pd.read_csv(OUT / "topic_names.csv", keep_default_na=False)
    agree = pd.read_csv(OUT / "agreement_with_lochan.csv", keep_default_na=False)
    top30 = pd.read_csv(OUT / "top30_disagreements.csv", keep_default_na=False)
    hb = pd.read_csv(HIER, keep_default_na=False)
    show = pd.read_csv(nt.INDEX, keep_default_na=False).set_index("skill_key").display_label
    rep = pd.read_csv(nt.FEAT / "representative_skills.csv", keep_default_na=False)
    top10 = rep[rep["rank"] <= 10].sort_values(["topic_id", "rank"]).groupby("topic_id").skill_key.apply(
        lambda s: "; ".join(show.get(k, k) for k in s))
    mem = pd.read_csv(nt.SNAP / "memberships.csv", keep_default_na=False)
    mem = mem[mem.state == "assigned"]
    nm = names.set_index("topic_id").name
    lo = agree.set_index("topic_id").lochan_name
    par = hb.set_index("topic_id").L2

    groups, gsha = name_groups(names, hb)
    q = qwen_agreement(names)
    area = topic_areas(mem)
    mis, n_sk, n_closer, n_low, n_both, low_cut = misfits(mem, hb, nm, show)

    # ---- review items
    rng = np.random.default_rng(SEED)
    dis = top30.topic_id.tolist()
    flagged = [t for t in names[names.flag != "ok"].topic_id if t not in dis]
    pool = sorted(set(names.topic_id) - set(dis) - set(flagged))
    rand = rng.choice(pool, 30, replace=False).tolist()
    shared, rand_rest = rand[:10], rand[10:]
    sheets = {p: [] for p in PEOPLE}            # (kind, id, item_type, shared)
    for t in shared:
        for p in PEOPLE:
            sheets[p].append(("topic", t, "random", "yes"))
    rest = [("topic", t, "flagged") for t in flagged] + [("topic", t, "random") for t in rand_rest]
    for t in dis:
        if area.get(t):
            sheets[area[t]].append(("topic", t, "disagreement", "no"))
        else:
            rest.append(("topic", t, "disagreement"))
    for lv in ("L4", "L3"):                      # each person gets some L4 and some L3 groups
        gl = groups[groups.level == lv].group_id.tolist()
        rng.shuffle(gl)
        for j, g in enumerate(gl):
            sheets[PEOPLE[j % 3]].append(("group", g, "group", "no"))
    order = rng.permutation(len(rest))
    for j in order:                              # everything else: to the sheet with the fewest items
        p = min(PEOPLE, key=lambda x: (len(sheets[x]), PEOPLE.index(x)))
        sheets[p].append((*rest[j], "no"))
    top_mis = mis.head(N_TOP_MISFIT).reset_index(drop=True)

    alloc = []
    gidx = groups.set_index("group_id")
    for pi, p in enumerate(PEOPLE):
        it = sorted(sheets[p], key=lambda x: (x[0] != "topic", ["random", "disagreement", "flagged", "group"].index(x[2]), x[1]))
        tr = [{"item_type": ty, "shared": sh, "topic_id": t, "new_name": nm[t], "lochan_name": lo.get(t, ""),
               "flag": names.set_index("topic_id").flag[t], "top_10_members": top10[t],
               "parent_group": par.get(t, "(not in hierarchy)")} for k, t, ty, sh in it if k == "topic"]
        trd = pd.DataFrame(tr)
        trd.insert(0, "sheet_row", range(1, len(trd) + 1))
        trd[["decision", "better_name", "note"]] = ""
        gr = pd.DataFrame([{"level": gidx.level[g], "group_id": g, "new_name": gidx.new_name[g],
                            "flag": gidx.flag[g], "child_topic_names": gidx.child_topic_names[g]}
                           for k, g, ty, sh in it if k == "group"]).sort_values(["level", "group_id"], ascending=[False, True])
        gr.insert(0, "sheet_row", range(1, len(gr) + 1))
        gr[["decision", "better_name", "note"]] = ""
        mi = top_mis.iloc[pi::3].copy()
        mi.insert(0, "item_type", "misfit")
        mi.insert(0, "sheet_row", range(1, len(mi) + 1))
        mi = mi.drop(columns=["skill_key", "margin"])
        mi[["keep_here", "move_to", "remove", "note"]] = ""
        write_sheet(OUT / f"review_{p.lower()}.xlsx", trd, gr, mi)
        for r in trd.itertuples():
            alloc.append({"reviewer": p, "kind": "topic", "item_type": r.item_type, "shared": r.shared, "id": r.topic_id})
        for r in gr.itertuples():
            alloc.append({"reviewer": p, "kind": "group", "item_type": "group", "shared": "no", "id": r.group_id})
        for r in mi.itertuples():
            alloc.append({"reviewer": p, "kind": "misfit", "item_type": "misfit", "shared": "no",
                          "id": f"{r.skill}|{r.topic_id}"})
    alloc = pd.DataFrame(alloc)
    alloc.to_csv(OUT / "review_allocation.csv", index=False)

    # ---- report
    inh = names[names.topic_id.isin(hb.topic_id)]
    n_n, ti, to = tokens("topic_naming_batch_v1")
    g_n, gi, go = tokens("group_naming_batch_v1")
    fl = pd.concat([names.flag.value_counts().rename("all 374"), inh.flag.value_counts().rename(f"in hierarchy ({len(inh)})")],
                   axis=1).reindex(["ok", "vague", "mixed", "not_a_skill"]).fillna(0).astype(int)
    ag = pd.concat([agree.agreement.value_counts().rename("vs Lochan (374)"),
                    agree[agree.topic_id.isin(hb.topic_id)].agreement.value_counts().rename(f"vs Lochan, in hierarchy ({len(inh)})"),
                    q.agreement.value_counts().rename(f"vs Qwen ({len(q)})")], axis=1).reindex(
        ["exact", "close", "different"]).fillna(0).astype(int)
    qf = pd.crosstab(q.flag.rename("gpt-oss flag"), q.qwen_flag.rename("Qwen flag"))
    dt = top30.copy()
    dt["top_10_members"] = dt.topic_id.map(top10)
    dt["area"] = dt.topic_id.map(lambda t: area.get(t) or "-")
    dt = dt[["topic_id", "name", "lochan_name", "flag", "cosine", "area", "top_10_members"]].rename(
        columns={"name": "new_name", "cosine": "name_cosine"})
    st = {k: v for k, v in nt.MODELS["gpt-oss"][1].items()}
    per = alloc.groupby(["reviewer", "item_type"]).size().unstack(fill_value=0)
    per["total"] = per.sum(axis=1)
    md = [
        "# Sprint 4 topic naming report (gpt-oss-120b, AI-generated, unreviewed)", "",
        "## Why the model changed", "",
        "Naming started on `qwen/qwen3.8-27b` (Groq free tier) but stopped at 10 of 38 batches (100 topics): Qwen's daily "
        "Groq token quota was used up by the QwenBatch v3 extraction run. All 374 topics were re-named with "
        "`openai/gpt-oss-120b` (Groq free tier, its own daily limit) so that every name comes from one model. The 100 Qwen "
        "names are kept in the cache and used only as a comparison below.", "",
        "## Model, prompt, settings, tokens", "",
        f"- Model `{nt.MODEL}` (Groq); settings `{json.dumps(st)}`; JSON mode; reasoning not returned.",
        f"- Topics: prompt `prompts/topic_naming_batch_v1.txt` (sha {hashlib.sha256(nt.PROMPT.read_bytes()).hexdigest()[:12]}, "
        "same prompt as the Qwen run), script `src/name_topics.py --model gpt-oss`, 10 topics per call, 38 batches. "
        f"Calls {n_n} (incl. {n_n - 38} invalid answers, retried), tokens in {ti:,} / out {to:,} (total {ti + to:,}). "
        "Token check after the first 2 calls: 5,643 tokens -> projected ~107k for 38 calls (limit 180k).",
        f"- Groups: prompt `prompts/group_naming_batch_v1.txt` (sha {gsha[:12]}, same style, input = child topic names), "
        f"script `src/sprint4_review.py`, cut B L4 in 1 call, L3 in 3 calls. Calls {g_n}, tokens in {gi:,} / out {go:,}.",
        "- Caches: `cache/groq/topic_naming/`, `cache/groq/group_naming/`; key = sha256(model | prompt sha | settings | payload).",
        "- Data: the frozen Sprint 4 snapshot only. No gold or test postings are read.", "",
        "## Flags", "", fl.to_markdown(), "",
        "## Agreement", "",
        "exact = equal after lowercasing and dropping punctuation, \"and\", \"&\"; close = cosine of the two names' "
        "`BAAI/bge-small-en-v1.5` embeddings >= 0.80; different = otherwise.", "",
        ag.to_markdown(), "", f"Flag agreement with Qwen on the same {len(q)} topics:", "", qf.to_markdown(), "",
        "## 30 biggest disagreements with Lochan's names (lowest name cosine)", "",
        "`area` = reviewer area from the postings' LinkedIn job functions (see README); top 10 = members closest to "
        "the topic centre.", "", dt.to_markdown(index=False), "",
        "## Cut B group names (L4 = 8, L3 = 25)", "",
        groups.flag.value_counts().to_frame("groups").to_markdown(), "",
        groups[["level", "group_id", "new_name", "flag", "n_topics", "reason"]].to_markdown(index=False), "",
        "## Misfit skills (335 hierarchy topics, assigned members)", "",
        f"Cosine of each skill to its own topic centroid and to the nearest other hierarchy topic centroid "
        f"(normalised vectors, Lochan's centroids). Skills: {n_sk:,}. Closer to another topic: {n_closer:,}. "
        f"Lowest 5% own-topic cosine (<= {low_cut:.4f}): {n_low:,}. Both: {n_both:,}. Listed (union): {len(mis):,} "
        "(`misfits.csv`). The 30 with the most negative margin (own minus nearest) are in the review sheets.", "",
        "## Review sheets", "",
        "`review_dhanush.xlsx`, `review_priyanka.xlsx`, `review_lochan.xlsx` (tabs topics / groups / misfits); how to "
        "decide: `README.md`. Items per sheet:", "", per.to_markdown(), "",
        f"Random sample: seed {SEED}, 30 topics that are neither flagged nor in the top 30; the first 10 are in all "
        "three sheets (`shared = yes`) to measure agreement.", ""]
    (OUT / "naming_report.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
