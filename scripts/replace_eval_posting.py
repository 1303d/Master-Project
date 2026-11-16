"""Replace one eval-set posting with the first unused spare of the same sector (and role group if possible).

Usage:
  python scripts/replace_eval_posting.py li_123 "reason"
The replaced posting gets split = "replaced"; the spare takes over its split. Logged in data/eval/replacements.csv.
If a surprise posting is replaced, surprise_30.csv is rewritten and FROZEN.txt gets the new hash (refrozen).
Run only BEFORE any extraction run on the set.
"""
import hashlib, sys
from datetime import date
from pathlib import Path
import pandas as pd

D = Path("data/eval")
EVAL, SURPRISE, FROZEN, LOG = D / "eval_set_180.csv", D / "surprise_30.csv", D / "FROZEN.txt", D / "replacements.csv"


def main(pid, reason):
    e = pd.read_csv(EVAL, encoding="utf-8-sig")
    old = e[e.posting_id == pid]
    if len(old) != 1 or old.split.iloc[0] not in ("dev", "surprise"):
        sys.exit(f"{pid}: not a dev/surprise posting")
    o = old.iloc[0]
    spares = e[(e.split == "spare") & (e.sector == o.sector)].sort_values("rank")
    same = spares[spares.role_group == o.role_group]
    if not len(spares):
        sys.exit(f"no spare left for {o.sector}")
    s = (same if len(same) else spares).iloc[0]
    e.loc[e.posting_id == s.posting_id, "split"] = o.split
    e.loc[e.posting_id == pid, "split"] = "replaced"
    e.to_csv(EVAL, index=False, encoding="utf-8-sig")

    log = pd.read_csv(LOG)
    log.loc[len(log)] = [str(date.today()), o.sector, pid, o.title, f"[{o.split}] {reason}", s.posting_id, s.title]
    log.to_csv(LOG, index=False)
    print(f"{o.split}: {pid} ({o.title}) -> {s.posting_id} ({s.title}, {s.role_group}, rank {s['rank']})")

    if o.split == "surprise":
        e[e.split == "surprise"].to_csv(SURPRISE, index=False, encoding="utf-8-sig")
        h = hashlib.sha256(SURPRISE.read_bytes()).hexdigest()
        lines = [l for l in FROZEN.read_text().splitlines() if not l.startswith("sha256")]
        lines += [f"sha256 = {h}", f"refrozen = {date.today()} after replacing {pid} with {s.posting_id}"]
        FROZEN.write_text("\n".join(lines) + "\n")
        print("surprise set refrozen:", h)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
