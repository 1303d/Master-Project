"""Pick ~33 postings per sector (AI/Data, IT, Legal) for the new gold set, reusing existing gold first.

Data: Kaggle "LinkedIn Job Postings (2023-2024)" by arshkon. Expected files (as far as I know the layout):
  <data-dir>/postings.csv              job_id, title, company_name, description, ...
  <data-dir>/jobs/job_skills.csv       job_id, skill_abr        (LinkedIn job function, e.g. IT, LGL)
  <data-dir>/mappings/skills.csv       skill_abr, skill_name
The script checks the columns and stops with a clear message if they differ.

Usage:
  python sample_gold_3sectors.py --data-dir ./linkedin --gold data/gold/gold_postings.csv \
      --split data/gold/gold_split.csv --out data/gold/gold_v5_candidates.csv

Output: one row per posting with sector, role group, reused flag, split (dev/test), rank. For each sector it lists
the target number PLUS spares (rank > target) so labellers can skip an unusable posting and take the next spare.
Nothing is labelled here; the library is not used here.
"""
import argparse, re, sys
from pathlib import Path
import pandas as pd

# ---- sector rules: title patterns (IT scope = infrastructure, operations, security, support; no developers) ----
ROLE_GROUPS = {
    "AI/Data": {
        "data scientist": r"\bdata scien",
        "ML / AI engineer": r"\b(machine learning|ml engineer|mlops|ai engineer|artificial intelligence|deep learning|nlp|computer vision|llm)\b",
        "data engineer": r"\b(data engineer|analytics engineer|etl|data platform)\b",
        "data analyst": r"\b(data analyst|bi analyst|business intelligence|analytics analyst)\b",
    },
    "Legal": {
        "attorney / counsel": r"\b(attorney|lawyer|counsel|associate general counsel|general counsel)\b",
        "paralegal / legal assistant": r"\b(paralegal|legal assistant|legal secretary|litigation support)\b",
        "compliance": r"\b(compliance (officer|manager|analyst|specialist)|regulatory affairs)\b",
        "contracts": r"\b(contract(s)? (manager|administrator|specialist|negotiator)|contracts counsel)\b",
    },
    "IT": {
        "support / help desk": r"\b(help ?desk|service desk|desktop support|it support|technical support|it technician)\b",
        "systems / network admin": r"\b(system(s)? administrator|sysadmin|network (engineer|administrator)|infrastructure engineer)\b",
        "security": r"\b(security (analyst|engineer|specialist)|soc analyst|cyber ?security|information security)\b",
        "cloud / devops / SRE": r"\b(cloud engineer|devops|site reliability|sre|platform engineer)\b",
        "IT management / DBA": r"\b(it manager|it director|database administrator|dba|it operations)\b",
    },
}
EXCLUDE_IT = r"\b(software (engineer|developer)|developer|front[- ]?end|back[- ]?end|full[- ]?stack|web developer|mobile developer)\b"
PRIORITY = ["AI/Data", "Legal", "IT"]          # a posting matching two sectors goes to the first one
FUNCTION_HINT = {"Legal": {"LGL"}, "IT": {"IT"}}  # LinkedIn job function must agree when present


def need(df, cols, name):
    miss = set(cols) - set(df.columns)
    if miss:
        sys.exit(f"{name} is missing columns: {', '.join(sorted(miss))}. Columns found: {', '.join(df.columns)}")


