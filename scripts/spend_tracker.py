"""Anthropic spend tracking for the eval runs (Step 2).

Prices: official page platform.claude.com/docs/en/about-claude/pricing, checked 2026-11-15 (USD per 1M tokens).
  Batch API = 50% off every category; cache multipliers stack with it (page: "These multipliers stack with other
  pricing modifiers, including the Batch API discount"). Cache reads on Sonnet 5.5 / Opus 5.5 = 0.05x base input.
  Haiku 5.5 has a higher tier for prompts over 100,000 tokens (never reached here, but handled).

Usage:
  python scripts/spend_tracker.py            # rebuild data/eval/SPEND.md from the ledger and print totals
Library (used by claude_batch_eval.py):
  cost(model, usage, batch=True) -> USD for one response's usage block
  record(run_id, model, posting_id, usage, batch=True, event_id=None)  -> appends to data/eval/spend_ledger.csv
      (with event_id: idempotent; needs the event_id column, added ONLY by the explicit migration below)
  check_budget(projected_usd, allow_over=False)          -> exits if cumulative + projected > BUDGET
  spend_lock()                                           -> cross-process lock (ledger file + budget reservations)
  python scripts/spend_tracker.py --add-event-column --ledger PATH   # one-time migration, explicit path required

Protection levels (2026-11-29):
  - Every ledger append (all scripts, via record) and every read via rows()/cumulative() holds spend_lock.
  - scripts/extract_tasks.py additionally: event-id dedup, durable per-request worst-case reservations in
    batches.json written under spend_lock together with the budget + run-cap check, SDK retries off on create.
  - OUTSIDE that reservation protection (older paths, unchanged): claude_batch_eval.py submit, llm_batch.run (used
    by entity_resolution, direct_path, final_compare, product_of_llm, skill_relations, tool_layer_v2) and
    sprint4_3s.name (used by tool_layer). They check the budget without the lock and without a durable worst-case
    reservation (llm_batch / sprint4_3s keep the batch only in memory), create batches with SDK default retries,
    and record usage without event ids (no dedup on re-collection). Do not run them at the same time as a live
    extract_tasks run. pandas readers (run_batch3s, tool_layer, tool_layer_v2, final_compare) read without the lock
    (reporting only).
"""
import csv, io, os, sys, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data" / "eval" / "spend_ledger.csv"
SPEND_MD = ROOT / "data" / "eval" / "SPEND.md"
BUDGET = 25.0  # USD, cumulative; Dhanush must say "continue" to go past it

# base input, 5m cache write, 1h cache write, cache read, output  (standard API, USD / 1M tokens)
PRICES = {
    "claude-opus-5-5":   dict(inp=4.00, w5m=5.00, w1h=8.00, read=0.20, out=20.00),
    "claude-sonnet-5-5": dict(inp=2.00, w5m=2.50, w1h=4.00, read=0.10, out=10.00),
    "claude-haiku-5-5":  dict(inp=0.10, w5m=0.125, w1h=0.20, read=0.01, out=0.50),
}
HAIKU_LONG = dict(inp=0.50, w5m=0.625, w1h=1.00, read=0.05, out=2.50)  # prompts over 100,000 tokens
COLS = ["recorded_at", "run_id", "model", "posting_id", "batch", "input_tokens", "cache_write_5m", "cache_write_1h",
        "cache_read", "output_tokens", "usd"]


def _get(u, k, default=0):
    v = u.get(k, default) if isinstance(u, dict) else getattr(u, k, default)
    return v or 0


def split_usage(usage):
    """Plain dict of the token counts in an Anthropic usage block (object or dict)."""
    cc = _get(usage, "cache_creation", None)
    w5m = _get(cc, "ephemeral_5m_input_tokens") if cc else 0
    w1h = _get(cc, "ephemeral_1h_input_tokens") if cc else 0
    total_write = _get(usage, "cache_creation_input_tokens")
    if not cc:  # no breakdown: the default TTL (5 minutes) is what we use
        w5m = total_write
    return dict(input_tokens=_get(usage, "input_tokens"), cache_write_5m=w5m, cache_write_1h=w1h,
                cache_read=_get(usage, "cache_read_input_tokens"), output_tokens=_get(usage, "output_tokens"))


def cost(model, usage, batch=True):
    if model not in PRICES:
        sys.exit(f"no price for {model}: add it to PRICES from the official pricing page first")
    t = split_usage(usage) if not (isinstance(usage, dict) and "cache_write_5m" in usage) else usage
    p = PRICES[model]
    prompt = t["input_tokens"] + t["cache_write_5m"] + t["cache_write_1h"] + t["cache_read"]
    if model == "claude-haiku-5-5" and prompt > 100_000:
        p = HAIKU_LONG
    usd = (t["input_tokens"] * p["inp"] + t["cache_write_5m"] * p["w5m"] + t["cache_write_1h"] * p["w1h"]
           + t["cache_read"] * p["read"] + t["output_tokens"] * p["out"]) / 1e6
    return usd * (0.5 if batch else 1.0)


