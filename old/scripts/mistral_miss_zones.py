"""Where Mistral v8 misses gold labels on dev (gold v4 without model hints), with Haiku v8 and Qwen v8 for comparison.

    py scripts/mistral_miss_zones.py

Same zone/form tagger as scripts/miss_zones.py (heuristic; check samples before trusting small differences).
Misses = lenient misses (wording differences do not count). No API calls.
Writes reports/v8_dev_evaluation_2026-10-30/mistral_miss_zones.csv and mistral_miss_zones_summary.csv.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate import match, split  # noqa: E402
from miss_zones import locate, segments, tag  # noqa: E402
from v4_addendum import dev_gold, no_model_hints  # noqa: E402

OUT = ROOT / "reports" / "v8_dev_evaluation_2026-10-30"
G = ROOT / "data" / "gold"
RUNS = {"mistral": "mistral-large-4-0_v8", "haiku": "claude-haiku-5-5_v8", "qwen": "qwen_qwen3.8-27b_v8"}


def main():
    gold = no_model_hints(dev_gold(G / "gold_labels_v4_dev_proposed.csv"), pd.read_csv(G / "changes_v3_to_v4.csv"))[0]
    posts = pd.read_csv(G / "gold_postings_dev.csv", encoding="utf-8-sig").set_index("posting_id")
    pred = {m: pd.read_csv(ROOT / f"data/processed/statements_{r}.csv").groupby("posting_id").skill.apply(list).to_dict()
            for m, r in RUNS.items()}
    rows = []
    for g in gold.itertuples():
        labels = split(g.gold_skills)
        miss = {m: list(match(labels, pred[m].get(g.posting_id, []), True)[1]) for m in pred}
        segs = segments(posts.loc[g.posting_id, "description"])
        for x in labels:
            if not any(x in miss[m] for m in miss):
                continue
            seg, head, found = locate(x, segs)
            zone, form = tag(x, seg, head)
            rows.append({"n": g.n, "label": x, **{f"{m}_missed": x in miss[m] for m in miss},
                         "zone": zone, "form": form, "segment": (seg or "")[:220]})
    d = pd.DataFrame(rows)
    d.to_csv(OUT / "mistral_miss_zones.csv", index=False)
    summ = []
    for m in RUNS:
        x = d[d[f"{m}_missed"]]
        for z, n in x.zone.value_counts().items():
            summ.append({"model": m, "misses": len(x), "zone": z, "count": n, "share": round(n / len(x), 3)})
        for f, n in x.form.value_counts().items():
            summ.append({"model": m, "misses": len(x), "zone": f"form={f}", "count": n, "share": round(n / len(x), 3)})
    s = pd.DataFrame(summ)
    s.to_csv(OUT / "mistral_miss_zones_summary.csv", index=False)
    print(s.pivot_table(index="zone", columns="model", values="share", fill_value=0).to_string())
    print({m: int(d[f"{m}_missed"].sum()) for m in RUNS})


if __name__ == "__main__":
    main()
