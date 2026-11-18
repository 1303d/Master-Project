"""Small Batch-API helper for the final Sprint 3-4 iteration (same caching and spend logic as scripts/sprint4_3s.py).

run(system, payloads, schema, cache_dir, run_id, max_usd, dry_run, check) -> {custom_id: answer or None}
  payloads: {custom_id: JSON-able user payload}. One request per payload (claude-sonnet-5-5, effort medium, strict
  JSON schema, system prompt cached). Cache file = sha256(model | prompt sha | settings | payload). Projected cost
  is printed first; stops if over max_usd or over the $25 spend stop. check(answer, payload) -> bool.
"""
import hashlib, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import spend_tracker as S  # noqa: E402

MODEL, EFFORT, MAX_TOKENS = "claude-sonnet-5-5", "medium", 16000
USAGE = {}  # custom_id -> cached usage (filled by run)


def params(system, payload, schema):
    return {"model": MODEL, "max_tokens": MAX_TOKENS,
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": schema}}}


def key(system, payload, schema):
    settings = {"effort": EFFORT, "max_tokens": MAX_TOKENS, "schema": schema, "batch": True}
    raw = "|".join([MODEL, hashlib.sha256(system.encode()).hexdigest(), json.dumps(settings, sort_keys=True),
                    json.dumps(payload, ensure_ascii=False, sort_keys=True)])
    return hashlib.sha256(raw.encode()).hexdigest()


def projected(client, system, todo, schema, out_guess=3000, sample=5):
    """Counts input tokens for up to `sample` requests and extrapolates (count_tokens is free)."""
    if not todo:
        return 0.0
    step = max(1, len(todo) // sample)
    n_in = [client.messages.count_tokens(**{k: v for k, v in params(system, p, schema).items() if k != "max_tokens"})
            .input_tokens for _, p in todo[::step][:sample]]
    per = sum(S.cost(MODEL, {"input_tokens": n, "cache_write_5m": 0, "cache_write_1h": 0, "cache_read": 0,
                             "output_tokens": out_guess}, batch=True) for n in n_in) / len(n_in)
    return per * len(todo)


def run(system, payloads, schema, cache_dir, run_id, max_usd, dry_run=False, check=lambda a, p: True, out_guess=3000,
        limit=None):
    """limit: submit only the first `limit` uncached requests (first chunk)."""
    from env_file import load
    load()
    import anthropic
    client = anthropic.Anthropic()
    cache_dir = Path(cache_dir)
    todo = [(c, p) for c, p in payloads.items() if not (cache_dir / f"{key(system, p, schema)}.json").exists()]
    proj = projected(client, system, todo, schema, out_guess)
    print(f"{run_id}: {len(payloads)} requests, {len(todo)} not cached; projected cost (Batch API, "
          f"{out_guess} output tokens/request): ${proj:.4f}", flush=True)
    if todo:
        S.check_budget(proj)
        if proj > max_usd:
            sys.exit(f"STOP: projected cost ${proj:.4f} is over ${max_usd} (go rule).")
    if dry_run:
        return None
    todo = todo[:limit] if limit else todo
    if todo:
        from anthropic.types.messages.batch_create_params import Request
        b = client.messages.batches.create(requests=[Request(custom_id=c, params=params(system, p, schema))
                                                     for c, p in todo])
        print(f"submitted {b.id}", flush=True)
        while client.messages.batches.retrieve(b.id).processing_status != "ended":
            time.sleep(30)
        by_id = dict(todo)
        cache_dir.mkdir(parents=True, exist_ok=True)
        for r in client.messages.batches.results(b.id):
            if r.result.type != "succeeded":
                print(f"  {r.custom_id}: {r.result.type}")
                continue
            m = r.result.message
            S.record(run_id, MODEL, r.custom_id, m.usage, batch=True)
            ans = json.loads(next(x.text for x in m.content if x.type == "text"))
            if m.stop_reason != "end_turn" or not check(ans, by_id[r.custom_id]):
                print(f"  {r.custom_id}: invalid answer ({m.stop_reason})")
                continue
            (cache_dir / f"{key(system, by_id[r.custom_id], schema)}.json").write_text(json.dumps(
                {"batch_id": b.id, "custom_id": r.custom_id, "model": MODEL, "usage": S.split_usage(m.usage),
                 "output": ans}, ensure_ascii=False, indent=1), encoding="utf-8")
        S.write_md()
    out = {}
    for c, p in payloads.items():
        f = cache_dir / f"{key(system, p, schema)}.json"
        d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
        out[c] = d["output"] if d else None
        if d:
            USAGE[c] = d["usage"]
    print(f"{run_id}: {sum(v is not None for v in out.values())}/{len(out)} answers", flush=True)
    return out
