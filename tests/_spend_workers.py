"""Worker functions for the multi-process spend tests (tests/test_extract_tasks_cli.py). Not a test module.

Each worker runs in a fresh 'spawn' process, points spend_tracker / extract_tasks at temporary files only, and waits
on a shared Event so the workers start together."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USAGE = {"input_tokens": 100, "output_tokens": 50}


def _paths():
    for p in (str(ROOT / "src"), str(ROOT / "scripts")):
        if p not in sys.path:
            sys.path.insert(0, p)


def record_same_event(ledger, start, q):
    _paths()
    import spend_tracker as S
    S.LEDGER = Path(ledger)
    orig = S.recorded_event_ids

    def slow_ids():                          # widen the dedup-check -> append window
        ids = orig()
        time.sleep(0.2)
        return ids
    S.recorded_event_ids = slow_ids
    start.wait()
    q.put(S.record("t_run", "claude-sonnet-5-5", "li_1", USAGE, event_id="msgbatch_1/li_1") is not None)


def legacy_appends(ledger, start, n, tag):
    _paths()
    import spend_tracker as S
    S.LEDGER = Path(ledger)
    start.wait()
    for i in range(n):
        S.record("legacy_" + tag, "claude-sonnet-5-5", f"{tag}{i}", USAGE)
        time.sleep(0.01)                     # spread the appends over the migration


def migrate(ledger, start, q):
    _paths()
    import os
    import spend_tracker as S
    real_replace = os.replace

    def slow_replace(a, b):                  # widen the read-whole-file -> replace window
        time.sleep(0.3)
        real_replace(a, b)
    S.os.replace = slow_replace              # this process only
    start.wait()
    time.sleep(0.05)                         # let some appends land first
    q.put(S.migrate_add_event_column(Path(ledger))["status"])


def reserve_one(root, tag, budget, start, q):
    """Two of these run at once in different run folders; the budget leaves room for one reservation only."""
    _paths()
    import extract_tasks as ET
    import spend_tracker as S
    root = Path(root)
    S.LEDGER, S.BUDGET = root / "ledger.csv", budget
    ET.RUNS, ET.CACHE, ET.RUN_TAG = root / "runs", root / "cache", tag
    ET.batch_files = lambda: list(ET.RUNS.glob("*/batches.json"))
    orig = ET.spend_status

    def slow(R):                             # widen the check-then-reserve window
        st = orig(R)
        time.sleep(0.3)
        return st
    ET.spend_status = slow
    R = ET.runner("claude-sonnet-5-5")
    start.wait()
    try:
        with S.spend_lock():
            ET.enforce_caps(R, 0.1, 10.0)
            R.reserve({"li_1": "same text"}, ["li_1"], {"li_1": 0.1})
        q.put("reserved")
    except SystemExit:
        q.put("stopped")
