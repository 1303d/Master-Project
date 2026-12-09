"""Score the labelled task group -> skill sheet (plan: reports/integration/map_eval_plan.md, section 2). Free, local.

  python scripts/score_map_labels.py      # after EVERY row of reports/integration/map_label_sheet.csv has 1 or 0
  -> reports/integration/map_label_scores.json

Bars (fixed before labelling): role-level precision >= 0.80; cross-role precision reported, no bar; decoy "relevant"
rate <= 0.20. Above 0.20 the labels are too lenient to trust and the precision verdict is void.
Top-3 rule (plan section 2b, added 2026-12-06 before labelling): if the precision of real links at ranks 4-5 (both
link types) is below 0.70, the next release shows only the top 3 skills per task group.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/integration"
ROLE_BAR, DECOY_MAX = 0.80, 0.20
TOP3_BAR = 0.70                     # precision at ranks 4-5 below this -> next release shows the top 3 only


def read_sheet(p: Path) -> pd.DataFrame:
    for enc in ("utf-8-sig", "cp1252"):                     # Excel may re-save in the Windows code page
        try:
            return pd.read_csv(p, dtype=str, keep_default_na=False, encoding=enc)
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"STOP: cannot read {p}")


def prec(x: pd.DataFrame) -> dict:
    return {"n": int(len(x)), "relevant": int(x.y.sum()), "precision": round(float(x.y.mean()), 4) if len(x) else None}


def score(sheet: Path, key: Path) -> dict:
    s, k = read_sheet(sheet), pd.read_csv(key, dtype=str, keep_default_na=False)
    if set(s.row_id) != set(k.row_id):
        raise SystemExit("STOP: the sheet's row_ids differ from the key (rows added, removed or renamed)")
    lab = s.label.str.strip()
    bad = s.row_id[~lab.isin(["0", "1"])].tolist()
    if bad:
        raise SystemExit(f"STOP: {len(bad)} rows without a 1/0 label (first: {bad[:5]}); score only a complete sheet")
    d = k.merge(s.assign(y=lab.astype(int))[["row_id", "y"]], on="row_id")
    real, dec = d[d.kind == "real"], d[d.kind == "decoy"]
    role, cross = real[real.link_scope == "role"], real[real.link_scope == "all_roles"]
    decoy_rate = round(float(dec.y.mean()), 4)
    trusted = decoy_rate <= DECOY_MAX
    rp = prec(role)["precision"]
    r45 = prec(real[real["rank"].isin(["4", "5"])])
    return {
        "plan": "reports/integration/map_eval_plan.md", "rows": len(d), "real": len(real), "decoys": len(dec),
        "precision_real_overall": prec(real),
        "precision_by_link_type": {"role_level": prec(role), "cross_role": prec(cross)},
        "precision_by_rank": {r: prec(x) for r, x in real.groupby("rank")},
        "precision_by_rank_and_type": {f"{t} rank {r}": prec(x) for (t, r), x in real.groupby(["link_scope", "rank"])},
        "decoy_relevant_rate": decoy_rate, "decoy_max": DECOY_MAX, "labels_trusted": trusted,
        "role_level_bar": ROLE_BAR,
        "role_level_verdict": ("void: labels too lenient (decoy rate above 0.20)" if not trusted
                               else "pass" if rp >= ROLE_BAR else "fail"),
        "cross_role": "reported only, no bar",
        "precision_ranks_4_5": r45, "top3_rule_bar": TOP3_BAR,
        "top3_rule": ("void: labels too lenient (decoy rate above 0.20)" if not trusted
                      else "next release shows only the top 3 skills per task group" if r45["precision"] < TOP3_BAR
                      else "keep the top 5")}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--sheet", type=Path, default=OUT / "map_label_sheet.csv")
    a.add_argument("--key", type=Path, default=OUT / "map_label_key.csv")
    a.add_argument("--out", type=Path, default=OUT / "map_label_scores.json")
    x = a.parse_args()
    M = score(x.sheet, x.key)
    x.out.write_text(json.dumps(M, indent=1), encoding="utf-8")
    print(json.dumps(M, indent=1))


if __name__ == "__main__":
    main()
