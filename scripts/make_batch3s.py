"""Sprint 5 production batch: 2,000 postings from the 3-sector pool (AI/Data, IT, Legal).

  python scripts/make_batch3s.py

Pool = same filters and sector classifier as the eval set (scripts/sample_gold_3sectors.py: 800-8,000 chars, mostly
English, duplicate texts dropped), minus every eval180 posting (dev + surprise + spares, data/eval/eval_set_180_ids.csv)
and the old gold (data/gold/gold_postings.csv), by job ID and by identical description text.
Sample: IT 667, Legal 667, AI/Data 666 (seed 42); rows shuffled (seed 42) so each chunk of 500 mixes sectors.
Contacts masked with gold_tool.hide_contacts (same masker as dev_150).
Writes data/batch/batch3s_2000.csv (text, gitignored) and data/batch/batch3s_2000_ids.csv (IDs only, committed).
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import sample_gold_3sectors as G  # noqa: E402
from gold_tool import hide_contacts  # noqa: E402

RAW = ROOT / "data" / "raw" / "linkedin"
OUT = ROOT / "data" / "batch"
N = {"IT": 667, "Legal": 667, "AI/Data": 666}
SEED = 42


def norm(s):
    return s.str.lower().str.replace(r"\W+", " ", regex=True).str.strip()


def main():
    posts = pd.read_csv(RAW / "postings.csv")
    j = pd.read_csv(RAW / "jobs" / "job_skills.csv")
    funcs = j.groupby("job_id")["skill_abr"].apply(set).to_dict()
    ev = pd.read_csv(ROOT / "data" / "eval" / "eval_set_180_ids.csv")
    gold = pd.read_csv(ROOT / "data" / "gold" / "gold_postings.csv", encoding="utf-8-sig")
    ids = set(pd.to_numeric(pd.concat([ev.posting_id, gold.posting_id]).astype(str).str.replace(r"^li_", "", regex=True)))
    if posts.job_id.isin(ids).sum() != len(ids):
        sys.exit(f"exclude: only {posts.job_id.isin(ids).sum()} of {len(ids)} IDs found in postings.csv. Stopping.")
    ex_norm = set(norm(posts[posts.job_id.isin(ids)].description.dropna()))

    p = posts.dropna(subset=["description", "title"]).copy()
    p["n_chars"] = p.description.str.len()
    p = p[(p.n_chars >= 800) & (p.n_chars <= 8000)]
    p = p[p.description.map(lambda s: sum(c.isascii() for c in s) / len(s) > 0.97)]
    p["norm"] = norm(p.description)
    p = p.drop_duplicates("norm")
    p["sector"], p["role_group"] = zip(*p.apply(lambda r: G.classify(r.title, funcs.get(r.job_id, set())), axis=1))
    p = p[p.sector.notna()]
    before = len(p)
    p = p[~p.job_id.isin(ids) & ~p.norm.isin(ex_norm)]
    print(f"pool {before} -> {len(p)} after excluding eval180 + old gold ({before - len(p)} removed): "
          f"{p.sector.value_counts().to_dict()}")

    s = pd.concat(p[p.sector == sec].sample(n=n, random_state=SEED) for sec, n in N.items())
    s = s.sample(frac=1, random_state=SEED).reset_index(drop=True)
    s["posting_id"] = "li_" + s.job_id.astype(str)
    s["n"] = range(1, len(s) + 1)
    s["description"] = s.description.map(hide_contacts)
    OUT.mkdir(parents=True, exist_ok=True)
    s[["n", "posting_id", "sector", "role_group", "title", "company_name", "description"]].to_csv(
        OUT / "batch3s_2000.csv", index=False, encoding="utf-8-sig")
    s[["n", "posting_id", "sector", "role_group"]].to_csv(OUT / "batch3s_2000_ids.csv", index=False)
    print(f"{len(s)} postings -> {OUT / 'batch3s_2000.csv'}: {s.sector.value_counts().to_dict()}")
    for k in range(4):
        print(f"  chunk {k + 1}: {s.iloc[k * 500:(k + 1) * 500].sector.value_counts().to_dict()}")


if __name__ == "__main__":
    main()
