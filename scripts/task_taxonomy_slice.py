"""Task taxonomy thin slice on the E01-E13 gold tasks (2026-12-03). Offline: local models, no API.

  python scripts/task_taxonomy_slice.py

Stages c (canonical), d (dedup), f (O*NET map), e (emerging list), g (task -> skill, within the posting).
Thresholds live in the modules (src/task_taxonomy/) and were fixed before this run.
Outputs: reports/task_taxonomy/2026-12-03-slice/. Committed files hold IDs, canonical keys, O*NET and skill names only;
task text and evidence quotes go only to the two review workbooks (gitignored, also copied to Downloads).
"""
from __future__ import annotations

import hashlib, json, random, re, shutil, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import data_paths as DP  # noqa: E402
import score_tasks_v3 as CLI  # noqa: E402
import task_scoring_v3 as SV  # noqa: E402
from task_taxonomy import canonical as C, dedup as D, emerging as E, onet_map as O, task_skill as TS  # noqa: E402
from task_taxonomy.embed import MODELS, encoder  # noqa: E402

OUT = ROOT / "reports/task_taxonomy/2026-12-03-slice"
GOLD = ROOT / "data/eval/task_gold/task_gold_E01_E13_R1_R20_template.xlsx"
ONET = ROOT / "data/external/onet/31.0"
ONET_MANIFEST = ROOT / "data/external/onet/onet_31.0_manifest.json"
MAIN = DP.DATA_ROOT                          # env TAXONOMY_DATA_ROOT, default C:\master (src/data_paths.py)
RUN = MAIN / "data/processed/sprint3_batch3s_2026-11-18"
CER = RUN / "canonical_er"
SKILL_INPUTS = {"mentions": RUN / "prepared_mentions.csv", "aliases": CER / "aliases.csv",
                "entity_resolution": CER / "entity_resolution.csv", "unique_skills": CER / "unique_skills.csv",
                "skill_links_esco": CER / "skill_links.csv"}
ROLE_MAP = ROOT / "config/role_onet_map.csv"
EVAL_SET = ROOT / "data/task_extraction/eval_25.csv"
SEED = 20261203
DOWNLOADS = Path.home() / "Downloads"
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def gold_tasks(texts):
    sheets, skipped = CLI.load_gold(GOLD, texts, include_in_progress=True)
    ev = pd.read_csv(EVAL_SET, dtype=str).set_index("posting_id")
    rows = [{"task_id": g.id, "posting_id": s["posting_id"], "sheet": s["sheet"],
             "sector": ev.sector[s["posting_id"]], "role_group": ev.role_group[s["posting_id"]],
             "task": g.task, "evidence": g.evidence, "spans": g.spans}
            for s in sheets for g in s["golds"]]
    return pd.DataFrame(rows), sheets, skipped


def skill_mentions(posting_ids):
    pm = pd.read_csv(SKILL_INPUTS["mentions"], keep_default_na=False,
                     usecols=["statement_id", "posting_id", "skill", "evidence", "skill_key"])
    pm = pm[pm.posting_id.isin(posting_ids)].copy()
    al = pd.read_csv(SKILL_INPUTS["aliases"], keep_default_na=False).set_index("skill_key").canonical_key
    er = pd.read_csv(SKILL_INPUTS["entity_resolution"], keep_default_na=False).drop_duplicates("canonical_name")
    sid = er.set_index("canonical_name").canonical_skill_id
    pm["canonical"] = pm.skill_key.map(al)
    pm["skill_id"] = pm.canonical.map(sid)
    u = pd.read_csv(SKILL_INPUTS["unique_skills"], keep_default_na=False).set_index("skill_key").display_label
    pm["skill_name"] = pm.canonical.map(u).fillna(pm.canonical)
    sl = pd.read_csv(SKILL_INPUTS["skill_links_esco"], keep_default_na=False)
    esco = sl[sl.source.str.startswith("ESCO")].drop_duplicates("skill").set_index("skill").ref_id
    pm["esco_id"] = pm.canonical.map(esco).fillna("")
    if pm.skill_id.isna().any():
        sys.exit(f"STOP: {int(pm.skill_id.isna().sum())} mentions without a resolved skill ID")
    return pm


