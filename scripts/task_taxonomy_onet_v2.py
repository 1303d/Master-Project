"""O*NET mapping v2 variants on the 148 E01-E13 gold tasks (2026-12-04). Offline: local models, no API.

  python scripts/task_taxonomy_onet_v2.py

Variants and the selection rule: src/task_taxonomy/onet_variants.py (fixed before the run). Also re-runs the canonical
form with the v2 fixes (e.g./i.e. cut, frame verbs). v1 outputs (reports/task_taxonomy/2026-12-03-slice/) are kept.
Outputs: reports/task_taxonomy/2026-12-04-onet-v2/ (committed: IDs, canonical keys, O*NET names only) and
onet_review_v2.xlsx (gitignored; task text + quotes; copied to Downloads).
"""
from __future__ import annotations

import json, shutil, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import score_tasks_v3 as CLI  # noqa: E402
import task_taxonomy_slice as S  # noqa: E402
from task_taxonomy import canonical as C, onet_map as O, onet_variants as OV  # noqa: E402
from task_taxonomy.embed import MODELS, encoder  # noqa: E402

OUT = ROOT / "reports/task_taxonomy/2026-12-04-onet-v2"
V1_DIR = ROOT / "reports/task_taxonomy/2026-12-03-slice"


def q(x):
    """Quartiles of the margins that exist (NaN = no runner-up) and how many exist."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    return [round(float(v), 4) for v in np.quantile(x, [0, .25, .5, .75, 1])] + [f"n={len(x)}"] if len(x) else []


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    texts, _ = CLI.postings_texts(CLI.MAIN_POSTINGS)
    tasks, _, _ = S.gold_tasks(texts)
    M = {"n_tasks": len(tasks)}

    # canonical v2 (fixes) vs v1 keys
    can = pd.DataFrame([C.canonical(t, e) for t, e in zip(tasks.task, tasks.evidence)])
    v1keys = pd.read_csv(V1_DIR / "tasks.csv", keep_default_na=False).set_index("task_id").canonical_key
    cdf = pd.DataFrame({"task_id": tasks.task_id, "canonical_key_v1": tasks.task_id.map(v1keys),
                        "canonical_key_v2": can.canonical_key, "canonical_status": can.canonical_status})
    changed = cdf[cdf.canonical_key_v1 != cdf.canonical_key_v2]
    cdf.to_csv(OUT / "canonical_v2.csv", index=False)
    M["canonical_v2"] = {"status": can.canonical_status.value_counts().to_dict(), "keys_changed": len(changed),
                         "distinct_keys_v1": int(cdf.canonical_key_v1.nunique()),
                         "distinct_keys_v2": int(cdf.canonical_key_v2.nunique()),
                         "changed": dict(zip(changed.canonical_key_v1 + " -> " + changed.canonical_key_v2, changed.task_id))}

    # scores per model
    onet = O.load_onet(S.ONET)
    dwas, links = onet["dwas"], onet["links"]
    sc = {m: OV.score_matrix(list(tasks.task), onet, encoder(m)) for m in ("bge", "minilm", "bge_base")}
    ens = (sc["bge"] + sc["minilm"]) / 2
    rm = pd.read_csv(S.ROLE_MAP)
    socs = {g: set(d.soc) for g, d in rm.groupby("role_group")}
    rg = list(tasks.role_group)
    mask, fallback = OV.prior_mask(rg, socs, links, list(dwas.dwa_id))
    M["prior"] = {"role_groups_fallback_to_all_dwas": fallback,
                  "allowed_dwas_per_role_group": {g: int(mask[rg.index(g)].sum()) for g in sorted(set(rg))}}

    run = {  # variant -> (main result, [swapped results])
        "V1": (OV.v1(sc["bge"], dwas), [OV.v1(sc["minilm"], dwas)]),
        "V2": (OV.iwa_first(sc["bge"], dwas), [OV.iwa_first(sc["minilm"], dwas)]),
        "V3": (OV.iwa_first(sc["bge"], dwas, mask), [OV.iwa_first(sc["minilm"], dwas, mask)]),
        "V4": (OV.iwa_first(ens, dwas), [OV.iwa_first(sc["minilm"], dwas), OV.iwa_first(sc["bge"], dwas)]),
        "V5": (OV.iwa_first(ens, dwas, mask), [OV.iwa_first(sc["minilm"], dwas, mask), OV.iwa_first(sc["bge"], dwas, mask)]),
        "V6": (OV.iwa_first(sc["bge_base"], dwas), [OV.iwa_first(sc["minilm"], dwas)]),
    }
    rows, per_task = [], {"task_id": tasks.task_id}
    for v, (r, swaps) in run.items():
        st_iwa = min(OV.agreement(r.iwa_id, s.iwa_id) for s in swaps)
        st_dwa = min(OV.agreement(r.dwa_id, s.dwa_id) for s in swaps)
        rows.append({"variant": v, "coverage_iwa": round(float(r.assigned.mean()), 4),
                     "coverage_dwa": round(float(r.assigned.mean()), 4),
                     "iwa_stability": st_iwa, "dwa_stability": st_dwa,
                     "stability_each_swap_iwa": ";".join(str(OV.agreement(r.iwa_id, s.iwa_id)) for s in swaps),
                     "consistency": OV.consistency(r, rg, socs, links),
                     "score_median": round(float(r.score.median()), 4),
                     "iwa_margin_q": q(r.iwa_margin) if "iwa_margin" in r else q(r.dwa_margin),
                     "dwa_margin_q": q(r.dwa_margin), "distinct_iwas": int(r.iwa_id.nunique()),
                     "distinct_dwas": int(r.dwa_id.nunique())})
        per_task[f"{v}_iwa"], per_task[f"{v}_dwa"] = r.iwa_id, r.dwa_id
    table = pd.DataFrame(rows)
    chosen = OV.select(table)
    table["chosen"] = table.variant == chosen
    table.to_csv(OUT / "variants.csv", index=False)
    print(table.to_string(index=False))
    best = run[chosen][0]
    per_task[f"{chosen}_top3_iwa"] = best.top3_iwa.map(";".join)
    pt = pd.DataFrame(per_task)
    pt.insert(1, "canonical_key_v2", cdf.canonical_key_v2)
    pt.insert(2, "sector", tasks.sector)
    pt.to_csv(OUT / "variant_tasks.csv", index=False)

    # thin-slice V1 consistency (with margin rule) for reference
    v1old = pd.read_csv(V1_DIR / "tasks.csv", keep_default_na=False)
    oc = v1old.occupation_consistent[v1old.dwa_id != "unmatched"]
    M["v1_thin_slice_consistency"] = {"consistent": int((oc == "True").sum()), "matched": int(len(oc))}

    # examples: review contracts + 9 more (seeded), V1 vs chosen
    dn, iwn = dwas.set_index("dwa_id").dwa, dwas.drop_duplicates("iwa_id").set_index("iwa_id").iwa
    rng = np.random.default_rng(S.SEED)
    rc = list(tasks.task_id[can.canonical_key.str.startswith("review|contract")])
    others = sorted(set(tasks.task_id) - set(rc))
    ex_ids = rc + list(rng.choice(others, 10 - len(rc), replace=False))
    k = {t: i for i, t in enumerate(tasks.task_id)}
    ex = pd.DataFrame([{"task_id": t, "canonical_key": cdf.canonical_key_v2[k[t]],
                        "V1_dwa": dn[run["V1"][0].dwa_id[k[t]]], "V1_iwa": iwn[run["V1"][0].iwa_id[k[t]]],
                        f"{chosen}_iwa": iwn[best.iwa_id[k[t]]], f"{chosen}_dwa": dn[best.dwa_id[k[t]]],
                        f"{chosen}_top3_iwa": " | ".join(iwn[i] for i in best.top3_iwa[k[t]])} for t in ex_ids])
    ex.to_csv(OUT / "examples.csv", index=False)
    M["review_contracts_task_ids"] = rc

    # review workbook: same 40 task IDs as v1
    ids = list(pd.read_excel(V1_DIR / "onet_review.xlsx").task_id)
    rv = pd.DataFrame([{"row": i + 1, "task_id": t, "task": tasks.task[k[t]], "evidence": tasks.evidence[k[t]],
                        **{f"iwa{j + 1}": iwn[best.top3_iwa[k[t]][j]] for j in range(3)},
                        **({f"iwa{j + 1}_score": best.top3_iwa_scores[k[t]][j] for j in range(3)}
                           if "top3_iwa_scores" in best else {}),
                        "dwa (inside iwa1)": dn[best.dwa_id[k[t]]], "human verdict": "", "better_choice": "", "reason": ""}
                       for i, t in enumerate(ids)])
    hits = sum(bool(S.CONTACT.search(str(v))) for v in rv.astype(str).values.ravel())
    if hits:
        sys.exit(f"STOP: {hits} contact-like cells in onet_review_v2.xlsx")
    S.write_xlsx(rv, OUT / "onet_review_v2.xlsx", "onet_review_v2")
    shutil.copy2(OUT / "onet_review_v2.xlsx", S.DOWNLOADS / "onet_review_v2.xlsx")
    M.update({"chosen": chosen, "review_rows": len(rv), "review_same_ids_as_v1": ids == list(rv.task_id),
              "models": {m: {"id": a, "revision": b} for m, (a, b) in MODELS.items()}})
    (OUT / "metrics.json").write_text(json.dumps(M, indent=2, default=str), encoding="utf-8")
    print(json.dumps(M, indent=1, default=str))


if __name__ == "__main__":
    main()
