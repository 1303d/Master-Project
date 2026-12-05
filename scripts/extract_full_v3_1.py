"""Full task extraction with the FROZEN v3.1 config on batch3s_2000.csv, plus a stability subset (2026-12-03).

  python scripts/extract_full_v3_1.py freeze        # write data/task_extraction/extraction_v3_1_manifest.json (once)
  python scripts/extract_full_v3_1.py verify        # hashes + frozen values; every live step runs it first
  python scripts/extract_full_v3_1.py dry-run       # FREE: projected cost from round-2 actual Sonnet cost
  python scripts/extract_full_v3_1.py run [--live]  # resumable step: collect, retry incomplete once, submit next chunk
  python scripts/extract_full_v3_1.py stability [--live]   # 100 postings (seed 20261204, not E01-E25), 2nd submission
  python scripts/extract_full_v3_1.py report        # cost, statuses, tasks per posting by sector, flags, agreement

Frozen config (manifest): prompt v3.1, claude-sonnet-5-5, max_tokens 8,000, effort medium, batch settings
(extract_tasks_v3.settings2), gate_v3.1 (src/task_extraction_v3.py), completeness + one retry
(src/task_completeness.py), batch runner. This script is the orchestration around it (not hashed): run folders,
chunks, the job cap, quarantine routing, the credit-error stop and the reports.

Spend: key2 ledger. Job cap $30 (JOB_CAP, not overridable) = spend + open reservations of THIS job's run ids + new.
A worst-case reservation per request = input at the cache-write rate (input tokens bounded by chars / 2, offline, no
count_tokens calls) + MAX_TOKENS output, batch 50%. Chunks of <= CHUNK requests, as many as fit under the cap.
Out of credit (create refused with a credit / billing error): the intent is abandoned (a refused create made no
batch), "credit exhausted - inform TA" is printed and the script stops with exit code 3.
E14-E25 (held-out test postings) are sent through their own runner under data/quarantine and sealed
(src/task_quarantine.py); they never reach task_statements.csv. Surprise-30 ids are refused.
"""
from __future__ import annotations

import argparse, datetime as dt, hashlib, json, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import batch_runner as BR  # noqa: E402
import extract_tasks_v3 as V  # noqa: E402
import spend_keys as K  # noqa: E402
import spend_tracker as S  # noqa: E402
import task_completeness as TC  # noqa: E402
import task_extraction_v3 as TE3  # noqa: E402
import task_quarantine as Q  # noqa: E402
import task_scoring_v3 as SV  # noqa: E402

MANIFEST = ROOT / "data/task_extraction/extraction_v3_1_manifest.json"
FROZEN_FILES = ("prompts/task_extraction_v3_1.txt", "src/task_extraction_v3.py", "src/task_completeness.py",
                "src/task_extraction.py", "src/batch_runner.py", "scripts/extract_tasks_v3.py")
FROZEN_NOTE = "completeness thresholds set while round-1 results were visible; validated on the stability subset"
# v3.1.1 (2026-12-05) = v3.1 with the completeness retry switched off; the completeness flag is kept as a review label.
# Why: the retry fixed 1 of 102 flagged postings in the full run (and 1 of 8 in the stability subset), and the
# 20-posting diagnosis found 18/20 counter_overcount (reports/task_taxonomy/tasks_v1/completeness_diag_result.json).
MANIFEST_3_1_1 = ROOT / "data/task_extraction/extraction_v3_1_1_manifest.json"
NOTE_3_1_1 = ("v3.1 with the completeness retry off; the flag (needs_review) is kept as a review label only. "
              "Diagnosis 2026-12-05: 18/20 sampled needs_review postings = counter_overcount. " + FROZEN_NOTE)
VERSIONS = {"v3.1": {"manifest": MANIFEST, "note": FROZEN_NOTE, "retry": True},
            "v3.1.1": {"manifest": MANIFEST_3_1_1, "note": NOTE_3_1_1, "retry": False}}
ACTIVE = "v3.1.1"                    # the config any future live step uses (nothing is re-run on 2026-12-05)
MODEL = V.MODELS["sonnet"]
KEY = "key2"
JOB_CAP = 30.0
CHUNK = 250
CHARS_PER_TOKEN_BOUND = 2.0        # worst-case input tokens = chars / 2 (real text is ~3.5-4 chars per token)
SET = "full2000"
STAB_SEED, STAB_N = 20261204, 100
POSTINGS = V.MAIN_POSTINGS
EVAL25 = ROOT / "data/task_extraction/eval_25.csv"
OUT = ROOT / "reports/task_extraction_v3/full2000"
CREDIT_MSG = "credit exhausted - inform TA"