def classify(title, functions):
    t = str(title).lower()
    for sector in PRIORITY:
        if sector == "IT" and re.search(EXCLUDE_IT, t):
            continue
        hint = FUNCTION_HINT.get(sector)
        if hint and functions and not (hint & functions):
            continue
        for group, pat in ROLE_GROUPS[sector].items():
            if re.search(pat, t):
                return sector, group
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--gold", help="existing gold postings CSV (optional)")
    ap.add_argument("--gold-id-col", default="posting_id")
    ap.add_argument("--gold-sector-col", default="sector_fixed")
    ap.add_argument("--split", help="existing gold_split.csv (posting_id, split) to keep reused postings' split")
    ap.add_argument("--exclude", help="CSV with posting_id (e.g. li_123): these postings, and any posting with the "
                                      "same description text, are removed and NOT reused. Stops if 0 are removed.")
    ap.add_argument("--per-sector", type=int, default=33)
    ap.add_argument("--dev", type=int, default=20, help="dev postings per sector; the rest are test")
    ap.add_argument("--spares", type=int, default=15, help="extra ranked candidates per sector")
    ap.add_argument("--min-chars", type=int, default=800)
    ap.add_argument("--max-chars", type=int, default=8000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="gold_v5_candidates.csv")
    a = ap.parse_args()

    d = Path(a.data_dir)
    posts = pd.read_csv(d / "postings.csv")
    need(posts, ["job_id", "title", "description"], "postings.csv")
    funcs = {}
    js, sk = d / "jobs" / "job_skills.csv", d / "mappings" / "skills.csv"
    if js.exists():
        j = pd.read_csv(js); need(j, ["job_id", "skill_abr"], "job_skills.csv")
        funcs = j.groupby("job_id")["skill_abr"].apply(set).to_dict()
    else:
        print("note: jobs/job_skills.csv not found; sectors come from titles only")

    # ---- clean pool ----
    p = posts.dropna(subset=["description", "title"]).copy()
    p["n_chars"] = p.description.str.len()
    p = p[(p.n_chars >= a.min_chars) & (p.n_chars <= a.max_chars)]
    p = p[p.description.map(lambda s: sum(c.isascii() for c in s) / len(s) > 0.97)]  # mostly English
    p["norm"] = p.description.str.lower().str.replace(r"\W+", " ", regex=True).str.strip()
    p = p.drop_duplicates("norm")
    cls = p.apply(lambda r: classify(r.title, funcs.get(r.job_id, set())), axis=1)
    p["sector"], p["role_group"] = zip(*cls)
    p = p[p.sector.notna()]

    # ---- exclude old gold (no reuse): by job ID ("li_" prefix stripped) and by identical description text ----
    if a.exclude:
        ex = pd.read_csv(a.exclude, encoding="utf-8-sig")
        need(ex, ["posting_id"], "exclude file")
        ids = set(pd.to_numeric(ex.posting_id.astype(str).str.replace(r"^li_", "", regex=True)))
        ex_norm = set(posts[posts.job_id.isin(ids)].description.dropna().str.lower()
                      .str.replace(r"\W+", " ", regex=True).str.strip())
        print(f"exclude: {len(ids)} IDs, {posts.job_id.isin(ids).sum()} found in postings.csv")
        if posts.job_id.isin(ids).sum() == 0:
            sys.exit("exclude: none of the IDs are in postings.csv (ID format?). Stopping.")
        before = len(p)
        p = p[~p.job_id.isin(ids) & ~p.norm.isin(ex_norm)]
        removed = before - len(p)
        print(f"exclude: removed {removed} postings from the 3-sector pool")
        if removed == 0:
            sys.exit("exclude: removed 0 postings from the pool. Check the IDs. Stopping.")

    # ---- reuse existing gold ----
    reused = pd.DataFrame(columns=["job_id", "sector"])
    if a.gold:
        g = pd.read_csv(a.gold, encoding="utf-8-sig")
        sc = a.gold_sector_col if a.gold_sector_col in g.columns else "sector"
        need(g, [a.gold_id_col, sc], "gold file")
        g = g.rename(columns={a.gold_id_col: "job_id", sc: "sector"})
        g["sector"] = g.sector.replace({"AI/ML": "AI/Data", "Data Science": "AI/Data", "Information Technology": "IT"})
        print("existing gold by sector:\n", g.sector.value_counts().to_string())
        reused = g[g.sector.isin(PRIORITY)][["job_id", "sector"]].copy()
        if a.split:
            s = pd.read_csv(a.split, encoding="utf-8-sig").rename(columns={"posting_id": "job_id"})
            reused = reused.merge(s[["job_id", "split"]], on="job_id", how="left")
        p = p[~p.job_id.isin(g.job_id)]  # never re-sample a gold posting

    rows, needed = [], {}
    for sector in PRIORITY:
        r = reused[reused.sector == sector].copy()
        r["reused"], r["role_group"], r["rank"] = True, "(existing gold)", 0
        needed[sector] = max(a.per_sector - len(r), 0)
        k = needed[sector] + a.spares
        pool = p[p.sector == sector].sample(frac=1, random_state=a.seed)
        pool = pool.drop_duplicates("company_name") if "company_name" in pool else pool  # one per company
        # round-robin over role groups so each sector covers its main roles
        groups = [grp for _, grp in pool.groupby("role_group")]
        picked, i = [], 0
        while len(picked) < k and any(len(grp) > i for grp in groups):
            picked += [grp.iloc[i] for grp in groups if len(grp) > i]
            i += 1
        new = pd.DataFrame(picked[:k])
        if len(new):
            new["reused"], new["rank"] = False, range(1, len(new) + 1)
        print(f"{sector}: reused {len(r)}, new candidates {len(new)} (need {max(a.per_sector - len(r), 0)}), "
              f"pool {len(pool)}")
        rows += [r, new]

    out = pd.concat(rows, ignore_index=True)
    keep = ["sector", "role_group", "reused", "rank", "job_id", "title", "company_name", "description"]
    out = out[[c for c in keep + ["split"] if c in out.columns]]

    # ---- dev/test per sector: reused keep their old split; new ones fill up to --dev dev, rest test ----
    if "split" not in out:
        out["split"] = None
    for sector in PRIORITY:
        m = (out.sector == sector) & (out.reused.astype(bool) | (out["rank"] <= needed[sector]))
        dev_have = ((out.split == "dev") & m).sum()
        for idx in out[m & out.split.isna()].index:
            out.loc[idx, "split"] = "dev" if dev_have < a.dev else "test"
            dev_have += out.loc[idx, "split"] == "dev"
    out.loc[out.split.isna(), "split"] = "spare"
    if a.exclude:  # eval-set mode: "test" here is the surprise set, not the old gold test split
        out["split"] = out.split.replace({"test": "surprise"})
    out.to_csv(a.out, index=False, encoding="utf-8-sig")
    print(f"\nwrote {a.out}\n", out.groupby(["sector", "split"]).size().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