EVENT_COL = "event_id"   # optional trailing column: durable unique id of one billed response (idempotent recording)
LOCK_TIMEOUT = 30.0      # seconds to wait for the ledger lock before stopping


class LedgerTailError(RuntimeError):
    pass


class LedgerNeedsMigration(RuntimeError):
    pass


class SpendLocked(RuntimeError):
    pass


def lock_path() -> Path:
    return LEDGER.with_name(LEDGER.name + ".lock")


class _SpendLock:
    """Cross-process lock for the ledger and for budget reservations (O_EXCL lock file: works on Windows and macOS).

    Re-entrant inside one process, so a caller holding it (budget check + reservation) can call record()/rows().
    A lock left by a crashed process is NOT stolen: after LOCK_TIMEOUT it stops and names the file to check."""
    depth = 0

    def __enter__(self):
        if _SpendLock.depth:
            _SpendLock.depth += 1
            return self
        path, deadline = lock_path(), time.monotonic() + LOCK_TIMEOUT
        path.parent.mkdir(parents=True, exist_ok=True)
        while True:
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                if time.monotonic() > deadline:
                    raise SpendLocked(f"{path} is held (content: {_read(path)!r}). If no spend script is running, "
                                      f"the holder crashed: check the ledger tail, then delete the lock file.")
                time.sleep(0.02)
        try:
            os.write(fd, f"{os.getpid()} {datetime.now(timezone.utc).isoformat(timespec='seconds')}".encode())
        finally:
            os.close(fd)
        _SpendLock.depth = 1
        return self

    def __exit__(self, *exc):
        _SpendLock.depth -= 1
        if _SpendLock.depth == 0:
            lock_path().unlink(missing_ok=True)
        return False


def spend_lock():
    return _SpendLock()


def _read(path):
    try:
        return path.read_text()[:100]
    except OSError:
        return ""


def _header():
    if not LEDGER.exists() or LEDGER.stat().st_size == 0:
        return None
    with LEDGER.open(encoding="utf-8", newline="") as f:
        return next(csv.reader(f), None)


def _check_tail():
    """A ledger whose last byte is not a newline was cut off mid-write (crash): stop, a person must look."""
    if LEDGER.exists() and LEDGER.stat().st_size:
        with LEDGER.open("rb") as f:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                raise LedgerTailError(f"{LEDGER} does not end with a newline (interrupted write?): check it by hand")


def _csv_line(values) -> bytes:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerow(values)
    return buf.getvalue().encode("utf-8")


def _append(line: bytes):
    """One write() of one whole line, then fsync, so a recorded row is on disk before we go on."""
    # O_BINARY (Windows only; 0 elsewhere): without it Windows writes CRLF for LF (2026-12-02 fix)
    fd = os.open(LEDGER, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o644)
    try:
        os.write(fd, line)
        os.fsync(fd)
    finally:
        os.close(fd)


def has_event_column() -> bool:
    h = _header()
    return h is None or EVENT_COL in h          # a new (empty) ledger is created with the column


def require_event_column():
    if not has_event_column():
        raise LedgerNeedsMigration(f"{LEDGER} has no '{EVENT_COL}' column. Run the one-time migration first "
                                   f"(python scripts/spend_tracker.py --add-event-column --ledger {LEDGER}), with "
                                   f"approval and while no spend script is running.")


def migrate_add_event_column(path=None) -> dict:
    """One-time, explicit: add the trailing event_id column ('' for old rows), under the ledger lock, atomically.
    Verifies every old value is unchanged before replacing the file. Never called implicitly."""
    global LEDGER
    old_ledger = LEDGER
    if path is not None:
        LEDGER = Path(path)
    try:
        with spend_lock():
            _check_tail()
            h = _header()
            if h is None:
                return {"status": "empty", "rows": 0}
            if EVENT_COL in h:
                return {"status": "already_migrated", "rows": len(rows())}
            with LEDGER.open(encoding="utf-8", newline="") as f:
                old = list(csv.reader(f))
            tmp = LEDGER.with_suffix(LEDGER.suffix + ".migrating")
            with tmp.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(old[0] + [EVENT_COL])
                w.writerows(r + [""] for r in old[1:])
                f.flush()
                os.fsync(f.fileno())
            with tmp.open(encoding="utf-8", newline="") as f:
                new = list(csv.reader(f))
            if len(new) != len(old) or any(n[:-1] != o or n[-1] != "" for n, o in zip(new[1:], old[1:])):
                tmp.unlink()
                raise RuntimeError("migration check failed: values differ; ledger left unchanged")
            usd_before = sum(float(r[old[0].index("usd")]) for r in old[1:])
            os.replace(tmp, LEDGER)
            return {"status": "migrated", "rows": len(old) - 1, "usd": round(usd_before, 6)}
    finally:
        LEDGER = old_ledger