def run_id(rep: int, attempt: int = 1) -> str:
    return f"task_extraction_v3_1_{SET}_rep{rep}" + ("_retry" if attempt == 2 else "")


JOB_RUN_IDS = [run_id(r, a) for r in (1, 2) for a in (1, 2)]


# ---------------------------------------------------------------- freeze / verify
def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def frozen_values(version: str = "v3.1") -> dict:
    v = _values_3_1()
    if version == "v3.1.1":
        v = {"config_version": "v3.1.1", "based_on": "v3.1", **v, "retry_enabled": False,
             "retry": "off: an incomplete posting is not re-sent; it is marked needs_review (a review label only)"}
    return v


def _values_3_1() -> dict:
    return {"prompt_version": TE3.PROMPT_VERSION_3_1, "gate_version": TE3.GATE_VERSION_3_1, "model": MODEL,
            "max_tokens": V.MAX_TOKENS, "effort": V.EFFORT, "schema_sha256": BR.schema_sha256(TE3.SCHEMA),
            "settings_rep1": V.settings2(1), "settings_rep1_retry": V.settings2(1, 2), "settings_rep2": V.settings2(2),
            "settings_rep2_retry": V.settings2(2, 2),
            "completeness": {"ratio": TC.RATIO, "min_duty_sentences": TC.MIN_DUTY, "also_incomplete":
                             ["stop_reason != end_turn", "JSON cut off", "no answer (errored / expired)"]},
            "retry": "one automatic retry per incomplete posting (same request, cache key + attempt 2); the retry is "
                     "used if it is complete, else the posting is needs_review (the answered attempt with more tasks)",
            "verb_not_in_evidence": {"r19_frame_verb_lemmas": sorted(TE3.R19_FRAME_VERBS)},
            "request": {"batch": True, "system_cache_control": "ephemeral (5 min)", "thinking": "model default "
                        "(adaptive)", "temperature": "not sent", "structured_output": "json_schema strict"}}


def freeze(manifest: Path = MANIFEST, root: Path = ROOT, version: str = "v3.1") -> dict:
    if manifest.exists():
        sys.exit(f"STOP: {manifest} exists; a frozen manifest is never overwritten (new version = new file)")
    m = {"frozen": dt.date.today().isoformat(), "note": VERSIONS[version]["note"],
         "files_sha256": {f: sha(root / f) for f in FROZEN_FILES}, **frozen_values(version)}
    manifest.write_bytes((json.dumps(m, indent=2) + "\n").encode("utf-8"))
    return m


def verify(manifest: Path = MANIFEST, root: Path = ROOT, version: str = "v3.1") -> list[str]:
    if not manifest.exists():
        return [f"no manifest {manifest}: extraction {version} is not frozen"]
    m = json.loads(manifest.read_text(encoding="utf-8"))
    bad = [f"{f}: sha256 differs from the manifest" for f, h in m["files_sha256"].items() if sha(root / f) != h]
    bad += [f"frozen value {k} differs" for k, v in frozen_values(version).items()
            if m.get(k) != json.loads(json.dumps(v))]
    return bad


def require_frozen():
    bad = verify(VERSIONS[ACTIVE]["manifest"], ROOT, ACTIVE)
    if bad:
        sys.exit("STOP: frozen config check failed: " + "; ".join(bad))


# ---------------------------------------------------------------- postings
def postings() -> pd.DataFrame:
    p = pd.read_csv(POSTINGS, encoding="utf-8-sig", keep_default_na=False, dtype=str)[
        ["posting_id", "sector", "description"]]
    if len(p) != 2000 or p.posting_id.duplicated().any():
        sys.exit(f"STOP: {POSTINGS} has {len(p)} rows / duplicate ids; expected 2,000 unique")
    surprise = set(pd.read_csv(Q.SURPRISE, dtype=str, encoding="utf-8-sig").posting_id)
    if set(p.posting_id) & surprise:
        sys.exit("STOP: surprise-30 postings in the full set; not approved")
    return p


