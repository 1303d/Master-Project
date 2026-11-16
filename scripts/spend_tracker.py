"""Anthropic spend tracking for the eval runs (Step 2).

Prices: official page platform.claude.com/docs/en/about-claude/pricing, checked 2026-11-15 (USD per 1M tokens).
  Batch API = 50% off every category; cache multipliers stack with it (page: "These multipliers stack with other
  pricing modifiers, including the Batch API discount"). Cache reads on Sonnet 5.5 / Opus 5.5 = 0.05x base input.
  Haiku 5.5 has a higher tier for prompts over 100,000 tokens (never reached here, but handled).

Usage:
  python scripts/spend_tracker.py            # rebuild data/eval/SPEND.md from the ledger and print totals
Library (used by claude_batch_eval.py):
  cost(model, usage, batch=True) -> USD for one response's usage block
  record(run_id, model, posting_id, usage, batch=True)  -> appends to data/eval/spend_ledger.csv
  check_budget(projected_usd, allow_over=False)          -> exits if cumulative + projected > BUDGET
"""
import csv, sys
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


def record(run_id, model, posting_id, usage, batch=True):
    t = split_usage(usage)
    usd = cost(model, t, batch)
    new = not LEDGER.exists()
    with LEDGER.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(COLS)
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), run_id, model, posting_id, batch,
                    *t.values(), f"{usd:.6f}"])
    return usd


def rows():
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
    print(f"cumulative ${write_md():.4f} -> {SPEND_MD}")
