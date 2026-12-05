"""eval180 Step 3/4: run a frozen prompt on the dev postings with Claude via the Message Batches API.

  python scripts/claude_batch_eval.py submit  --prompt v8 --model claude-sonnet-5-5 --first 10
  python scripts/claude_batch_eval.py status  --prompt v8 --model claude-sonnet-5-5
  python scripts/claude_batch_eval.py collect --prompt v8 --model claude-sonnet-5-5

Same request for every prompt/model (only prompt or model changes):
  system = prompt file (cache_control ephemeral, 5 min), user = masked posting text (data/eval/dev_150.csv),
  output_config = strict JSON schema (typed: skill / knowledge / tool, as the v8 dev runs) + effort (default medium),
  max_tokens 16000, thinking = model default (adaptive). temperature: not settable on these models (SDK 1.16 has no
  temperature parameter; the API rejects it on the 5.5 models), so it is recorded as "not settable".
Guards: refuses eval180 surprise postings (except with --allow-surprise, the one final run) and old-gold test
  postings. Never reads the Lightcast files.
Disk cache: cache/anthropic/<key>.json, key = model + prompt + call settings + text (extract_skills.cache_key);
  postings already cached are not resubmitted. Each response's usage goes to the spend ledger (spend_tracker.py).
Outputs: data/eval/runs/<prompt>_<model>_<start date>/ in the extract_skills format (statements, typed,
  extraction_postings) + batches.json (batch ids per submission) + run.json (all settings).
"""
import argparse, hashlib, json, sys
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import extract_skills as X  # noqa: E402  (schema, validation, cache key, output writer)
import spend_tracker as S  # noqa: E402

E = ROOT / "data" / "eval"
DEV = E / "dev_150.csv"
SURPRISE = E / "surprise_30.csv"
BATCH_RUNS = ROOT / "data" / "batch" / "runs"
PROMPTS = {"v8": ROOT / "prompts" / "skill_extraction_v8.txt", "v9": ROOT / "prompts" / "skill_extraction_v9.txt",
           "v9a": ROOT / "prompts" / "skill_extraction_v9a.txt"}
TYPES = ["skill", "knowledge", "tool"]
MAX_TOKENS = 16000
CACHE = ROOT / "cache" / "anthropic"
TASK_RUN_PREFIX = "task_extraction"   # ledger run_id prefix of scripts/extract_tasks.py (excluded from est_out)
EST_OUT_FIRST = 2500  # output tokens per posting guessed for the first block (thinking + JSON); later: measured


def setup(a):
    X.use_typed_schema(TYPES)
    system = PROMPTS[a.prompt].read_text(encoding="utf-8")
    settings = {**X.call_settings("anthropic", a.model, True), "effort": a.effort, "batch": True,
                "system_cache_control": "ephemeral_5m", "max_tokens": MAX_TOKENS, "thinking": "model default (adaptive)",
                "structured_output": "json_schema strict"}
    if a.repeat:  # noise check: same request, new cache key and own run folder ("<prompt>_repeat<N>")
        settings["repeat"] = a.repeat
    prompt_sha = hashlib.sha256(system.encode()).hexdigest()
    label = f"{a.prompt}_repeat{a.repeat}" if a.repeat else a.prompt
    if a.allow_surprise:
        label = f"surprise_{label}"
    runs = E / "runs"
    if a.tag:  # production batch: own folder tree (data/batch/runs/<tag>_<prompt>_<model>_<date>)
        label, runs = f"{a.tag}_{label}", BATCH_RUNS
    found = sorted(runs.glob(f"{label}_{a.model}_*"))
    run_dir = found[0] if found else runs / f"{label}_{a.model}_{date.today()}"
    return system, settings, prompt_sha, run_dir