def eval_ids() -> list[str]:
    return pd.read_csv(EVAL25, dtype=str).posting_id.tolist()


def held_ids() -> set[str]:
    """E14-E25: run, but sealed."""
    return set(Q.test_posting_ids(eval_ids()))


def stability_ids(p: pd.DataFrame) -> list[str]:
    pool = sorted(set(p.posting_id) - set(eval_ids()))
    rng = np.random.default_rng(STAB_SEED)
    return sorted(rng.choice(pool, STAB_N, replace=False).tolist())


# ---------------------------------------------------------------- runners and spend
def runner(rep: int, attempt: int = 1, quarantine: bool = False, runs: Path = V.RUNS,
           cache: Path = V.CACHE) -> BR.BatchRunner:
    if quarantine:
        runs, cache = Q.QUARANTINE_ROOT / "runs", Q.QUARANTINE_ROOT / "cache"
    name = f"tasks_v3_1_{MODEL}_{SET}_rep{rep}" + ("_retry" if attempt == 2 else "")
    return BR.BatchRunner(runs / name, cache, MODEL, V.PROMPT_3_1.read_text(encoding="utf-8"), TE3.SCHEMA,
                          V.settings2(rep, attempt), V.MAX_TOKENS, V.EFFORT,
                          check=lambda ans, c: TE3.schema_problem(ans))


def job_runners() -> list[BR.BatchRunner]:
    return [runner(r, a, q) for r in (1, 2) for a in (1, 2) for q in (False, True)]


def worst_usd(R: BR.BatchRunner, text: str) -> float:
    return S.cost(MODEL, {"input_tokens": 0, "cache_write_5m": (len(R.system) + len(text)) / CHARS_PER_TOKEN_BOUND,
                          "cache_write_1h": 0, "cache_read": 0, "output_tokens": V.MAX_TOKENS}, batch=True)


def room() -> dict:
    """Call with K.lock(KEY) held: job spend, open reservations, and what is left under JOB_CAP."""
    rec = K.recorded_event_ids(KEY)
    spent = K.spent(KEY, set(JOB_RUN_IDS))
    pend = sum(BR.pending_usd(R.state(), rec) for R in job_runners())
    return {"spent": spent, "pending": pend, "left": JOB_CAP - spent - pend, "key2_total": K.spent(KEY)}


def is_credit_error(e: BaseException) -> bool:
    s = f"{type(e).__name__} {e}".lower()
    return getattr(e, "status_code", None) in (400, 402, 403) and any(
        w in s for w in ("credit balance", "credit_balance", "billing", "insufficient credit", "out of credit"))


def credit_stop(where: str):
    print(f"{CREDIT_MSG} ({where})")
    sys.exit(3)


def submit(client, R: BR.BatchRunner, req: dict, ids: list[str], limit: int = CHUNK) -> str | None:
    """Reserve as many of ids (in order, <= limit) as fit under JOB_CAP, then send one batch."""
    R.lock()
    try:
        R.resolve_intents(None)
        failed = {f["custom_id"] for f in R.failures()}
        todo = [c for c in R.plan({c: req[c] for c in ids})["todo"] if c not in failed]
        if not todo:
            return None
        with K.lock(KEY):
            r = room()
            take, tot = [], 0.0
            for c in todo[:limit]:
                w = worst_usd(R, req[c])
                if tot + w > r["left"] + 1e-12:
                    break
                take.append(c)
                tot += w
            print(f"{R.run_dir.name}: job spent ${r['spent']:.4f} + pending ${r['pending']:.4f}; new {len(take)} "
                  f"requests worst ${tot:.4f} (cap ${JOB_CAP:.0f}); key2 recorded ${r['key2_total']:.4f}")
            if not take:
                print("nothing fits under the job cap until open batches are collected")
                return None
            intent = R.reserve({c: req[c] for c in take}, take, {c: worst_usd(R, req[c]) for c in take})
        try:
            bid = R.send(client, intent, {c: req[c] for c in take})
        except Exception as e:
            if is_credit_error(e):
                R.resolve_intents("abandon")            # a refused create made no batch
                credit_stop(f"batch create refused: {str(e)[:200]}")
            raise
        print(f"submitted {bid} ({len(take)} requests)")
        return bid
    finally:
        R.unlock()