def write_xlsx(df, path, sheet):
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        df.to_excel(w, index=False, sheet_name=sheet)
        ws = w.sheets[sheet]
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(60, max(10, max(len(str(c.value or "")) for c in col)))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    texts, _ = CLI.postings_texts(CLI.MAIN_POSTINGS)
    tasks, sheets, skipped = gold_tasks(texts)
    M = {"n_tasks": len(tasks), "n_postings_scored": len(sheets), "none_sheets": [s["sheet"] for s in sheets if not s["golds"]],
         "skipped_sheets": len(skipped)}

    # c. canonical (+ run twice)
    can = [C.canonical(t) for t in tasks.task]
    M["lemmatiser_run_twice_identical"] = can == [C.canonical(t) for t in tasks.task]
    tasks = pd.concat([tasks, pd.DataFrame(can)], axis=1)
    onet = O.load_onet(ONET)
    onet_first = {SV.main_verb(s) for s in onet["all_statements"].statement}
    vc = tasks.verb.value_counts()
    M["verbs"] = {"distinct": int(len(vc)), "top20": vc.head(20).to_dict(), "empty_verb": int((tasks.verb == "").sum()),
                  "task_share_verb_in_onet_first_words": round(float(tasks.verb.isin(onet_first).mean()), 4),
                  "distinct_share_in_onet_first_words": round(float(np.mean([v in onet_first for v in vc.index])), 4),
                  "not_in_onet": sorted(v for v in vc.index if v not in onet_first)}

    # d. dedup
    bge = encoder("bge")
    tasks, merges = D.dedup(tasks, bge)
    M["dedup"] = {"tasks": len(tasks), "distinct_keys": int(tasks.canonical_key.nunique()),
                  "groups": int(tasks.group_id.nunique()), "exact_duplicate_rows": int(len(tasks) - tasks.canonical_key.nunique()),
                  "near_merges": len(merges), "examples_exact": tasks[tasks.canonical_key.duplicated(keep=False)]
                  .groupby("canonical_key").task_id.apply(list).head(10).to_dict()}
    pd.DataFrame(merges, columns=["verb", "a", "b", "cosine"]).to_csv(OUT / "dedup_near_merges.csv", index=False)

    # f. O*NET map (bge) + MiniLM stability
    mapped, _ = O.map_tasks(list(tasks.task), onet, bge)
    mini, _ = O.map_tasks(list(tasks.task), onet, encoder("minilm"))
    tasks = pd.concat([tasks.reset_index(drop=True), mapped], axis=1)
    matched = tasks.dwa_id != O.UNMATCHED
    rm = pd.read_csv(ROLE_MAP)
    socs = rm.groupby("role_group").soc.agg(set)
    tasks["occupation_consistent"] = [
        ("" if not m else ("no_role_mapping" if rg not in socs else bool(O.occupations_of(d, onet["links"]) & socs[rg])))
        for m, d, rg in zip(matched, tasks.dwa_id, tasks.role_group)]
    cons = tasks.occupation_consistent[matched]
    M["onet"] = {"dwas": len(onet["dwas"]), "linked_statements": len(onet["statements"]),
                 "matched": int(matched.sum()), "coverage": round(float(matched.mean()), 4),
                 "unmatched_low_score": int(((~matched) & (tasks.score < O.MIN_SCORE)).sum()),
                 "unmatched_small_margin": int(((~matched) & (tasks.score >= O.MIN_SCORE)).sum()),
                 "score_quartiles": tasks.score.quantile([0, .25, .5, .75, 1]).round(4).tolist(),
                 "margin_quartiles": tasks.margin.quantile([0, .25, .5, .75, 1]).round(4).tolist(),
                 "coverage_by_sector": tasks.groupby("sector").apply(lambda d: round(float((d.dwa_id != O.UNMATCHED).mean()), 4)).to_dict(),
                 "distinct_dwas": int(tasks.dwa_id[matched].nunique()), "distinct_iwas": int(tasks.iwa_id[matched].nunique()),
                 "distinct_gwas": int(tasks.gwa_id[matched].nunique()),
                 "occupation_consistent": int((cons == True).sum()), "occupation_inconsistent": int((cons == False).sum()),  # noqa: E712
                 "no_role_mapping": int((cons == "no_role_mapping").sum()),
                 "role_groups_without_mapping": sorted(set(tasks.role_group) - set(socs.index))}
    top5 = lambda r: set(r[:5])
    M["stability"] = {"minilm_same_top1_share": round(float(np.mean(mapped.top1 == mini.top1)), 4),
                      "minilm_top5_overlap_mean": round(float(np.mean([len(top5(a) & top5(b)) / 5 for a, b in
                                                                         zip(mapped.top10_ids, mini.top10_ids)])), 4),
                      "minilm_coverage": round(float((mini.dwa_id != O.UNMATCHED).mean()), 4),
                      "minilm_same_assignment_share": round(float(np.mean(mapped.dwa_id == mini.dwa_id)), 4),
                      "lemmatiser_run_twice_identical": M["lemmatiser_run_twice_identical"]}
    rows = [{"task_id": t, "rank": k + 1, "dwa_id": d, "score": s} for t, ids, sc in
            zip(tasks.task_id, tasks.top10_ids, tasks.top10_scores) for k, (d, s) in enumerate(zip(ids, sc))]
    pd.DataFrame(rows).to_csv(OUT / "onet_top10.csv", index=False)

    # e. emerging
    em = E.unmatched(tasks)
    em[["task_id", "sheet", "sector", "canonical_key", "top1", "score", "margin", "reason"]].to_csv(OUT / "emerging.csv", index=False)

    # g. task -> skill
    ments = skill_mentions(set(tasks.posting_id))
    links = TS.link_all(texts, tasks, ments)
    stm_post = ments.set_index("statement_id").posting_id
    leaks = int((links.statement_id.map(stm_post) != links.posting_id).sum())
    links = links.merge(ments.drop_duplicates("skill_id")[["skill_id", "skill_name", "esco_id"]], on="skill_id", how="left")
    stats = TS.pair_stats(links, tasks, ments)
    ex = links[links.link_type == TS.EXPLICIT]
    per = links.groupby(["task_id", "link_type"]).size().unstack(fill_value=0).reindex(tasks.task_id, fill_value=0)
    M["task_skill"] = {"mentions_in_postings": len(ments), "links": len(links), "explicit": len(ex),
                       "posting": int((links.link_type == TS.POSTING).sum()),
                       "share_tasks_with_explicit": round(float((per.get(TS.EXPLICIT, 0) > 0).mean()), 4),
                       "explicit_per_task_mean": round(float(per.get(TS.EXPLICIT, pd.Series(0)).mean()), 2),
                       "explicit_per_task_median": float(per.get(TS.EXPLICIT, pd.Series(0)).median()),
                       "posting_per_task_mean": round(float(per.get(TS.POSTING, pd.Series(0)).mean()), 2),
                       "explicit_why": ex.why.value_counts().to_dict(),
                       "explicit_with_esco_id_share": round(float((ex.esco_id != "").mean()), 4),
                       "links_leaving_posting": leaks, "pairs": len(stats),
                       "pairs_pending": int((stats.lift == TS.PENDING).sum()), "max_support": int(stats.support.max())}
    links[["posting_id", "task_id", "skill_id", "skill_name", "esco_id", "link_type", "why", "statement_id"]].to_csv(
        OUT / "task_skill_links.csv", index=False)
    stats.to_csv(OUT / "task_skill_pair_stats.csv", index=False)

    # committed per-task table (no task text / evidence)
    keep = ["task_id", "posting_id", "sheet", "sector", "role_group", "verb", "object", "canonical_key", "group_id",
            "merge_step", "dwa_id", "top1", "score", "margin", "dwa", "iwa_id", "iwa", "gwa_id", "gwa",
            "occupation_consistent"]
    tasks[keep].to_csv(OUT / "tasks.csv", index=False)
    pd.Series(M["verbs"]["top20"]).rename_axis("verb").rename("tasks").to_csv(OUT / "verbs_top20.csv")

    # review workbooks (gitignored; task text and quotes for reviewers)
    rng = random.Random(SEED)
    dname = onet["dwas"].set_index("dwa_id").dwa
    pick = sorted(rng.sample(range(len(tasks)), 40))
    rv = pd.DataFrame([{"row": i + 1, "task_id": tasks.task_id[k], "task": tasks.task[k], "evidence": tasks.evidence[k],
                        **{f"dwa{j + 1}": dname[tasks.top10_ids[k][j]] for j in range(3)},
                        **{f"dwa{j + 1}_score": tasks.top10_scores[k][j] for j in range(3)},
                        "assigned": "unmatched" if tasks.dwa_id[k] == O.UNMATCHED else "dwa1",
                        "human verdict": "", "better_choice": "", "reason": ""} for i, k in enumerate(pick)])
    tk = tasks.set_index("task_id")
    mev = ments.set_index("statement_id").evidence
    ex_i = sorted(rng.sample(list(ex.index), min(20, len(ex))))
    po = links[links.link_type == TS.POSTING]
    po_i = sorted(rng.sample(list(po.index), min(20, len(po))))
    sk = pd.DataFrame([{"row": i + 1, "task_id": links.task_id[k], "task": tk.task[links.task_id[k]],
                        "task evidence": tk.evidence[links.task_id[k]], "skill": links.skill_name[k],
                        "skill evidence": mev[links.statement_id[k]], "link_type": links.link_type[k],
                        "human verdict": "", "reason": ""} for i, k in enumerate(ex_i + po_i)])
    for df, name in ((rv, "onet_review.xlsx"), (sk, "task_skill_review.xlsx")):
        hits = sum(bool(CONTACT.search(str(v))) for v in df.astype(str).values.ravel())
        if hits:
            sys.exit(f"STOP: {name} has {hits} cells that look like an e-mail or phone number")
        write_xlsx(df, OUT / name, name.split(".")[0])
        shutil.copy2(OUT / name, DOWNLOADS / name)
    M["review"] = {"onet_review_rows": len(rv), "task_skill_review_rows": len(sk), "task_skill_review_explicit": len(ex_i),
                   "task_skill_review_posting": len(po_i), "contact_like_cells": 0, "seed": SEED}

    # end to end: 5 tasks, >= 1 per sector, matched and with >= 1 explicit link
    ok = tasks[matched & tasks.task_id.isin(ex.task_id)]
    chosen = [rng.choice(sorted(ok.task_id[ok.sector == s])) for s in sorted(ok.sector.unique())]
    rest = sorted(set(ok.task_id) - set(chosen))
    chosen += rng.sample(rest, 5 - len(chosen))
    e2e = []
    for t in chosen:
        r = tk.loc[t]
        sks = ex[ex.task_id == t]
        e2e.append({"task_id": t, "sector": r.sector, "canonical_key": r.canonical_key, "group_id": r.group_id,
                    "dwa": f"{r.dwa_id} {r.dwa}", "iwa": f"{r.iwa_id} {r.iwa}", "gwa": f"{r.gwa_id} {r.gwa}",
                    "score": r.score, "skills": "; ".join(f"{a} [{b}] ESCO={c or '-'}" for a, b, c in
                                                          zip(sks.skill_name, sks.skill_id, sks.esco_id))})
    pd.DataFrame(e2e).to_csv(OUT / "end_to_end.csv", index=False)

    M["inputs"] = {"gold": {"path": str(GOLD.relative_to(ROOT).as_posix()), "sha256": sha(GOLD)},
                   "postings": str(CLI.MAIN_POSTINGS), "skill_pipeline_read_only": {k: {"path": str(v), "sha256": sha(v)}
                                                                                   for k, v in SKILL_INPUTS.items()},
                   "role_onet_map": {"path": "config/role_onet_map.csv", "sha256": sha(ROLE_MAP)},
                   "onet": json.loads(ONET_MANIFEST.read_text()), "models": {k: {"id": a, "revision": b} for k, (a, b) in MODELS.items()},
                   "thresholds": {"dedup_object_cosine": D.OBJECT_COSINE, "onet_min_score": O.MIN_SCORE,
                                  "onet_min_margin": O.MIN_MARGIN, "onet_top_k": O.TOP_K, "min_support": TS.MIN_SUPPORT,
                                  "stable_share": TS.STABLE_SHARE, "seed": SEED}}
    (OUT / "metrics.json").write_text(json.dumps(M, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in M.items() if k != "inputs"}, indent=1, default=str))


if __name__ == "__main__":
    main()
