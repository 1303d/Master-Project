"""Sprint 5 batch3s driver: 4 chunks of 500, cost rule from data/eval/LOG.md. Resumable (cached postings are skipped,
pending batches are waited for).

  python scripts/run_batch3s.py          # status lines -> data/batch/batch3s_status.md (and stdout)

For each chunk: submit (claude_batch_eval.py checks cumulative actual + worst-case projection < $25), wait, collect,
then actual cost per posting of the chunk (spend ledger) must be <= $0.0052 * 1.3. Otherwise STOP.
Last line of the status file: DONE or STOPPED.
"""
import subprocess, sys, time
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
POSTINGS = ROOT / "data" / "batch" / "batch3s_2000.csv"
STATUS = ROOT / "data" / "batch" / "batch3s_status.md"
BASE = ["--prompt", "v9a", "--model", "claude-sonnet-5-5", "--postings", str(POSTINGS), "--tag", "batch3s"]
REF, TOL, CHUNKS, BUDGET = 0.0052, 1.30, 4, 25.0


def log(msg):
    line = f"{datetime.now():%Y-%m-%d %H:%M} {msg}"
    print(line, flush=True)
    with STATUS.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def run(*args):
    r = subprocess.run([PY, str(ROOT / "scripts" / "claude_batch_eval.py"), *args, *BASE],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def main():
    ids = pd.read_csv(POSTINGS, encoding="utf-8-sig").posting_id.tolist()
    size = -(-len(ids) // CHUNKS)
    for k in range(1, CHUNKS + 1):
        chunk = set(ids[(k - 1) * size:k * size])
        code, out = run("submit", "--chunk", str(k))
        if code != 0:
            log(f"chunk {k}: submit refused (exit {code}): {out.strip().splitlines()[-1] if out.strip() else ''}")
            log("STOPPED")
            return
        log(f"chunk {k}: " + " | ".join(l for l in out.splitlines() if l.startswith(("submitted", "nothing", "projected"))))
        while True:  # wait until no batch of this run is pending
            _, st = run("status")
            if not any(w in st for w in ("in_progress", "canceling")):
                break
            time.sleep(60)
        _, out = run("collect")
        log(f"chunk {k}: " + " | ".join(l.strip() for l in out.splitlines() if "done," in l or "failed" in l))
        led = pd.read_csv(ROOT / "data" / "eval" / "spend_ledger.csv")
        c = led[led.run_id.str.startswith("batch3s_v9a") & led.posting_id.isin(chunk)]
        per = c.usd.sum() / c.posting_id.nunique() if len(c) else float("nan")
        total = led.usd.sum()
        log(f"chunk {k}: {c.posting_id.nunique()} billed, ${c.usd.sum():.4f}, ${per:.5f}/posting "
            f"(limit ${REF * TOL:.5f}); cumulative ${total:.4f}")
        if not per <= REF * TOL or total >= BUDGET:
            log("cost rule failed")
            log("STOPPED")
            return
    log("DONE")


if __name__ == "__main__":
    main()