def recorded_event_ids() -> set:
    return {r.get(EVENT_COL) for r in rows() if r.get(EVENT_COL)}


def record(run_id, model, posting_id, usage, batch=True, event_id=None):
    """Append one response's cost, under the ledger lock.

    With event_id: the ledger must already have the event_id column (see migrate_add_event_column); the row is
    skipped (returns None) if that id is already there, so a re-collection after a crash never counts a response
    twice. Without event_id (older scripts): always appends, as before, but now under the same lock."""
    t = split_usage(usage)
    usd = cost(model, t, batch)
    row = [datetime.now(timezone.utc).isoformat(timespec="seconds"), run_id, model, posting_id, batch,
           *t.values(), f"{usd:.6f}"]
    with spend_lock():
        if event_id is not None:
            _check_tail()
            require_event_column()
            if event_id in recorded_event_ids():
                return None
        h = _header()
        if h is None:
            _append(_csv_line(COLS + [EVENT_COL]))
            h = COLS + [EVENT_COL]
        if EVENT_COL in h:
            row.append(event_id or "")
        _append(_csv_line(row))
    return usd


def rows():
    """Ledger rows (read under the lock, so a half-written line is never read)."""
    with spend_lock():
        if not LEDGER.exists():
            return []
        with LEDGER.open(encoding="utf-8") as f:
            return list(csv.DictReader(f))


def cumulative():
    return sum(float(r["usd"]) for r in rows())


def check_budget(projected, allow_over=False):
    spent = cumulative()
    print(f"spend so far ${spent:.4f} + projected ${projected:.4f} = ${spent + projected:.4f} (budget ${BUDGET:.2f})")
    if spent + projected > BUDGET and not allow_over:
        sys.exit(f"STOP: this would pass the ${BUDGET:.0f} budget. Ask Dhanush; rerun with --continue-over-budget "
                 f"only after he says continue.")


def write_md():
    rs = rows()
    agg = lambda key: {k: [r for r in rs if r[key] == k] for k in dict.fromkeys(r[key] for r in rs)}
    tok = lambda g, c: sum(int(r[c]) for r in g)
    usd = lambda g: sum(float(r["usd"]) for r in g)
    out = ["# Anthropic spend (eval runs)", "",
           f"Prices: official pricing page, checked 2026-11-15. Batch API = 50% off. Budget ${BUDGET:.0f}. "
           f"Rebuilt {datetime.now():%Y-%m-%d %H:%M}.", "",
           f"**Cumulative: ${usd(rs):.4f}** over {len(rs)} responses.", "", "## Per run", "",
           "| run | model | responses | input | cache write | cache read | output | USD | USD/response |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    by_run_model = {}
    for r in rs:
        by_run_model.setdefault(r["run_id"], []).append(r)
    by_run_model = {f"{run} / {m}": [r for r in g if r["model"] == m]
                    for run, g in by_run_model.items() for m in dict.fromkeys(r["model"] for r in g)}
    for run, g in by_run_model.items():
        out.append(f"| {run} | {g[0]['model']} | {len(g)} | {tok(g, 'input_tokens'):,} | "
                   f"{tok(g, 'cache_write_5m') + tok(g, 'cache_write_1h'):,} | {tok(g, 'cache_read'):,} | "
                   f"{tok(g, 'output_tokens'):,} | ${usd(g):.4f} | ${usd(g) / len(g):.5f} |")
    out += ["", "## Per model", "", "| model | responses | USD |", "|---|---:|---:|"]
    out += [f"| {m} | {len(g)} | ${usd(g):.4f} |" for m, g in agg("model").items()]
    SPEND_MD.write_text("\n".join(out) + "\n", encoding="utf-8")
    return usd(rs)


if __name__ == "__main__":
    if "--add-event-column" in sys.argv:
        if "--ledger" not in sys.argv:
            sys.exit("--add-event-column needs an explicit --ledger PATH (no default, on purpose)")
        print(migrate_add_event_column(Path(sys.argv[sys.argv.index("--ledger") + 1])))
    else:
        print(f"cumulative ${write_md():.4f} -> {SPEND_MD}")
