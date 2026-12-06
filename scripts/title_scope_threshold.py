"""Proposal only (no matching change): a fixed "not covered" threshold for POST /roles/match, chosen on existing data,
never on tests/e2e/hard_cases.yaml. Free, local (bge-small, offline).

Rule (fixed before computing, 2026-12-06):
- Score of a title = its best raw cosine to a serving title vector (the vectors /roles/match already uses).
- In-scope dev titles: the 1,275 serving titles, each scored leave-one-out (its own vector excluded).
- Out-of-scope dev titles: 1,000 distinct corpus titles (Kaggle postings, data/interim) whose LinkedIn job functions are
  all in OUT_FUNCS (none of IT, engineering, legal, analyst, research, science, QA, consulting, project/product
  management, strategy, general business, admin, management, other), minus any serving title; seed 20261206.
- tau = the 5th percentile of the in-scope scores (keeps 95% of in-scope titles covered). Reported: the share of
  out-of-scope dev titles below tau (caught as "not covered").
Output: reports/integration/title_scope_threshold.json (numbers only).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
import data_paths as DP  # noqa: E402
from app.main import embed, repo  # noqa: E402

OUT_FUNCS = {"HCPR", "SALE", "MNFC", "PROD", "EDU", "ART", "DSGN", "ADVR", "MRKT", "PR", "WRT", "ACCT", "FIN", "HR",
             "CUST", "DIST", "PRCH", "SUPL", "TRNG", "BD"}
SEED, N_OUT, KEEP_IN = 20261206, 1000, 0.95


def main():
    r = repo()
    keys, V = r.vectors("title")
    sims = V @ V.T
    np.fill_diagonal(sims, -np.inf)
    s_in = sims.max(axis=1)

    root = Path(DP.DATA_ROOT)
    p = pd.read_parquet(root / "data/interim/postings_clean.parquet", columns=["job_id", "title", "is_usable"])
    f = pd.read_csv(root / "data/raw/linkedin/jobs/job_skills.csv")
    funcs = f.groupby("job_id").skill_abr.apply(set)
    out_ids = set(funcs[funcs.apply(lambda s: s <= OUT_FUNCS)].index)
    t = p[p.is_usable & p.job_id.isin(out_ids)].title.dropna().str.strip().str.lower()
    t = pd.Series(sorted(set(t) - set(keys)))
    t = t.sample(n=min(N_OUT, len(t)), random_state=SEED)
    s_out = np.array([float((V @ embed(x)).max()) for x in t])

    tau = float(np.quantile(s_in, 1 - KEEP_IN))
    res = {"rule": f"tau = {1 - KEEP_IN:.2f} quantile of in-scope leave-one-out best cosine",
           "n_in": int(len(s_in)), "n_out": int(len(s_out)), "tau": round(tau, 4),
           "in_scope_covered": round(float((s_in >= tau).mean()), 4),
           "out_of_scope_caught": round(float((s_out < tau).mean()), 4),
           "in_quantiles": {q: round(float(np.quantile(s_in, q)), 4) for q in (0.01, 0.05, 0.1, 0.5)},
           "out_quantiles": {q: round(float(np.quantile(s_out, q)), 4) for q in (0.5, 0.9, 0.95, 0.99)}}
    (ROOT / "reports/integration/title_scope_threshold.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
