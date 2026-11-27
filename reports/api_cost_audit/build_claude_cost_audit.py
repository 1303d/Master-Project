"""Read-only audit of historical Anthropic Claude API usage and cost. Makes NO API calls.

Reads existing logs only and writes the CSV/JSON files next to this script:
    python reports/api_cost_audit/build_claude_cost_audit.py

Sources (Claude rows only; Groq / Gemini / OpenRouter rows are skipped):
  A. reports/token_usage.csv   one row per extraction run (src/extract_skills.py write_outputs)
  B. reports/token_calls.csv   one row per paid extraction call (log_call), exists from 2026-10-21T18:23Z
  C. reports/sprint4_naming/.../topic_naming_v1_claude-sonnet-5-5_*/cost_report.csv  per-request topic naming log
Dedup rules: an extraction run covered by B is taken from B only (A is used as a cross-check);
local-cache hits in C (api_call == false) are not requests; the copies under data/processed/ are identical
(same SHA-1) and are not read.
"""
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
RUN_LOG = ROOT / "reports/token_usage.csv"
CALL_LOG = ROOT / "reports/token_calls.csv"
NAMING = ROOT / "reports/sprint4_naming/hdbscan_10_umap10_ms1_2026-10-23"
NAMING_RUNS = ["topic_naming_v1_claude-sonnet-5-5_pilot_20261104T001309Z",
               "topic_naming_v1_claude-sonnet-5-5_all_20261104T002753Z"]
SONNET_SNAPSHOT = ROOT / "config/pricing/anthropic_claude-sonnet-5-5.json"
PER_CALL_LOG_START = "2026-10-21T18:23:17+00:00"  # first row of token_calls.csv (commit 904f27f)

M = Decimal(1_000_000)
PRICING = {  # USD per million tokens, Claude API first-party, standard tier, global inference
    "claude-haiku-5-5": {
        "input": Decimal("0.10"), "output": Decimal("0.50"), "cache_write_5m": None, "cache_read": None,
        "source": "claude-api skill model table (cached 2026-10-06): Haiku 5.5 $0.10 / $0.50 per MTok for prompts "
                  "up to 100K tokens ($0.50 / $2.50 beyond). No pricing file exists in config/pricing/ for Haiku. "
                  "Cross-check: docs/HANDOFF.md records ~$1.74 for 4.74M in / 2.53M out, which equals these rates.",
        "status": "assumed_published_rate"},
    "claude-sonnet-5-5": {
        "input": Decimal("2.00"), "output": Decimal("10.00"), "cache_write_5m": Decimal("2.50"),
        "cache_read": Decimal("0.10"),
        "source": "config/pricing/anthropic_claude-sonnet-5-5.json (version anthropic_claude-sonnet-5-5_2026-11-03), "
                  "the snapshot recorded with the runs",
        "status": "recorded_historical_snapshot"},
}


def cost(model, t_in, t_out, c_write=0, c_read=0):
    p = PRICING[model]
    total = Decimal(t_in) * p["input"] / M + Decimal(t_out) * p["output"] / M
    if c_write:
        total += Decimal(c_write) * p["cache_write_5m"] / M
    if c_read:
        total += Decimal(c_read) * p["cache_read"] / M
    return total


def q(d, places="0.000001"):
    return str(Decimal(d).quantize(Decimal(places), ROUND_HALF_UP))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def sprint_of(ts):
    """Sprint 2 = extractor selection + Haiku benchmark (reports/sprint2_final_report.md token table).
    After the Sprint 3 freeze (docs/HANDOFF.md, 2026-10-27) work is Sprint 4 (commits 16c6602 .. 4389ed7)."""
    if ts < "2026-10-21T18:00":
        return "Sprint 2", "listed in reports/sprint2_final_report.md token table (2,100 Haiku calls)"
    if ts >= "2026-10-28":
        return "Sprint 4", "inferred from date: after Sprint 3 freeze 2026-10-27 (docs/HANDOFF.md); no sprint field in log"
    return "Sprint 3", "inferred from date"


