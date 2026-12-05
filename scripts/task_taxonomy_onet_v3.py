"""O*NET mapping v3 on the 148 E01-E13 gold tasks (2026-12-04). Offline: local models, no API. Last round before freezing.

  python scripts/task_taxonomy_onet_v3.py run      # occupation sets -> config/role_onet_map_v2.csv; variants; outputs
  python scripts/task_taxonomy_onet_v3.py freeze   # writes the manifest once (never overwritten)
  python scripts/task_taxonomy_onet_v3.py verify   # fails if a frozen hash or value differs

Rules: src/task_taxonomy/occupation_sets.py and src/task_taxonomy/onet_v3.py (fixed before the run).
Outputs: reports/task_taxonomy/2026-12-04-onet-v3/ (committed: IDs, SOC codes, O*NET names, counts only) and
onet_review_final.xlsx (gitignored; task text + quotes; copied to Downloads). Earlier outputs are kept.
"""
from __future__ import annotations

import datetime as dt
import json, shutil, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import score_tasks_v3 as CLI  # noqa: E402
import task_taxonomy_slice as S  # noqa: E402
from task_taxonomy import canonical as C, onet_map as O, onet_variants as OV, onet_v3 as V3  # noqa: E402
from task_taxonomy import occupation_sets as OS  # noqa: E402
from task_taxonomy.embed import MODELS, encoder  # noqa: E402

OUT = ROOT / "reports/task_taxonomy/2026-12-04-onet-v3"
V1_DIR = ROOT / "reports/task_taxonomy/2026-12-03-slice"
ROLE_MAP_V2 = ROOT / "config/role_onet_map_v2.csv"
MANIFEST = ROOT / "data/task_extraction/onet_mapping_v3_manifest.json"
FROZEN_FILES = ("src/task_taxonomy/onet_v3.py", "src/task_taxonomy/occupation_sets.py", "src/task_taxonomy/onet_map.py",
                "src/task_taxonomy/embed.py", "scripts/task_taxonomy_onet_v3.py", "config/role_onet_map_v2.csv")


