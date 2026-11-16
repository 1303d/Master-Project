"""eval180: prompt differences that survive run-to-run noise (2 runs per prompt, same settings).

  python scripts/consistency.py --a1 <v8 run> --a2 <v8_repeat run> --b1 <v9 run> --b2 <v9_repeat run> \
                                --name-a v8 --name-b v9

Only postings that succeeded in all 4 runs. Items matched case-insensitively after trimming (as compare_runs.py).
Outputs (posting text -> data/eval/review/, gitignored):
  consistent_<A>_vs_<B>.xlsx   items found by one prompt in BOTH its runs and by the other prompt in NEITHER run;
                               same columns as the review sheet (context, possible_same, verdict dropdown, note)
  unstable_legal_sample.xlsx   40 random unstable Legal items (seed 42): found in only one of two identical runs
Summary without text -> reports/eval180/consistency_<A>_vs_<B>.md: consistent rows per sector, unstable items per
sector, Jaccard per sector for A vs A_repeat, B vs B_repeat, and A vs B (mean of the 4 cross-run pairs).
"""
import argparse
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

import compare_runs as C

ROOT = Path(__file__).resolve().parents[1]


def sets(items, pid):
    g = items[items.posting_id == pid]
    return {C.norm(s): r for s, r in zip(g.skill, g.itertuples())}


def jaccard(x, y, ids):
    both = sum(len(set(x[p]) & set(y[p])) for p in ids)
    union = sum(len(set(x[p]) | set(y[p])) for p in ids)
    return both / union if union else float("nan")


