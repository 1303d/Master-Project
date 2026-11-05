"""Status of the Mistral v8 batch: postings done per shard, failures, 429s, cut-off answers, last log line time.

    py scripts/batch_status.py

Reads logs/batch_shard_<k>.log (written by scripts/mistral_batch.cmd) and the shard sizes in
reports/batch_v8_mistral_manifest.json. No API calls. A cut-off answer shows up as a FAILED line with a JSON error
(the extractor sends no max-tokens limit, so a cut-off means the model's own maximum was reached).
"""
import json
import re
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs"
MANIFEST = ROOT / "reports" / "batch_v8_mistral_manifest.json"
JSON_ERR = re.compile(r"Expecting|Unterminated|Extra data|Invalid control|JSON", re.I)


def main():
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    total_done = total = 0
    print(f"{'shard':<8}{'done':>10}{'failed':>8}{'429s':>6}{'cut-off':>9}  last log line")
    for k, (name, sh) in enumerate(m["shards"].items()):
        f = LOGS / f"batch_shard_{k}.log"
        total += sh["rows"]
        if not f.exists():
            print(f"{name:<8}{'0/' + str(sh['rows']):>10}{'-':>8}{'-':>6}{'-':>9}  (no log yet)")
            continue
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        done = {l.split(":")[0] for l in lines if re.match(r"#\d+ \S+: \d+ skills", l)}
        failed = [l for l in lines if ": FAILED" in l]
        cut = [l for l in failed if JSON_ERR.search(l)]
        r429 = sum(1 for l in lines if l.strip().startswith("429 from API"))
        age = time.time() - f.stat().st_mtime
        last = datetime.fromtimestamp(f.stat().st_mtime).strftime("%H:%M:%S")
        frac = f"{len(done)}/{sh['rows']}"
        print(f"{name:<8}{frac:>10}{len(failed):>8}{r429:>6}"
              f"{len(cut):>9}  {last} ({age / 60:.0f} min ago)" + ("  FINISHED" if any("statements ->" in l for l in lines)
                                                                    else "  <- no new line for 10+ min" if age > 600 else ""))
        total_done += len(done)
    print(f"total: {total_done}/{total} postings done")


if __name__ == "__main__":
    main()