def load_posts(a):
    if a.allow_surprise:  # final run only: the 30 surprise postings, masked as in the labelling workbooks
        from gold_tool import hide_contacts
        posts = pd.read_csv(SURPRISE, encoding="utf-8-sig")
        if set(posts.posting_id) != set(X.surprise_ids()) or posts.posting_id.isin(X.test_ids()).any():
            sys.exit("surprise_30.csv != the frozen surprise IDs: refusing.")
        posts["description"] = posts.description.map(hide_contacts)
        return posts
    f = a.postings or DEV
    posts = pd.read_csv(f, encoding="utf-8-sig")
    bad = posts.posting_id.isin(X.surprise_ids()) | posts.posting_id.isin(X.test_ids())
    if bad.any():
        sys.exit(f"{bad.sum()} surprise/test postings in {f}: refusing.")
    if a.chunk:  # chunk k of N, in file order
        size = -(-len(posts) // a.chunks)
        posts = posts.iloc[(a.chunk - 1) * size:a.chunk * size]
    return posts


def noise_sample(posts, n, seed):
    """n dev postings for a noise repeat: n/3 per sector (seed), so per-sector noise is balanced."""
    k = n // posts.sector.nunique()
    return pd.concat(g.sample(n=k, random_state=seed) for _, g in posts.groupby("sector"))


def key_for(a, system, settings, prompt_sha, text):
    return X.cache_key(a.model, prompt_sha, settings, text)


def params(a, system, text):
    return {"model": a.model, "max_tokens": MAX_TOKENS,
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": text}],
            "output_config": {"effort": a.effort,
                              "format": {"type": "json_schema", "schema": X.AnthropicBackend.strict()}}}


def est_out(model):
    """Measured mean output tokens per response for this model (ledger), else the first-block guess.
    Skill-extraction responses only: task-extraction rows (run_id task_extraction_*) also use li_ posting ids."""
    rs = [r for r in S.rows() if r["model"] == model and r["batch"] == "True" and r["posting_id"].startswith("li_")
          and not r["run_id"].startswith(TASK_RUN_PREFIX)]
    return sum(int(r["output_tokens"]) for r in rs) / len(rs) if rs else EST_OUT_FIRST


def submit(a, client):
    system, settings, prompt_sha, run_dir = setup(a)
    posts = load_posts(a)
    if a.first:
        posts = posts.head(a.first)
    if a.sample:
        posts = noise_sample(posts, a.sample, a.seed)
    batches_f = run_dir / "batches.json"
    batches = json.loads(batches_f.read_text()) if batches_f.exists() else []
    pending = {pid for b in batches if b["status"] != "collected" for pid in b["posting_ids"]}
    todo = [p for p in posts.itertuples()
            if not (CACHE / f"{key_for(a, system, settings, prompt_sha, p.description)}.json").exists()
            and p.posting_id not in pending]
    if not todo:
        print("nothing to submit: every posting is cached or already in a pending batch")
        return
    # projected cost: exact input tokens (free count_tokens endpoint) + measured or guessed output tokens
    n_in = [client.messages.count_tokens(**{k: v for k, v in params(a, system, p.description).items()
                                             if k != "max_tokens"}).input_tokens for p in todo]
    sys_tok = client.messages.count_tokens(model=a.model, system=system,
                                           messages=[{"role": "user", "content": "x"}]).input_tokens
    out_tok = est_out(a.model)
    # worst case for caching: no cache hits at all (each request pays a cache write on the system prompt)
    # per posting (Haiku's >100K-token price tier applies per request, not to the batch total)
    projected = sum(S.cost(a.model, {"input_tokens": n - sys_tok, "cache_write_5m": sys_tok, "cache_write_1h": 0,
                                     "cache_read": 0, "output_tokens": int(out_tok)}, batch=True) for n in n_in)
    print(f"{a.prompt} on {a.model}: {len(todo)} postings, input ~{sum(n_in):,} tokens (system {sys_tok:,} each), "
          f"output ~{out_tok:,.0f}/posting ({'measured' if out_tok != EST_OUT_FIRST else 'guess'})")
    print(f"projected cost (Batch API, no cache hits assumed): ${projected:.4f}  (${projected / len(todo):.5f}/posting)")
    # pending = projected cost of batches submitted but not yet collected (any run), so they count too
    pending_usd = sum(b.get("projected_usd", 0) for f in [*(E / "runs").glob("*/batches.json"), *BATCH_RUNS.glob("*/batches.json")]
                      for b in json.loads(f.read_text()) if b["status"] != "collected")
    print(f"pending (submitted, not collected): ${pending_usd:.4f}")
    S.check_budget(projected + pending_usd, a.continue_over_budget)
    if a.dry_run:
        return
    from anthropic.types.messages.batch_create_params import Request
    reqs = [Request(custom_id=p.posting_id, params=params(a, system, p.description)) for p in todo]
    b = client.messages.batches.create(requests=reqs)
    run_dir.mkdir(parents=True, exist_ok=True)
    batches.append({"batch_id": b.id, "submitted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "posting_ids": [p.posting_id for p in todo], "status": "submitted",
                    "projected_usd": round(projected, 4)})
    batches_f.write_text(json.dumps(batches, indent=1))
    (run_dir / "run.json").write_text(json.dumps(
        {"prompt": PROMPTS[a.prompt].name, "prompt_sha256": prompt_sha, "model": a.model, "provider": "anthropic",
         "api": "Message Batches", "temperature": "not settable", "settings": settings, "postings_file": (SURPRISE if a.allow_surprise else a.postings or DEV).name,
         "contacts_masked": True, "types_scored": TYPES}, indent=1))
    print(f"submitted batch {b.id} ({len(todo)} requests) -> {batches_f}")


def collect(a, client):
    a.chunk = 0  # collect every submitted chunk of this run
    system, settings, prompt_sha, run_dir = setup(a)
    posts = load_posts(a).set_index("posting_id")
    batches_f = run_dir / "batches.json"
    batches = json.loads(batches_f.read_text()) if batches_f.exists() else []
    run_id = run_dir.name
    for b in batches:
        if b["status"] == "collected":
            continue
        info = client.messages.batches.retrieve(b["batch_id"])
        print(f"{b['batch_id']}: {info.processing_status} {info.request_counts}")
        if info.processing_status != "ended":
            continue
        failed = []
        for r in client.messages.batches.results(b["batch_id"]):
            pid = r.custom_id
            if r.result.type != "succeeded":
                failed.append(f"{pid}: {r.result.type}")
                continue
            m = r.result.message
            S.record(run_id, a.model, pid, m.usage, batch=True)  # billed even if the answer is unusable
            X.log_call("anthropic", a.model, PROMPTS[a.prompt].stem, pid, m.usage.input_tokens, m.usage.output_tokens)
            try:
                if m.stop_reason != "end_turn":
                    raise ValueError(f"stop_reason {m.stop_reason}")
                out = json.loads(next(x.text for x in m.content if x.type == "text"))
                X.validate_output(out)
            except (ValueError, StopIteration) as e:
                failed.append(f"{pid}: {str(e)[:80]}")
                continue
            text = posts.loc[pid, "description"]
            CACHE.mkdir(parents=True, exist_ok=True)
            (CACHE / f"{key_for(a, system, settings, prompt_sha, text)}.json").write_text(json.dumps(
                {"posting_id": pid, "provider": "anthropic", "model": a.model, "prompt_version": PROMPTS[a.prompt].stem,
                 "prompt_sha256": prompt_sha, "settings": settings, "tokens_in": m.usage.input_tokens,
                 "tokens_out": m.usage.output_tokens, "usage": S.split_usage(m.usage), "batch_id": b["batch_id"],
                 "message_id": m.id, "output": out}, ensure_ascii=False, indent=1), encoding="utf-8")
        b["status"], b["failed"] = "collected", failed
        print(f"  collected; failed {len(failed)}: {failed[:5]}")
    batches_f.write_text(json.dumps(batches, indent=1))
    write_run(a, system, settings, prompt_sha, run_dir)
    S.write_md()


def write_run(a, system, settings, prompt_sha, run_dir):
    """Rebuild the run's statement files from the disk cache for every submitted posting (extract_skills format)."""
    posts = load_posts(a)
    batches = json.loads((run_dir / "batches.json").read_text())
    ids = [pid for b in batches for pid in b["posting_ids"]]
    posts = posts[posts.posting_id.isin(ids)]
    rows, done, failed = [], [], []
    for p in posts.itertuples():
        f = CACHE / f"{key_for(a, system, settings, prompt_sha, p.description)}.json"
        if not f.exists():
            failed.append(p.posting_id)
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        skills, _ = X.validate_output(d["output"])
        done.append({"posting_id": p.posting_id, "status": "done", "n_skills": len(skills),
                     "tokens_in": d["tokens_in"], "tokens_out": d["tokens_out"]})
        low = p.description.lower()
        rows += [{"statement_id": f"{p.posting_id}:skill:{i}", "posting_id": p.posting_id, "skill": s["skill"],
                  "evidence": s["evidence"], "evidence_in_text": bool(s["evidence"]) and s["evidence"].lower() in low,
                  "provider": "anthropic", "model": a.model, "prompt_version": PROMPTS[a.prompt].stem, "type": s["type"]}
                 for i, s in enumerate(skills, 1)]
    X.PROCESSED = run_dir
    X.write_outputs(SimpleNamespace(tag=f"{a.tag or 'eval180dev'}_{a.prompt}", typed=True), a.model, PROMPTS[a.prompt].stem,
                    posts, rows, done, failed, 0, 0, 0, "anthropic")
    print(f"{run_dir.name}: {len(done)} done, {len(failed)} not done (failed or pending), {len(rows)} items")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["submit", "status", "collect"])
    ap.add_argument("--prompt", choices=PROMPTS, required=True)
    ap.add_argument("--model", choices=list(S.PRICES), required=True)
    ap.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--first", type=int, default=None, help="only the first N dev postings (N=10 for block 1)")
    ap.add_argument("--sample", type=int, default=None, help="noise repeat: N dev postings, N/3 per sector")
    ap.add_argument("--seed", type=int, default=3, help="seed for --sample")
    ap.add_argument("--postings", type=Path, default=None, help="postings CSV instead of dev_150 (production batch)")
    ap.add_argument("--tag", default="", help="run-folder prefix for a production batch (outputs in data/batch/runs/)")
    ap.add_argument("--chunk", type=int, default=0, help="submit only chunk K of --chunks (file order)")
    ap.add_argument("--chunks", type=int, default=4)
    ap.add_argument("--dry-run", action="store_true", help="print the projected cost, do not submit")
    ap.add_argument("--repeat", type=int, default=0, help="noise check: rerun the same requests as repeat N")
    ap.add_argument("--continue-over-budget", action="store_true", help="only after Dhanush says continue")
    ap.add_argument("--allow-surprise", action="store_true",
                    help="final run only (Dhanush said 'final run'): the 30 surprise postings, run folder surprise_<prompt>_*")
    a = ap.parse_args()
    if a.allow_surprise and (a.postings or a.tag or a.first or a.sample or a.repeat or a.chunk):
        ap.error("--allow-surprise runs the 30 surprise postings as they are: no --postings/--tag/--first/--sample/--repeat/--chunk")
    from env_file import load as load_env
    load_env()
    import anthropic
    client = anthropic.Anthropic()
    if a.action == "submit":
        submit(a, client)
    elif a.action == "collect":
        collect(a, client)
    else:
        _, _, _, run_dir = setup(a)
        f = run_dir / "batches.json"
        for b in (json.loads(f.read_text()) if f.exists() else []):
            info = client.messages.batches.retrieve(b["batch_id"])
            print(b["batch_id"], b["status"], info.processing_status, info.request_counts)


if __name__ == "__main__":
    main()
