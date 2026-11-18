"""Shuffle the 2,000-posting sample with a fixed seed and split it into shards (one per worker).

    py scripts/make_batch_shards.py            # seed 20261105, 3 shards
    py scripts/make_batch_shards.py --merge    # after all shards finish: one run mistral-large-4-0_v8_batch2000

Shard k takes rows k, k+3, k+6, ... of the shuffled order, so the first m postings of every shard together are
a random sample (a finished prefix is fair). Refuses if any posting is a gold posting.
Writes data/processed/batch_v8_mistral/shard_<k>.csv and reports/batch_v8_mistral_manifest.json.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
SAMPLE = P / "extraction_sample_2000.csv"
OUT = P / "batch_v8_mistral"
MANIFEST = ROOT / "reports" / "batch_v8_mistral_manifest.json"
MODEL_SLUG, TAG = "mistral-large-4-0", "v8_batch2000"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make(seed, k):
    s = pd.read_csv(SAMPLE)
    gold = pd.read_csv(ROOT / "data/gold/gold_postings.csv", encoding="utf-8-sig")
    assert not s.posting_id.isin(gold.posting_id).any() and not s.description.isin(gold.description).any(), \
        "gold posting in the batch sample"
    s = s.sample(frac=1, random_state=seed).reset_index(drop=True)
    s["batch_order"] = range(len(s))
    OUT.mkdir(parents=True, exist_ok=True)
    shards = {}
    for i in range(k):
        f = OUT / f"shard_{i}.csv"
        s.iloc[i::k].to_csv(f, index=False)
        shards[f"shard_{i}"] = {"file": str(f.relative_to(ROOT)), "rows": len(s.iloc[i::k]), "sha256": sha(f),
                                "tag": f"{TAG}_s{i}"}
    m = {"created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "sample": str(SAMPLE.relative_to(ROOT)),
         "sample_sha256": sha(SAMPLE), "seed": seed, "shards": shards, "model": MODEL_SLUG,
         "prompt": "prompts/skill_extraction_v8.txt", "prompt_sha256": sha(ROOT / "prompts/skill_extraction_v8.txt"),
         "settings": "--typed --types skill,knowledge,tool, temperature 0, top_p 1, delay 40 s (same as the dev run)"}
    MANIFEST.write_text(json.dumps(m, indent=2), encoding="utf-8")
    print(json.dumps(m, indent=2))


def merge():
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    tags = [v["tag"] for v in m["shards"].values()]
    for t in tags:
        e = pd.read_csv(P / f"extraction_postings_{MODEL_SLUG}_{t}.csv")
        n = json.loads(MANIFEST.read_text())["shards"][f"shard_{t[-1]}"]["rows"]
        assert (e.status == "done").sum() == n, f"{t}: {(e.status == 'done').sum()} of {n} done; not merging"
    for kind in ["statements", "extraction_postings", "typed"]:
        parts = [pd.read_csv(f) for t in tags if (f := P / f"{kind}_{MODEL_SLUG}_{t}.csv").exists()]
        if parts:
            pd.concat(parts, ignore_index=True).to_csv(P / f"{kind}_{MODEL_SLUG}_{TAG}.csv", index=False)
            print(kind, sum(len(x) for x in parts), "rows ->", f"{kind}_{MODEL_SLUG}_{TAG}.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261105)
    ap.add_argument("--shards", type=int, default=3)
    ap.add_argument("--merge", action="store_true")
    a = ap.parse_args()
    merge() if a.merge else make(a.seed, a.shards)
