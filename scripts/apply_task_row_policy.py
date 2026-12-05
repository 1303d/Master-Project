"""Apply config/task_row_policy_v1.yaml to the full v3.1 run (2026-12-05). Free, local, no API.

  python scripts/apply_task_row_policy.py

Input: the full run's task_statements.csv (open postings only; E14-E25 are sealed and never read here).
Outputs (gitignored, contain task text): data/processed/tasks_v1/task_rows_policy.csv, review_queue.csv (blocked rows
with their flags), auto_fix_sample_30.csv (+ a copy in Downloads).
Committed: reports/task_taxonomy/tasks_v1/row_policy_metrics.json (numbers only).
"""
from __future__ import annotations

import json, shutil, sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import extract_full_v3_1 as F  # noqa: E402
import task_quarantine as Q  # noqa: E402
import task_row_policy as P  # noqa: E402

DATA = ROOT / "data/processed/tasks_v1"
REPORT = ROOT / "reports/task_taxonomy/tasks_v1"
SAMPLE_SEED = 20261205
DOWNLOADS = Path.home() / "Downloads"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src = F.runner(1).run_dir / "task_statements.csv"
    ts = pd.read_csv(src, dtype=str, keep_default_na=False)
    if ts.posting_id.isin(F.held_ids()).any():
        sys.exit("STOP: held-out E14-E25 rows found in the open task file")
    pol = P.load()
    unk = P.unknown_flags(ts, pol)
    if unk:
        sys.exit(f"STOP: flags not in the policy: {unk}")
    out = P.apply(ts, pol)
    p = F.postings()
    out["sector"] = out.posting_id.map(dict(zip(p.posting_id, p.sector)))
    DATA.mkdir(parents=True, exist_ok=True)
    out.to_csv(DATA / "task_rows_policy.csv", index=False)
    cols = ["task_statement_id", "posting_id", "sector", "status", "task", "evidence_text", "section",
            "responsibility_model", "blocking_flags", "flags"]
    out[~out.usable][cols].to_csv(DATA / "review_queue.csv", index=False)
    fixed = out[out.responsibility_changed]
    smp = fixed.sample(n=min(30, len(fixed)), random_state=SAMPLE_SEED)[
        ["task_statement_id", "task", "evidence_text", "responsibility_model", "responsibility", "auto_fix_flags"]]
    smp = smp.rename(columns={"responsibility_model": "model_label", "responsibility": "code_label"})
    smp.to_csv(DATA / "auto_fix_sample_30.csv", index=False)
    shutil.copy2(DATA / "auto_fix_sample_30.csv", DOWNLOADS / "auto_fix_sample_30.csv")
    by = out.groupby("sector")
    m = {"policy": pol["version"], "source": str(src.relative_to(ROOT)).replace("\\", "/"), "rows": len(out),
         "categories": out.policy_category.value_counts().to_dict(),
         "usable": int(out.usable.sum()), "blocked": int((~out.usable).sum()),
         "per_sector": {s: {"rows": len(g), "usable": int(g.usable.sum()), "blocked": int((~g.usable).sum()),
                            "usable_share": round(float(g.usable.mean()), 4)} for s, g in by},
         "auto_fixed_rows": int((out.policy_category == "auto_fixed").sum()),
         "auto_fix_changed_label": int(out.responsibility_changed.sum()),
         "auto_fix_changes": (fixed.responsibility_model + "->" + fixed.responsibility).value_counts().to_dict(),
         "blocked_by_reason": pd.Series([f for x in out.blocking_flags for f in x.split(";") if f] +
                                        list(out.status[out.status.str.startswith("rejected_")]),
                                        dtype=str).value_counts().to_dict(),
         "postings_with_no_usable_row": int(out.groupby("posting_id").usable.sum().eq(0).sum()),
         "auto_fix_sample": {"n": len(smp), "seed": SAMPLE_SEED, "from": "rows whose label the auto-fix changed",
                             "ids": smp.task_statement_id.tolist()}}
    REPORT.mkdir(parents=True, exist_ok=True)
    (REPORT / "row_policy_metrics.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in m.items() if k != "auto_fix_sample"}, indent=1))


if __name__ == "__main__":
    main()