# Statements produced (scored items, 'Predicted' in reports/sprint2_extraction_quality_claude-haiku-5-5_*.md;
# 2,000 run from docs/HANDOFF.md). Key = (prompt_version, run_at of the run row or None for per-call groups).
STATEMENTS = {
    ("skill_extraction_v3", "pilot+dev"): (773, "reports/sprint2_extraction_quality_claude-haiku-5-5_v3_dev.md (Predicted, 50 dev postings incl. 1-posting pilot)"),
    ("skill_extraction_v3", "test"): (702, "reports/sprint2_extraction_quality_claude-haiku-5-5_v3_test.md (Predicted)"),
    ("skill_extraction_v3", "sample2000"): (28834, "docs/HANDOFF.md / reports/sprint2_final_report.md (28,834 statements)"),
    ("skill_extraction_v5", "dev"): (762, "reports/sprint2_extraction_quality_claude-haiku-5-5_v5_dev.md (Predicted)"),
    ("skill_extraction_v6", "dev"): (906, "reports/sprint2_extraction_quality_claude-haiku-5-5_v6_dev.md (Predicted; dev 50 only)"),
    ("skill_extraction_v7", "dev"): (728, "reports/sprint2_extraction_quality_claude-haiku-5-5_v7_dev.md (Predicted)"),
    ("skill_extraction_v8", "dev"): (671, "reports/sprint2_extraction_quality_claude-haiku-5-5_v8_dev_v3_dev_proposed_paired.md (Predicted, scored types)"),
    ("skill_extraction_v8a", "dev"): (670, "reports/sprint2_extraction_quality_claude-haiku-5-5_v8a_dev_v3_dev_proposed_paired.md (Predicted, scored types)"),
}

TASKS = {
    "skill_extraction_v3": "Skill extraction - prompt v3 benchmark (dev/test) and 2,000-posting research benchmark",
    "skill_extraction_v5": "Skill extraction - prompt revision tests (v5-v8a, dev split)",
    "skill_extraction_v6": "Skill extraction - prompt revision tests (v5-v8a, dev split)",
    "skill_extraction_v7": "Skill extraction - prompt revision tests (v5-v8a, dev split)",
    "skill_extraction_v8": "Skill extraction - prompt revision tests (v5-v8a, dev split)",
    "skill_extraction_v8a": "Skill extraction - prompt revision tests (v5-v8a, dev split)",
    "skill_extraction_v8_duties": "Skill extraction - duties two-pass test (v8_duties)",
    "topic_naming_v1": "Topic naming (Sprint 4 taxonomy labels)",
}

detail = []

# ---- A: run-level rows before the per-call log existed (Sprint 2) ----
run_rows = [r for r in read(RUN_LOG) if r["provider"] == "anthropic"]
SPRINT2_LABEL = {  # run_at -> statement key / note
    "2026-10-20T22:01:47+00:00": ("pilot+dev", "1-posting pilot of prompt v3"),
    "2026-10-20T22:07:31+00:00": ("pilot+dev", "dev split, 49 new calls (pilot posting cached)"),
    "2026-10-20T23:49:20+00:00": ("test", "test split, 50 new calls (dev 50 cached)"),
    "2026-10-21T01:34:57+00:00": ("sample2000", "2,000-posting research benchmark (0 failures)"),
}
for r in run_rows:
    if r["run_at"] >= PER_CALL_LOG_START or int(r["api_calls"]) == 0:
        continue  # covered by the per-call log, or a cache-only rebuild with 0 API calls
    sp, basis = sprint_of(r["run_at"])
    key, note = SPRINT2_LABEL[r["run_at"]]
    t_in, t_out = int(r["tokens_in"]), int(r["tokens_out"])
    detail.append({
        "record_id": f"run:{r['run_at']}", "record_level": "run_aggregate", "date_utc": r["run_at"],
        "sprint": sp, "sprint_basis": basis, "task": TASKS[r["prompt_version"]],
        "prompt_version": r["prompt_version"], "run_or_split": key, "posting_or_topic_id": "",
        "model": r["model"], "request_status": "ok", "requests": int(r["api_calls"]),
        "input_tokens": t_in, "output_tokens": t_out, "cache_creation_tokens": "", "cache_read_tokens": "",
        "cache_tokens_note": "not logged (extract_skills.py logs input/output only; no cache_control is sent)",
        "pricing_version": "haiku-5-5_published_2026-10-06", "estimated_cost_usd": q(cost(r["model"], t_in, t_out)),
        "cost_status": "estimated (published rate x logged tokens)", "source": "reports/token_usage.csv",
        "request_id": "", "note": note})