def occupation_sets(onet: dict) -> pd.DataFrame:
    rd = lambda f: pd.read_csv(S.ONET / f, sep="\t", dtype=str, keep_default_na=False)  # noqa: E731
    occ = rd("Occupation Data.txt").rename(columns={"O*NET-SOC Code": "soc", "Title": "title"})
    jt = rd("Job Titles.txt").rename(columns={"O*NET-SOC Code": "soc", "Job Title": "title"})
    cand = OS.candidate_titles(occ, jt, set(onet["links"].soc))
    emb = encoder(OS.MODEL)
    tv = emb(cand.title)
    b = pd.read_csv(CLI.MAIN_POSTINGS, usecols=["posting_id", "sector", "role_group", "title"], dtype=str,
                    keep_default_na=False)
    uniq = sorted(set(b.title))
    pv = dict(zip(uniq, emb(uniq)))
    manual = pd.read_csv(S.ROLE_MAP, dtype=str)
    occ_name = occ.set_index("soc").title
    rows, ranks = [], []
    for g, d in b.groupby("role_group"):
        sim, socs = OS.soc_similarity(np.stack([pv[t] for t in d.title]), tv, list(cand.soc))
        r = OS.choose(sim, socs)
        ranks.append(r.head(15).assign(role_group=g, n_postings=len(d)))
        data = set(r.soc[r.selected])
        man = set(manual.soc[manual.role_group == g])
        info = r.set_index("soc").reindex(sorted(data | man | set(r.soc)))
        info = info.fillna({"rank": 9999, "top1_count": 0, "top1_share": 0.0})   # a manual SOC without DWA links
        for soc in sorted(data | man, key=lambda x: (int(info.loc[x, "rank"]), x)):
            rows.append({"sector": d.sector.iloc[0], "role_group": g, "soc": soc, "occupation": occ_name.get(soc, ""),
                         "source": "both" if soc in data and soc in man else ("data" if soc in data else "manual"),
                         "top1_count": int(info.loc[soc, "top1_count"]), "top1_share": round(float(info.loc[soc, "top1_share"]), 4),
                         "rank": int(info.loc[soc, "rank"]), "n_postings": len(d)})
    v2 = pd.DataFrame(rows)
    ROLE_MAP_V2.write_bytes(v2.to_csv(index=False, lineterminator="\n").encode("utf-8"))
    rk = pd.concat(ranks)
    rk["occupation"] = rk.soc.map(occ_name)
    rk[["role_group", "n_postings", "rank", "soc", "occupation", "top1_count", "top1_share", "mean_best_cosine",
        "selected"]].round(4).to_csv(OUT / "occupation_ranking.csv", index=False)
    return v2


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    texts, _ = CLI.postings_texts(CLI.MAIN_POSTINGS)
    tasks, _, _ = S.gold_tasks(texts)
    onet = O.load_onet(S.ONET)
    dwas, links = onet["dwas"], onet["links"]
    v2 = occupation_sets(onet)
    sets = {g: set(d.soc) for g, d in v2.groupby("role_group")}
    old = {g: set(d.soc) for g, d in pd.read_csv(S.ROLE_MAP).groupby("role_group")}
    rg = list(tasks.role_group)
    M = {"n_tasks": len(tasks), "n_dwas": len(dwas), "n_iwas": int(dwas.iwa_id.nunique()),
         "occupation_set_sizes": {g: len(s) for g, s in sorted(sets.items())}}

    sc = {m: OV.score_matrix(list(tasks.task), onet, encoder(m)) for m in ("bge", "minilm")}
    ens = (sc["bge"] + sc["minilm"]) / 2
    B = V3.bonus_matrix(rg, sets, links, list(dwas.dwa_id))
    hard, _ = OV.prior_mask(rg, old, links, list(dwas.dwa_id))
    M["dwas_with_bonus_per_role_group"] = {g: int((B[rg.index(g)] > 0).sum()) for g in sorted(set(rg))}
    R = V3.rank
    run = {  # variant -> (main, [drop-one-model results])
        "V1": (R(sc["bge"], dwas), [R(sc["minilm"], dwas)]),
        "V5": (R(ens, dwas, mask=hard), [R(sc["minilm"], dwas, mask=hard), R(sc["bge"], dwas, mask=hard)]),
        "V4": (R(ens, dwas), [R(sc["minilm"], dwas), R(sc["bge"], dwas)]),
        "V7": (R(ens + B, dwas), [R(sc["minilm"] + B, dwas), R(sc["bge"] + B, dwas)]),
        "V8": (R(ens + B, dwas, "mean3"), [R(sc["minilm"] + B, dwas, "mean3"), R(sc["bge"] + B, dwas, "mean3")]),
    }
    rows, per_task = [], {"task_id": tasks.task_id}
    for v, (r, swaps) in run.items():
        si, sd = V3.stability(r, swaps, "iwa"), V3.stability(r, swaps, "dwa")
        rows.append({"variant": v, "eligible": v in V3.ELIGIBLE, "iwa_raw": si["raw"], "iwa_expected": si["expected"],
                     "iwa_corrected": si["corrected"], "dwa_raw": sd["raw"], "dwa_expected": sd["expected"],
                     "dwa_corrected": sd["corrected"],
                     "each_swap_iwa_raw": ";".join(str(round(float(np.mean(r.iwa_id.to_numpy() == s.iwa_id.to_numpy())), 4))
                                                   for s in swaps),
                     "consistency_v2_sets": V3.consistency(r, rg, sets, links),
                     "score_median": round(float(r.score.median()), 4),
                     "share_top_iwa_differs_from_V7": round(float(np.mean(r.iwa_id.to_numpy() != run["V7"][0].iwa_id.to_numpy())), 4),
                     "distinct_iwas": int(r.iwa_id.nunique()), "distinct_dwas": int(r.dwa_id.nunique())})
        per_task[f"{v}_iwa"], per_task[f"{v}_dwa"] = r.iwa_id, r.dwa_id
    table = pd.DataFrame(rows)
    chosen = V3.select(table)
    table["chosen"] = table.variant == chosen
    table.to_csv(OUT / "variants.csv", index=False)
    print(table.to_string(index=False))
    best = run[chosen][0]
    per_task[f"{chosen}_top3_iwa"] = best.top3_iwa.map(";".join)
    per_task[f"{chosen}_top3_dwa"] = best.top3_dwa.map(";".join)
    pt = pd.DataFrame(per_task)
    pt.insert(1, "role_group", tasks.role_group)
    pt.to_csv(OUT / "variant_tasks.csv", index=False)

    # examples: review contracts + 9 more (same seed and draw as O*NET v2), V1 vs chosen
    dn, iwn = dwas.set_index("dwa_id").dwa, dwas.drop_duplicates("iwa_id").set_index("iwa_id").iwa
    can = pd.DataFrame([C.canonical(t, e) for t, e in zip(tasks.task, tasks.evidence)])
    rng = np.random.default_rng(S.SEED)
    rc = list(tasks.task_id[can.canonical_key.str.startswith("review|contract")])
    ex_ids = rc + list(rng.choice(sorted(set(tasks.task_id) - set(rc)), 10 - len(rc), replace=False))
    k = {t: i for i, t in enumerate(tasks.task_id)}
    v1 = run["V1"][0]
    ex = pd.DataFrame([{"task_id": t, "canonical_key": can.canonical_key[k[t]], "V1_dwa": dn[v1.dwa_id[k[t]]],
                        "V1_iwa": iwn[v1.iwa_id[k[t]]], f"{chosen}_iwa": iwn[best.iwa_id[k[t]]],
                        f"{chosen}_dwa": dn[best.dwa_id[k[t]]],
                        f"{chosen}_top3_iwa": " | ".join(iwn[i] for i in best.top3_iwa[k[t]])} for t in ex_ids])
    ex.to_csv(OUT / "examples.csv", index=False)

    # review workbook: same 40 task IDs as onet_review.xlsx (v1)
    ids = list(pd.read_excel(V1_DIR / "onet_review.xlsx").task_id)
    rv = []
    for i, t in enumerate(ids):
        b = best.iloc[k[t]]
        row = {"row": i + 1, "task_id": t, "role_group": tasks.role_group[k[t]], "task": tasks.task[k[t]],
               "evidence": tasks.evidence[k[t]]}
        for j in range(3):
            row[f"iwa{j + 1}"] = iwn[b.top3_iwa[j]]
            row[f"iwa{j + 1}_score"] = b.top3_iwa_scores[j]
            row[f"dwa{j + 1} (best inside iwa{j + 1})"] = dn[b.top3_dwa[j]]
        rv.append({**row, "human verdict": "", "better_choice": "", "reason": ""})
    rv = pd.DataFrame(rv)
    hits = sum(bool(S.CONTACT.search(str(v))) for v in rv.astype(str).values.ravel())
    if hits:
        sys.exit(f"STOP: {hits} contact-like cells in onet_review_final.xlsx")
    S.write_xlsx(rv, OUT / "onet_review_final.xlsx", "onet_review_final")
    shutil.copy2(OUT / "onet_review_final.xlsx", S.DOWNLOADS / "onet_review_final.xlsx")

    M.update({"chosen": chosen, "rule": "highest chance-corrected IWA stability among V4, V7, V8; tie = the simpler",
              "review_rows": len(rv), "review_same_ids_as_v1": ids == list(rv.task_id),
              "review_contracts_task_ids": rc, "frozen_values": V3.frozen_values(),
              "models": {m: {"id": a, "revision": b} for m, (a, b) in MODELS.items() if m in ("bge", "minilm")},
              "inputs": {"role_onet_map": {"path": "config/role_onet_map.csv", "sha256": S.sha(S.ROLE_MAP)},
                         "role_onet_map_v2": {"path": "config/role_onet_map_v2.csv", "sha256": S.sha(ROLE_MAP_V2)},
                         "onet": json.loads(S.ONET_MANIFEST.read_text())}})
    (OUT / "metrics.json").write_text(json.dumps(M, indent=2, default=str), encoding="utf-8")
    print(json.dumps(M, indent=1, default=str))


