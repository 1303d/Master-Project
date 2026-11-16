"""Task 1 (eval180): freeze the surprise set, write the summary and the dev title lists.

Usage:
  python scripts/eval_set_report.py            # first time: adds posting_id, writes surprise_30.csv + FROZEN.txt
  python scripts/eval_set_report.py --check    # later runs: verify surprise_30.csv still matches its frozen hash
Inputs/outputs in data/eval/. Never prints or reads surprise descriptions beyond hashing/copying them.
"""
import argparse, hashlib, sys
from datetime import date
from pathlib import Path
import pandas as pd

D = Path("data/eval")
EVAL, SURPRISE, FROZEN = D / "eval_set_180.csv", D / "surprise_30.csv", D / "FROZEN.txt"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check():
    want = [l.split("=", 1)[1].strip() for l in FROZEN.read_text().splitlines() if l.startswith("sha256")][0]
    if sha(SURPRISE) != want:
        sys.exit(f"surprise_30.csv hash changed! expected {want}, got {sha(SURPRISE)}")
    print("surprise_30.csv hash OK:", want)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--refresh", action="store_true", help="after replacements: rewrite summary, titles, IDs file only")
    a = ap.parse_args()
    if a.check:
        return check()
    if FROZEN.exists() and not a.refresh:
        sys.exit("FROZEN.txt exists: the surprise set is already frozen. Use --check or --refresh.")

    df = pd.read_csv(EVAL, encoding="utf-8-sig")
    # IDs + metadata only (no text): this is the file that goes into git
    df[["posting_id", "job_id", "sector", "role_group", "split", "rank"]].to_csv(D / "eval_set_180_ids.csv", index=False)
    if a.refresh:
        check()
    if "posting_id" not in df:
        df.insert(0, "posting_id", "li_" + df.job_id.astype(str))
        df.to_csv(EVAL, index=False, encoding="utf-8-sig")
    gold = set(pd.read_csv("data/gold/gold_split.csv", encoding="utf-8-sig").posting_id)
    assert not (set(df.posting_id) & gold), "overlap with old gold!"
    assert df.posting_id.is_unique

    s = df[df.split == "surprise"]
    assert len(s) == 30, len(s)
    assert (df.split == "dev").sum() == 150
    if not a.refresh:  # first freeze only; replacements later go through replace_eval_posting.py
        s.to_csv(SURPRISE, index=False, encoding="utf-8-sig")
        FROZEN.write_text(f"file = surprise_30.csv\ndate = {date.today()}\nseed = {a.seed}\nrows = {len(s)}\n"
                          f"sha256 = {sha(SURPRISE)}\nrule = no extraction run on these postings until Dhanush "
                          f"says 'final run' (--allow-surprise)\n")
        pd.DataFrame(columns=["date", "sector", "removed_posting_id", "removed_title", "reason",
                              "replacement_posting_id", "replacement_title"]).to_csv(D / "replacements.csv", index=False)

    used = df[df.split != "spare"].copy()
    used["n_chars"] = used.description.str.len()
    out = ["# Eval set 180 — Task 1 summary", "",
           f"Seed {a.seed}. Old gold excluded (100 IDs, also by identical text). One posting per company per sector.", "",
           "## Postings per sector x split", "", df.groupby(["sector", "split"]).size().unstack(fill_value=0).to_markdown(), "",
           "## Role groups (dev + surprise)", "",
           used.groupby(["sector", "role_group", "split"]).size().unstack(fill_value=0).to_markdown(), "",
           "## Description length (characters, dev + surprise)", "",
           used.groupby(["sector", "split"]).n_chars.describe()[["count", "min", "50%", "mean", "max"]].round(0).to_markdown(), ""]
    (D / "summary_task1.md").write_text("\n".join(out), encoding="utf-8")

    t = ["# Dev titles (150) — check for wrong-sector postings", "",
         "Mark bad ones; each is replaced by the first spare of the same sector (and role group if possible).", ""]
    for sec, g in df[df.split == "dev"].groupby("sector"):
        t += [f"## {sec} ({len(g)})", "", "| rank | posting_id | role group | title | company |", "|---|---|---|---|---|"]
        t += [f"| {r['rank']} | {r.posting_id} | {r.role_group} | {r.title} | {r.company_name} |" for _, r in g.iterrows()]
        t.append("")
    (D / "dev_titles.md").write_text("\n".join(t), encoding="utf-8")
    print("\n".join(out))
    print("wrote", SURPRISE, FROZEN, D / "summary_task1.md", D / "dev_titles.md", D / "replacements.csv")


if __name__ == "__main__":
    main()