def write_sheet(rows, cols, path, verdict_col=None):
    wb = Workbook()
    ws = wb.active
    ws.title = "Review"
    ws.append(cols)
    for r in rows:
        ws.append([r.get(c, "") for c in cols])
    if verdict_col and len(rows):
        dv = DataValidation(type="list", formula1='"correct,wrong,unsure"', allow_blank=True)
        ws.add_data_validation(dv)
        L = "ABCDEFGHIJKLMN"[cols.index(verdict_col)]
        dv.add(f"{L}2:{L}{ws.max_row}")
    widths = {"sector": 9, "posting_id": 15, "title": 28, "item": 26, "type": 10, "evidence": 34, "context": 70,
              "found_in": 16, "possible_same": 24, "verdict": 10, "note": 25, "prompt": 8}
    for i, c in enumerate(cols):
        ws.column_dimensions["ABCDEFGHIJKLMN"[i]].width = widths.get(c, 14)
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def main():
    ap = argparse.ArgumentParser()
    for k in ("a1", "a2", "b1", "b2", "name_a", "name_b"):
        ap.add_argument("--" + k.replace("_", "-"), required=True)
    a = ap.parse_args()
    runs = {k: C.load_run(getattr(a, k)) for k in ("a1", "a2", "b1", "b2")}
    ids = set.intersection(*(ok for _, ok in runs.values()))
    posts = pd.read_csv(C.DEV, encoding="utf-8-sig")
    posts = posts[posts.posting_id.isin(ids)].sort_values(["sector", "posting_id"])
    info = posts.set_index("posting_id")
    S = {k: {p: sets(items, p) for p in posts.posting_id} for k, (items, _) in runs.items()}
    A, B = a.name_a, a.name_b
    cons, unstable = [], []
    for p in posts.posting_id:
        a1, a2, b1, b2 = (S[k][p] for k in ("a1", "a2", "b1", "b2"))
        for name, own1, own2, oth1, oth2 in ((A, a1, a2, b1, b2), (B, b1, b2, a1, a2)):
            other = set(oth1) | set(oth2)
            for it in sorted((set(own1) & set(own2)) - other):
                r = own1[it]
                cons.append(dict(sector=info.sector[p], posting_id=p, title=info.title[p], item=r.skill, type=r.type,
                                 evidence=r.evidence, context=C.context(info.description[p], r.evidence),
                                 found_in=f"{name} only (both runs)",
                                 possible_same="; ".join(o for o in sorted(other) if C.similar(it, o))))
            for it in sorted(set(own1) ^ set(own2)):
                r = (own1 if it in own1 else own2)[it]
                run = "run 1" if it in own1 else "repeat"
                unstable.append(dict(prompt=name, sector=info.sector[p], posting_id=p, title=info.title[p],
                                     item=r.skill, type=r.type, evidence=r.evidence,
                                     context=C.context(info.description[p], r.evidence), found_in=run,
                                     possible_same="; ".join(o for o in sorted((set(own2) if it in own1 else set(own1)))
                                                            if C.similar(it, o)), note=""))
    cons, unstable = pd.DataFrame(cons), pd.DataFrame(unstable)
    C.OUT_PRIVATE.mkdir(parents=True, exist_ok=True)
    cols = ["sector", "posting_id", "title", "item", "type", "evidence", "context", "found_in", "possible_same",
            "verdict", "note"]
    write_sheet(cons.to_dict("records"), cols, C.OUT_PRIVATE / f"consistent_{A}_vs_{B}.xlsx", verdict_col="verdict")
    legal = unstable[unstable.sector == "Legal"]
    sample = legal.sample(n=min(40, len(legal)), random_state=42).sort_values(["posting_id", "prompt", "item"])
    write_sheet(sample.to_dict("records"), ["prompt", "sector", "posting_id", "title", "item", "type", "evidence",
                                            "context", "found_in", "possible_same", "note"],
                C.OUT_PRIVATE / "unstable_legal_sample.xlsx")

    n_sec = posts.groupby("sector").size()
    by = lambda d, extra=None: d.groupby(["sector"] + ([extra] if extra else [])).size()
    t1 = by(cons, "found_in").unstack(fill_value=0).reindex(index=n_sec.index, fill_value=0).reindex(
        columns=[f"{A} only (both runs)", f"{B} only (both runs)"], fill_value=0)
    t1["rows"] = t1.sum(axis=1)
    t1.loc["All"] = t1.sum()
    t2 = by(unstable, "prompt").unstack(fill_value=0).reindex(index=n_sec.index, fill_value=0).reindex(
        columns=[A, B], fill_value=0)
    t2.loc["All"] = t2.sum()
    t2["postings"] = list(n_sec) + [len(posts)]
    for c in (A, B):
        t2[f"{c}/posting"] = (t2[c] / t2.postings).round(2)
    jr = []
    for sec in list(n_sec.index) + ["All"]:
        ps = list(posts.posting_id) if sec == "All" else list(posts[posts.sector == sec].posting_id)
        cross = [jaccard(S[x], S[y], ps) for x in ("a1", "a2") for y in ("b1", "b2")]
        jr.append({"sector": sec, f"{A} vs {A}_repeat": jaccard(S["a1"], S["a2"], ps),
                   f"{B} vs {B}_repeat": jaccard(S["b1"], S["b2"], ps), f"{A} vs {B} (mean of 4 cross pairs)":
                   sum(cross) / 4, "postings": len(ps)})
    jt = pd.DataFrame(jr).set_index("sector").round(3)
    md = [f"# Consistent differences and noise: {A} vs {B} (eval180 dev)", "",
          f"Runs: {', '.join(Path(getattr(a, k)).name for k in ('a1', 'a2', 'b1', 'b2'))}. Postings in all 4 runs: "
          f"{len(posts)}. Items matched case-insensitively after trimming.", "",
          "## Noise: Jaccard agreement per sector (micro: shared items / all items)", "", jt.to_markdown(), "",
          "## Consistent differences (one prompt in both runs, the other prompt in neither) — review sheet rows", "",
          t1.to_markdown(), "",
          "## Unstable items (found in only one of two identical runs of the same prompt)", "", t2.to_markdown(), "",
          f"Legal sample sheet: {len(sample)} of {len(legal)} unstable Legal items (seed 42)."]
    out = C.OUT_REPORT / f"consistency_{A}_vs_{B}.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