def freeze(manifest: Path = MANIFEST, root: Path = ROOT) -> dict:
    if manifest.exists():
        sys.exit(f"STOP: {manifest} exists; a frozen manifest is never overwritten (new version = new file)")
    t = pd.read_csv(OUT / "variants.csv")
    ch = t[t.chosen].iloc[0]
    m = {"frozen": dt.date.today().isoformat(), "chosen_variant": ch.variant,
         "chosen_config": {"V4": "ensemble, IWA = max", "V7": "ensemble + soft prior, IWA = max",
                           "V8": "ensemble + soft prior, IWA = mean of top-3 DWAs, DWA = best inside the top IWA"}[ch.variant],
         "chosen_stability": {"iwa_raw": ch.iwa_raw, "iwa_corrected": ch.iwa_corrected, "dwa_raw": ch.dwa_raw,
                              "dwa_corrected": ch.dwa_corrected},
         "files_sha256": {f: S.sha(root / f) for f in FROZEN_FILES}, **V3.frozen_values(),
         "models": {m_: {"id": a, "revision": b} for m_, (a, b) in MODELS.items() if m_ in ("bge", "minilm")},
         "onet": json.loads(S.ONET_MANIFEST.read_text()), "libraries": CLI.library_versions()}
    manifest.write_bytes((json.dumps(m, indent=2, default=str) + "\n").encode("utf-8"))
    return m


def verify(manifest: Path = MANIFEST, root: Path = ROOT) -> list[str]:
    if not manifest.exists():
        return [f"no manifest {manifest}: O*NET mapping v3 is not frozen"]
    m = json.loads(manifest.read_text(encoding="utf-8"))
    bad = [f"{f}: sha256 differs from the manifest" for f, h in m["files_sha256"].items() if S.sha(root / f) != h]
    bad += [f"frozen value {k} differs" for k, v in V3.frozen_values().items() if m.get(k) != v]
    bad += [f"model {k} differs" for k, (a, b) in MODELS.items() if k in m["models"] and m["models"][k] != {"id": a, "revision": b}]
    return bad


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "run":
        run()
    elif cmd == "freeze":
        print(json.dumps(freeze(), indent=1, default=str))
    elif cmd == "verify":
        problems = verify()
        print("\n".join(problems) or "OK: O*NET mapping v3 matches its frozen manifest")
        sys.exit(1 if problems else 0)
    else:
        sys.exit(__doc__)