def collect(client, R: BR.BatchRunner, req: dict, rep: int, attempt: int):
    R.lock()
    try:
        before = len(R.failures())
        rid = run_id(rep, attempt)
        print(R.run_dir.name, R.collect(client, req, lambda c, u, eid: K.record(KEY, rid, MODEL, c, u, eid)))
        new = R.failures()[before:]
    finally:
        R.unlock()
    if any(is_credit_error(NS_err(f.get("raw", ""))) for f in new if f.get("kind") == "not_succeeded"):
        credit_stop(f"{R.run_dir.name}: results errored with a credit / billing error")


class NS_err(Exception):
    """A failure's stored error text, checked like an API error (errored results carry no status code)."""

    def __init__(self, raw):
        super().__init__(raw)
        self.status_code = 400


def step(client, rep: int, ids: list[str], p: pd.DataFrame, live: bool, chunk: int = CHUNK):
    """One resumable step for one replicate over ids: open and quarantined postings use separate runners."""
    held = held_ids()
    req = dict(zip(p.posting_id, p.description))
    for q in (False, True):
        part = [c for c in ids if (c in held) == q]
        if not part:
            continue
        R1, R2 = runner(rep, 1, q), runner(rep, 2, q)
        sub = p[p.posting_id.isin(part)]
        if live:
            collect(client, R1, req, rep, 1)
            collect(client, R2, req, rep, 2)
            retry = V.retry_ids(R2, V.attempts(R1, R2, sub), req) if VERSIONS[ACTIVE]["retry"] else []
            if retry:
                print(f"retry ({len(retry)} incomplete first answers)")
                submit(client, R2, req, retry, limit=len(retry))
            submit(client, R1, req, part, limit=chunk)
        else:
            pl = R1.plan({c: req[c] for c in part})
            print(R1.run_dir.name, {k: len(v) for k, v in pl.items()})


