"""Spend per API key (2026-12-03). The old ledger and scripts/spend_tracker.py are unchanged (hashed by the eval25
manifests); this module only adds a second ledger for the new key and reuses spend_tracker's prices, lock and append.

key1  the old key: data/eval/spend_ledger.csv, $21.1978 recorded (~$21.20). Not written by this module.
key2  the professor's shared class key from 2026-12-03: data/eval/spend_ledger_key2.csv, every row key_label "key2".
      No team cap on key2 (confirmed 2026-12-03): budget_usd = inf. Spend is limited per prompt / per job
      (e.g. the full v3.1 run: $30, scripts/extract_full_v3_1.py).

The key itself is never read, printed or stored here; only the label of the key in use.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import spend_tracker as S

ROOT = Path(__file__).resolve().parents[1]
KEYS = {
    "key1": {"ledger": ROOT / "data/eval/spend_ledger.csv", "budget_usd": 25.0, "provisional": False,
             "note": "old key; $21.1978 recorded; not written here"},
    "key2": {"ledger": ROOT / "data/eval/spend_ledger_key2.csv", "budget_usd": float("inf"), "provisional": False,
             "note": "professor's shared class key (2026-12-03); no team cap (confirmed); per-job caps only"},
}
COLS = S.COLS + ["key_label", S.EVENT_COL]


@contextmanager
def ledger(label: str):
    """Point spend_tracker at this key's ledger (its lock file follows the ledger path) for the duration."""
    old = S.LEDGER
    S.LEDGER = KEYS[label]["ledger"]
    try:
        yield
    finally:
        S.LEDGER = old


def rows(label: str) -> list[dict]:
    with ledger(label):
        return S.rows()


def spent(label: str, run_ids=None) -> float:
    return sum(float(r["usd"]) for r in rows(label) if run_ids is None or r["run_id"] in run_ids)


def recorded_event_ids(label: str) -> set:
    return {r[S.EVENT_COL] for r in rows(label) if r.get(S.EVENT_COL)}


def record(label: str, run_id: str, model: str, posting_id: str, usage, event_id: str, batch: bool = True):
    """Append one billed response to this key's ledger, idempotent by event_id (skips ids already there)."""
    if label == "key1":
        raise ValueError("key1's ledger is written only by scripts/spend_tracker.py")
    if not event_id:
        raise ValueError("key2 rows need an event_id")
    t = S.split_usage(usage)
    usd = S.cost(model, t, batch)
    row = [datetime.now(timezone.utc).isoformat(timespec="seconds"), run_id, model, posting_id, batch, *t.values(),
           f"{usd:.6f}", label, event_id]
    with ledger(label), S.spend_lock():
        S._check_tail()
        h = S._header()
        if h is None:
            S._append(S._csv_line(COLS))
        elif h != COLS:
            raise RuntimeError(f"{S.LEDGER} header {h} != {COLS}: check by hand")
        if event_id in {r[S.EVENT_COL] for r in S.rows() if r.get(S.EVENT_COL)}:
            return None
        S._append(S._csv_line(row))
    return usd


@contextmanager
def lock(label: str):
    with ledger(label), S.spend_lock():
        yield