# ---- B: per-call extraction rows (Sprint 4) ----
call_rows = [r for r in read(CALL_LOG) if r["provider"] == "anthropic"]
seen = set()
dupes = 0
for r in call_rows:
    k = (r["prompt_version"], r["posting_id"], r["called_at"])
    if k in seen:
        dupes += 1
        continue
    seen.add(k)
    sp, basis = sprint_of(r["called_at"])
    t_in, t_out = int(r["tokens_in"]), int(r["tokens_out"])
    detail.append({
        "record_id": f"call:{r['prompt_version']}:{r['posting_id']}:{r['called_at']}", "record_level": "request",
        "date_utc": r["called_at"], "sprint": sp, "sprint_basis": basis, "task": TASKS[r["prompt_version"]],
        "prompt_version": r["prompt_version"], "run_or_split": "", "posting_or_topic_id": r["posting_id"],
        "model": r["model"], "request_status": "ok", "requests": 1, "input_tokens": t_in, "output_tokens": t_out,
        "cache_creation_tokens": "", "cache_read_tokens": "",
        "cache_tokens_note": "not logged (extract_skills.py logs input/output only; no cache_control is sent)",
        "pricing_version": "haiku-5-5_published_2026-10-06", "estimated_cost_usd": q(cost(r["model"], t_in, t_out)),
        "cost_status": "estimated (published rate x logged tokens)", "source": "reports/token_calls.csv",
        "request_id": "", "note": ""})

# cross-check B against A per prompt version (Oct 30 runs)
crosscheck = []
calls_by_pv = defaultdict(lambda: [0, 0, 0])
for r in call_rows:
    c = calls_by_pv[r["prompt_version"]]
    c[0] += 1; c[1] += int(r["tokens_in"]); c[2] += int(r["tokens_out"])
runs_by_pv = defaultdict(lambda: [0, 0, 0])
for r in run_rows:
    if r["run_at"] >= PER_CALL_LOG_START:
        c = runs_by_pv[r["prompt_version"]]
        c[0] += int(r["api_calls"]); c[1] += int(r["tokens_in"]); c[2] += int(r["tokens_out"])
for pv in sorted(set(calls_by_pv) | set(runs_by_pv)):
    a, b = runs_by_pv[pv], calls_by_pv[pv]
    crosscheck.append({"prompt_version": pv, "run_log_calls": a[0], "run_log_in": a[1], "run_log_out": a[2],
                       "call_log_calls": b[0], "call_log_in": b[1], "call_log_out": b[2],
                       "match": a == b})

# ---- C: Sonnet topic naming per-request rows ----
naming_meta = []
for run in NAMING_RUNS:
    path = NAMING / run / "cost_report.csv"
    summ = json.loads((NAMING / run / "cost_summary.json").read_text(encoding="utf-8"))
    rows = read(path)
    api = [r for r in rows if r["api_call"].lower() == "true"]
    recalculated = Decimal(0)
    for r in api:
        t_in, t_out = int(r["input_tokens"] or 0), int(r["output_tokens"] or 0)
        cw, cr = int(r["cache_creation_input_tokens"] or 0), int(r["cache_read_input_tokens"] or 0)
        c = cost("claude-sonnet-5-5", t_in, t_out, cw, cr)
        recalculated += c
        assert Decimal(r["estimated_cost_usd"]) == c.quantize(Decimal("0.00000001")), r["topic_id"]
        detail.append({
            "record_id": f"call:{run}:{r['topic_id']}:{r['attempt']}", "record_level": "request",
            "date_utc": r["timestamp_utc"], "sprint": "Sprint 4",
            "sprint_basis": "run folder reports/sprint4_naming/ (Sprint 4 deliverable)", "task": TASKS["topic_naming_v1"],
            "prompt_version": r["prompt_version"], "run_or_split": run, "posting_or_topic_id": r["topic_id"],
            "model": r["served_model"], "request_status": r["request_status"], "requests": 1,
            "input_tokens": t_in, "output_tokens": t_out, "cache_creation_tokens": cw, "cache_read_tokens": cr,
            "cache_tokens_note": "logged by src/topic_naming.py from response usage",
            "pricing_version": r["pricing_version"], "estimated_cost_usd": q(c),
            "cost_status": "estimated (recorded pricing snapshot x logged tokens); matches recorded estimate",
            "source": str(path.relative_to(ROOT)), "request_id": r["request_id"],
            "note": f"retry_count={r['retry_count']}"})
    naming_meta.append({"run_id": run, "rows": len(rows), "api_requests": len(api),
                        "local_cache_hits_excluded": len(rows) - len(api),
                        "recorded_estimated_total_usd": summ["cost_usd"]["estimated_total"],
                        "recalculated_usd": q(recalculated, "0.00000001"),
                        "billed_total_recorded": summ["cost_usd"]["billed_total"],
                        "retries": summ["retries"], "error_attempts_without_usage": summ["error_attempts_without_usage"],
                        "cost_report_sha256": sha256(path)})