# ---------------------------------------------------------------- assemble
def assemble(rep: int, ids: list[str], p: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Like extract_tasks_v3.assemble2, over open + quarantined runners. Held-out rows are sealed, never written."""
    held = held_ids()
    sub = p[p.posting_id.isin(ids)]
    texts = dict(zip(sub.posting_id, sub.description))
    rows, status = [], []
    for q in (False, True):
        part = sub[sub.posting_id.isin(held) == q]
        if part.empty:
            continue
        R1, R2 = runner(rep, 1, q), runner(rep, 2, q)
        for pid, (nd, first, retry) in V.attempts(R1, R2, part).items():
            use, comp = TC.choose(first, retry)
            for name, st, R in (("first", first, R1), ("retry", retry, R2)):
                if st is None or st.get("output") is None:
                    continue
                c = R.cached(texts[pid]) or {}
                g = TE3.gate(pid, texts[pid], st["output"], prompt_version=TE3.PROMPT_VERSION_3_1)
                rows += [{**x, "model": MODEL, "batch_id": c.get("batch_id", ""), "request_custom_id": pid,
                          "attempt": name, "used": name == use} for x in g]
            out = ({"first": first, "retry": retry}.get(use) or {}).get("output") or {}
            status.append({"posting_id": pid, "status": comp, "duty_sentences": nd, "used_attempt": use or "",
                           "first_n_tasks": None if first is None else first["n_tasks"],
                           "first_reasons": "" if first is None else ";".join(first["reasons"]),
                           "retry_sent": retry is not None, "retry_n_tasks": None if retry is None else retry["n_tasks"],
                           "retry_reasons": "" if retry is None else ";".join(retry["reasons"]),
                           "no_answer": first is not None and first["output"] is None and
                                        (retry is None or retry["output"] is None),
                           "no_tasks": out.get("no_tasks"), "posting_flags": ";".join(
                               TE3.posting_flags(out) + (["needs_review"] if comp == "needs_review" else []))})
    ts_all = pd.DataFrame(rows, columns=TE3.ROW_COLUMNS + ["model", "batch_id", "request_custom_id", "attempt", "used"])
    sd = pd.DataFrame(status)
    ts_all, ts_q = Q.split(ts_all, held)
    if len(sd):
        sd, _ = Q.split(sd, held)
    d = runner(rep).run_dir
    Q.seal(ts_q, d.name, root=Q.QUARANTINE_ROOT)
    d.mkdir(parents=True, exist_ok=True)
    ts = ts_all[ts_all.used.astype(bool)]
    ts_all.to_csv(d / "task_statements_all.csv", index=False)
    ts.to_csv(d / "task_statements.csv", index=False)
    sd.to_csv(d / "posting_status.csv", index=False)
    print(f"assembled rep{rep}: postings {sd.status.value_counts().to_dict() if len(sd) else {}}; rows used "
          f"{len(ts)} of {len(ts_all)}; sealed {len(ts_q)} held-out rows -> {d}")
    return ts, sd


# ---------------------------------------------------------------- commands
def cmd_freeze(a):
    print(json.dumps(freeze(VERSIONS[a.version]["manifest"], ROOT, a.version), indent=1))


def cmd_verify(a):
    bad = verify(VERSIONS[a.version]["manifest"], ROOT, a.version)
    print(f"extraction {a.version} frozen config: " + ("OK" if not bad else "PROBLEMS: " + "; ".join(bad)))
    sys.exit(1 if bad else 0)


def dry_run(p: pd.DataFrame, ledger: list[dict], cached_ids: set[str], stab: list[str], ratio_retry: float) -> dict:
    """Projection from round-2 ACTUAL Sonnet cost (key2 ledger): USD per posting char x each posting's chars."""
    r2 = {V.run_id2("sonnet", r, a) for r in (1, 2) for a in (1, 2)}
    rows = [r for r in ledger if r["run_id"] in r2]
    tp = V.tuning_postings()
    chars_r2 = sum(len(tp.set_index("posting_id").description[r["posting_id"]]) for r in rows)
    usd_r2 = sum(float(r["usd"]) for r in rows)
    per_char = usd_r2 / chars_r2
    L = p.set_index("posting_id").description.str.len()
    first = float(L[[c for c in L.index if c not in cached_ids]].sum() * per_char)
    stability = float(L[stab].sum() * per_char)
    retry = ratio_retry * (first + stability)
    worst = float(sum(worst_usd(runner(1), t) for t in p.description))
    return {"method": "offline; USD per posting character from the round-2 Sonnet v3.1 runs (key2 ledger, "
                      f"{len(rows)} responses, ${usd_r2:.6f}, {chars_r2:,} chars) x each posting's characters",
            "usd_per_1000_chars": round(per_char * 1000, 6),
            "postings": len(p), "reused_from_round2_cache": len(cached_ids),
            "full_first_attempts_usd": round(first, 2), "stability_100_usd": round(stability, 2),
            "retry_rate_assumed": ratio_retry, "retries_usd": round(retry, 2),
            "expected_total_usd": round(first + stability + retry, 2),
            "worst_case_all_2000_reserved_usd": round(worst, 2), "job_cap_usd": JOB_CAP, "chunk": CHUNK}


def cmd_dry_run(_a):
    require_frozen()
    p = postings()
    R = runner(1)
    cached = {r.posting_id for r in p.itertuples() if R.cached(r.description) is not None}
    # retry rate seen so far with Sonnet: round 1 + round 2 = 1 incomplete of 52 posting-runs (E07 round-1 run 1)
    res = dry_run(p, K.rows(KEY), cached, stability_ids(p), round(1 / 52, 4))
    res["held_out_E14_E25_sealed"] = len(held_ids() & set(p.posting_id))
    res["stability_ids_sha256"] = hashlib.sha256(",".join(stability_ids(p)).encode()).hexdigest()
    res["key2_recorded_before_usd"] = round(K.spent(KEY), 6)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dry_run.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


def live_client():
    return V.live_client()


def cmd_run(a):
    require_frozen()
    p = postings()
    client = live_client() if a.live else None
    step(client, 1, list(p.posting_id), p, a.live)
    assemble(1, list(p.posting_id), p)


def cmd_stability(a):
    require_frozen()
    p = postings()
    ids = stability_ids(p)
    client = live_client() if a.live else None
    step(client, 2, ids, p, a.live)
    assemble(2, ids, p)


def flag_counts(ts: pd.DataFrame) -> dict:
    return pd.Series([f.split(":")[0] for x in ts["flags"].fillna("") for f in str(x).split("; ") if f],
                     dtype=str).value_counts().to_dict()


def per_sector(ts: pd.DataFrame, sd: pd.DataFrame, sectors: dict) -> dict:
    kept = ts[ts.status.isin(SV.KEPT_STATUSES)]
    n = kept.groupby("posting_id").size().reindex(sd.posting_id, fill_value=0)
    df = pd.DataFrame({"n": n.values, "sector": [sectors[x] for x in n.index]})
    out = {s: {"postings": int(len(g)), "tasks": int(g.n.sum()), "mean": round(float(g.n.mean()), 2),
               "median": float(g.n.median())} for s, g in df.groupby("sector")}
    out["ALL"] = {"postings": int(len(df)), "tasks": int(df.n.sum()), "mean": round(float(df.n.mean()), 2),
                  "median": float(df.n.median())}
    return out


def cmd_report(_a):
    require_frozen()
    p = postings()
    sectors = dict(zip(p.posting_id, p.sector))
    texts = dict(zip(p.posting_id, p.description))
    d1, d2 = runner(1).run_dir, runner(2).run_dir
    ts1 = pd.read_csv(d1 / "task_statements.csv", dtype=str, keep_default_na=False)
    sd1 = pd.read_csv(d1 / "posting_status.csv", dtype=str, keep_default_na=False)
    led = K.rows(KEY)
    cost = {rid: round(sum(float(r["usd"]) for r in led if r["run_id"] == rid), 6) for rid in JOB_RUN_IDS}
    res = {"label": "full run v3.1 (frozen config); not a gold score",
           "cost_usd": {**cost, "job_total": round(sum(cost.values()), 6), "key2_total": round(K.spent(KEY), 6)},
           "postings_open": int(len(sd1)), "held_out_E14_E25": len(held_ids()),
           "held_out_answered_first_attempt": sum(runner(1, 1, True).cached(texts[c]) is not None
                                                  for c in held_ids()),
           "status_open": sd1.status.value_counts().to_dict(),
           "no_answer_open": int((sd1.no_answer == "True").sum()),
           "retries_open": {"sent": int((sd1.retry_sent == "True").sum()),
                            "outcomes": sd1[sd1.retry_sent == "True"].status.value_counts().to_dict(),
                            "first_reasons": pd.Series([x for r in sd1.first_reasons for x in r.split(";") if x],
                                                       dtype=str).value_counts().to_dict()},
           "row_statuses": ts1.status.value_counts().to_dict(),
           "tasks_kept_per_posting_by_sector": per_sector(ts1, sd1, sectors),
           "gate_flags_by_type (all rows used)": flag_counts(ts1)}
    if (d2 / "task_statements.csv").exists():
        ts2 = pd.read_csv(d2 / "task_statements.csv", dtype=str, keep_default_na=False)
        sd2 = pd.read_csv(d2 / "posting_status.csv", dtype=str, keep_default_na=False)
        ids = sorted(sd2.posting_id)
        ag = V.agreement(V.items_of(ts1[ts1.posting_id.isin(ids)], texts), V.items_of(ts2, texts), ids)
        both = sd1[sd1.posting_id.isin(ids)]
        res["stability"] = {
            "postings": len(ids), "seed": STAB_SEED,
            "strict": ag["strict"], "lenient": ag["lenient"], "ci95": ag["ci95"],
            "flagged_incomplete_share": {"rep1": round(float((both.first_reasons != "").mean()), 4),
                                         "rep2": round(float((sd2.first_reasons != "").mean()), 4)},
            "retry_outcomes": {"rep1": both[both.retry_sent == "True"].status.value_counts().to_dict(),
                               "rep2": sd2[sd2.retry_sent == "True"].status.value_counts().to_dict()},
            "tasks_kept_per_posting_by_sector": {"rep1": per_sector(ts1[ts1.posting_id.isin(ids)], both, sectors),
                                                 "rep2": per_sector(ts2, sd2, sectors)}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "full_run_report.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps(res, indent=1, default=str))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("freeze", "verify"):
        sub.add_parser(n).add_argument("--version", choices=tuple(VERSIONS), default=ACTIVE)
    for n in ("dry-run", "report"):
        sub.add_parser(n)
    for n in ("run", "stability"):
        sub.add_parser(n).add_argument("--live", action="store_true")
    a = ap.parse_args()
    {"freeze": cmd_freeze, "verify": cmd_verify, "dry-run": cmd_dry_run, "run": cmd_run, "stability": cmd_stability,
     "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
