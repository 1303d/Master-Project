"""eval180 step 4: model comparison on prompt v9 (Haiku / Opus vs Sonnet), after the batch runs are collected.

  python scripts/model_compare.py

Uses the run folders in data/eval/runs/ (v9_<model>_* and v9_repeat1_<model>_*). Writes:
  reports/eval180/model_compare_v9.md      cost per posting (spend ledger), noise per sector (Jaccard with its own
                                           repeat, on the 30 noise postings for every model), no posting text
  data/eval/review/review_<M>_vs_sonnet_BLIND.xlsx + _KEY.csv  (gitignored)
     consistent differences: an item one model found in all its runs of that posting (2 runs on the 30 noise
     postings, else 1) and the other model found in none of its runs; near-matches (possible_same) left out.
     15 rows per side per sector (seed 42), shuffled (seed 7), row_id R001...; the key holds found_in, type, runs.
Violations and Jaccard vs Sonnet per sector: scripts/compare_runs.py (run separately, --no-sheet).
"""
from pathlib import Path

import pandas as pd

import compare_runs as C
from consistency import write_sheet

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "eval" / "runs"
MODELS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}
PER_SIDE, SEED_SAMPLE, SEED_SHUFFLE = 15, 42, 7


def run_dir(label, model):
    return next(RUNS.glob(f"{label}_{model}_*"))


def sets(items, ids):
    return {p: {C.norm(s): r for s, r in zip(g.skill, g.itertuples())}
            for p, g in items[items.posting_id.isin(ids)].groupby("posting_id")} | {
        p: {} for p in ids if p not in set(items.posting_id)}


def main():
    posts = pd.read_csv(C.DEV, encoding="utf-8-sig")
    info = posts.set_index("posting_id")
    R = {}  # name -> list of {posting_id: {item: row}} per run (run 1, repeat)
    for n, m in MODELS.items():
        r1, ok1 = C.load_run(run_dir("v9", m))
        r2, ok2 = C.load_run(run_dir("v9_repeat1", m))
        R[n] = [sets(r1, ok1), sets(r2, ok2)]
    noise_ids = set(R["haiku"][1]) & set(R["opus"][1]) & set(R["sonnet"][1])

    # ---- cost per posting (ledger) ----
    led = pd.read_csv(C.E / "spend_ledger.csv")
    led = led[led.posting_id.str.startswith("li_") & led.run_id.str.startswith("v9")]
    cost = led.groupby(["model", "run_id"]).agg(postings=("posting_id", "nunique"), usd=("usd", "sum"),
                                                 out_tokens=("output_tokens", "mean")).reset_index()
    cost["usd/posting"] = (cost.usd / cost.postings).round(5)
    cost["usd per 1,000 postings"] = (cost["usd/posting"] * 1000).round(2)

    # ---- noise: Jaccard with own repeat, same noise postings for every model ----
    nr = []
    for sec in sorted(posts.sector.unique()) + ["All"]:
        ids = [p for p in noise_ids if sec == "All" or info.sector[p] == sec]
        row = {"sector": sec, "postings": len(ids)}
        for n in MODELS:
            a, b = R[n]
            both = sum(len(set(a[p]) & set(b[p])) for p in ids)
            union = sum(len(set(a[p]) | set(b[p])) for p in ids)
            row[f"{n} vs {n}_repeat"] = round(both / union, 3) if union else None
        nr.append(row)
    noise = pd.DataFrame(nr).set_index("sector")

    # ---- blinded consistent-difference sheets ----
    counts = {}
    for n in ("haiku", "opus"):
        rows = []
        for p in posts.posting_id:
            for own, oth in ((n, "sonnet"), ("sonnet", n)):
                runs_own = [r[p] for r in R[own] if p in r]
                runs_oth = [r[p] for r in R[oth] if p in r]
                if not runs_own or not runs_oth:
                    continue
                other = set().union(*runs_oth)
                for it in sorted(set.intersection(*(set(r) for r in runs_own)) - other):
                    if any(C.similar(it, o) for o in other):
                        continue  # near-match: same item in other words, not reviewed
                    r = runs_own[0][it]
                    rows.append(dict(sector=info.sector[p], posting_id=p, title=info.title[p], item=r.skill,
                                     type=r.type, evidence=r.evidence,
                                     context=C.context(info.description[p], r.evidence), possible_same="",
                                     found_in=f"{own} only", runs=len(runs_own)))
        d = pd.DataFrame(rows)
        counts[n] = d.groupby(["sector", "found_in"]).size().unstack(fill_value=0)
        s = pd.concat(g.sample(n=min(PER_SIDE, len(g)), random_state=SEED_SAMPLE)
                      for _, g in d.groupby(["sector", "found_in"]))
        s = s.sample(frac=1, random_state=SEED_SHUFFLE).reset_index(drop=True)
        s["row_id"] = [f"R{i:03d}" for i in range(1, len(s) + 1)]
        s["verdict"], s["note"] = "", ""
        stem = f"review_{n}_vs_sonnet"
        cols = ["row_id", "sector", "posting_id", "title", "item", "evidence", "context", "possible_same", "verdict",
                "note"]
        write_sheet(s.to_dict("records"), cols, C.OUT_PRIVATE / f"{stem}_BLIND.xlsx", verdict_col="verdict")
        s[["row_id", "found_in", "type", "runs"]].to_csv(C.OUT_PRIVATE / f"{stem}_KEY.csv", index=False)
        counts[n]["sampled"] = len(s)

    md = ["# Model comparison, prompt v9 (eval180 dev)", "",
          "## Cost per posting (Batch API, from the spend ledger)", "", cost.to_markdown(index=False), "",
          f"## Noise: Jaccard with its own repeat ({len(noise_ids)} noise postings, 10 per sector, seed 3)", "",
          "Sonnet's repeat covers all 150 postings; only the same noise postings are used here.", "",
          noise.to_markdown(), "",
          "## Consistent-difference rows available for the blinded sheets (near-matches excluded)", ""]
    for n, t in counts.items():
        md += [f"**{n} vs sonnet** (sampled {int(t['sampled'].iloc[0])} rows)", "",
               t.drop(columns="sampled").to_markdown(), ""]
    out = C.OUT_REPORT / "model_compare_v9.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