detail.sort(key=lambda d: d["date_utc"])

# ---- aggregates ----
def agg(key_fn):
    out = defaultdict(lambda: {"requests": 0, "ok": 0, "failed": 0, "input_tokens": 0, "output_tokens": 0,
                               "cache_creation_tokens": 0, "cache_read_tokens": 0, "cost": Decimal(0)})
    for d in detail:
        a = out[key_fn(d)]
        a["requests"] += d["requests"]
        a["ok" if d["request_status"] == "ok" else "failed"] += d["requests"]
        a["input_tokens"] += d["input_tokens"]; a["output_tokens"] += d["output_tokens"]
        a["cache_creation_tokens"] += int(d["cache_creation_tokens"] or 0)
        a["cache_read_tokens"] += int(d["cache_read_tokens"] or 0)
        a["cost"] += Decimal(d["estimated_cost_usd"])
    return out


def write_agg(name, key_name, data):
    total = sum(v["cost"] for v in data.values())
    with (OUT / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow([key_name, "requests", "successful_requests", "failed_requests", "input_tokens", "output_tokens",
                    "cache_creation_tokens", "cache_read_tokens", "estimated_cost_usd", "share_of_total",
                    "avg_cost_per_request_usd"])
        for k, v in sorted(data.items()):
            w.writerow([k, v["requests"], v["ok"], v["failed"], v["input_tokens"], v["output_tokens"],
                        v["cache_creation_tokens"], v["cache_read_tokens"], q(v["cost"]),
                        q(v["cost"] / total, "0.0001"), q(v["cost"] / v["requests"], "0.00000001")])


by_sprint = agg(lambda d: d["sprint"])
by_model = agg(lambda d: d["model"])
by_task = agg(lambda d: d["task"])
write_agg("claude_api_cost_by_sprint.csv", "sprint", by_sprint)
write_agg("claude_api_cost_by_model.csv", "model", by_model)
write_agg("claude_api_cost_by_task.csv", "task", by_task)

cols = list(detail[0].keys())
with (OUT / "claude_api_usage_detail.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(detail)

total = agg(lambda d: "all")["all"]

# cost per extracted statement: only Haiku extraction groups with a reported statement count
split = {r["posting_id"]: r["split"] for r in read(ROOT / "data/gold/gold_split.csv")}
group_cost = defaultdict(lambda: [Decimal(0), 0])
for d in detail:
    if d["model"] != "claude-haiku-5-5":
        continue
    pv = d["prompt_version"]
    key = d["run_or_split"] if d["record_level"] == "run_aggregate" else split.get(d["posting_or_topic_id"], "non_gold")
    g = group_cost[(pv, key)]
    g[0] += Decimal(d["estimated_cost_usd"]); g[1] += d["requests"]
per_statement = []
cov_cost, cov_stmts = Decimal(0), 0
for (pv, key), (c, n) in sorted(group_cost.items()):
    s_n, s_src = STATEMENTS.get((pv, key), (None, "no statement count recorded locally"))
    per_statement.append({"prompt_version": pv, "group": key, "requests": n, "estimated_cost_usd": q(c),
                          "statements": s_n, "cost_per_statement_usd": q(c / s_n, "0.00000001") if s_n else None,
                          "statement_source": s_src})
    if s_n:
        cov_cost += c; cov_stmts += s_n

haiku_cost = by_model["claude-haiku-5-5"]["cost"]
summary = {
    "total_estimated_cost_usd": q(total["cost"]),
    "total_requests": total["requests"], "successful_requests": total["ok"], "failed_requests_recorded": total["failed"],
    "input_tokens": total["input_tokens"], "output_tokens": total["output_tokens"],
    "cache_creation_tokens_recorded": total["cache_creation_tokens"], "cache_read_tokens_recorded": total["cache_read_tokens"],
    "avg_cost_per_request_usd": q(total["cost"] / total["requests"], "0.00000001"),
    "by_sprint_usd": {k: q(v["cost"]) for k, v in sorted(by_sprint.items())},
    "by_model_usd": {k: q(v["cost"]) for k, v in sorted(by_model.items())},
    "by_task_usd": {k: q(v["cost"]) for k, v in sorted(by_task.items())},
    "cost_per_extracted_statement": {
        "basis": "Haiku extraction groups whose statement count is recorded in local reports",
        "covered_cost_usd": q(cov_cost), "covered_statements": cov_stmts,
        "usd_per_statement": q(cov_cost / cov_stmts, "0.00000001"),
        "uncovered_haiku_cost_usd": q(haiku_cost - cov_cost),
        "groups": per_statement},
    "topic_naming_cost_per_topic_usd": q(by_model["claude-sonnet-5-5"]["cost"] / by_model["claude-sonnet-5-5"]["requests"], "0.00000001"),
    "confidence": {
        "confirmed_usage_tokens": "all rows: tokens copied from API usage fields logged at call time",
        "estimated": "all costs: logged tokens x published/snapshot rates; no billed amount exists locally",
        "unknown_unrecorded": [
            "extraction attempts that were billed but then failed (stop_reason != end_turn, invalid JSON) are not logged by extract_skills.py; every Claude quality report shows 50/50 postings scored and the 2,000 run recorded 0 failures, but a failed-then-re-run attempt would be missing from the logs",
            "HTTP 429/5xx retries inside call_with_retry are not logged (errors are normally not billed)",
            "cache_creation / cache_read tokens are not logged for extraction (no cache_control is sent, so expected 0)",
            "any Claude usage outside this repo (Claude Code sessions, console workbench, teammates' machines) is out of scope",
            "Claude-suggested gold labels (Sprint 2) were drafted in chat / Claude Code, not via logged API calls",
        ]},
}

sources = [RUN_LOG, CALL_LOG, SONNET_SNAPSHOT, ROOT / "data/gold/gold_split.csv"] + \
          [NAMING / r / f for r in NAMING_RUNS for f in ("cost_report.csv", "cost_summary.json", "pricing_snapshot.json")]
manifest = {
    "schema": "claude_api_cost_audit/1",
    "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "generator": "reports/api_cost_audit/build_claude_cost_audit.py",
    "api_calls_made": 0,
    "billing_reconciliation": {"status": "not_possible",
                               "reason": "no Anthropic billing / Console usage export exists in the repository; "
                                         "the Messages API returns usage but no charge. Totals are usage-based estimates, not an invoice."},
    "pricing": {m: {k: (str(v) if isinstance(v, Decimal) else v) for k, v in p.items()} for m, p in PRICING.items()},
    "pricing_conditions": ["first-party Claude API, synchronous Messages API, standard tier, global inference (no inference_geo sent)",
                           "no Batch API used (would be 50% off) - code path is messages.create only",
                           "Haiku long-context rate (>100K-token prompts) not applied: max logged per-call input is 4,182 tokens; Sprint 2 run averages ~2.4K",
                           "thinking tokens are included in usage.output_tokens and billed as output",
                           "Sonnet snapshot lists cache read $0.10/MTok while the claude-api skill table says $0.20; irrelevant here because 0 cache tokens were recorded"],
    "sources": [{"path": str(p.relative_to(ROOT)), "sha256": sha256(p)} for p in sources],
    "dedup": {"extraction_runs_from_call_log_not_run_log": "run rows with run_at >= " + PER_CALL_LOG_START,
              "exact_duplicate_call_rows_dropped": dupes,
              "topic_naming_local_cache_hits_excluded": sum(m["local_cache_hits_excluded"] for m in naming_meta),
              "ignored_identical_copies": "data/processed/sprint4_naming_*/topic_naming_v1_claude-sonnet-5-5_*/cost_report.csv (same SHA-1 as reports/ copies)",
              "skipped_zero_call_runs": [r["run_at"] for r in run_rows if int(r["api_calls"]) == 0]},
    "crosscheck_call_log_vs_run_log": crosscheck,
    "crosscheck_sprint2_report": {"reports/sprint2_final_report.md": "Haiku 2,100 calls, 4,977,448 in, 2,657,978 out",
                                  "this_audit": {k: v for k, v in agg(lambda d: d["sprint"])["Sprint 2"].items() if k != "cost"}},
    "topic_naming_runs": naming_meta,
    "outputs": ["claude_api_cost_report.md", "claude_api_usage_detail.csv", "claude_api_cost_by_sprint.csv",
                "claude_api_cost_by_model.csv", "claude_api_cost_by_task.csv", "claude_api_cost_manifest.json"],
    "summary": summary,
}
(OUT / "claude_api_cost_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
print(json.dumps({k: manifest[k] for k in ("crosscheck_call_log_vs_run_log", "crosscheck_sprint2_report", "topic_naming_runs", "dedup")}, indent=1))
print(json.dumps(summary, indent=1))
