"""Task extraction v3 tuning on E01-E13 (2026-12-03). v1 / v2 scripts and their frozen run folders are unchanged.

  python scripts/extract_tasks_v3.py join-check             # FREE: posting_id join of tasks, skills, eval, surprise
  python scripts/extract_tasks_v3.py dry-run                # FREE: tokens + estimated cost per posting and for 2,000
  python scripts/extract_tasks_v3.py run --rep 1 [--live]   # PAID with --live: tuning run 1 (E01-E13 only)
  python scripts/extract_tasks_v3.py collect --rep 1 --live # collect ended batches (key2 ledger), then assemble
  python scripts/extract_tasks_v3.py score --rep 1          # scorer v3, --include-in-progress = TUNING label
  python scripts/extract_tasks_v3.py agreement              # run 2 scored against run 1
  python scripts/extract_tasks_v3.py errors --rep 1         # misses / extras vs gold, grouped by codebook rule

Model claude-sonnet-5-5, Message Batches, system prompt cached (cache_control ephemeral), effort medium, adaptive
thinking (model default). temperature is NOT sent: Sonnet 5.5 rejects non-default sampling values (400).
Run 2 is the identical request (same params and request hash); only the local cache key carries "replicate", so run 2
can never reuse run 1's answers.

Spend (key2 ledger, scripts/spend_keys.py): every live submission is checked under the key2 ledger lock, with a durable
worst-case reservation per request (input at the cache-write rate + MAX_TOKENS output, batch 50%):
  prompt cap  spend + pending of THIS prompt's runs (tuning rep 1, rep 2) + new <= PROMPT_CAP ($1.00, not overridable)
  key2 budget all key2 spend + all pending v3 reservations + new <= $25 (provisional team budget)
Held-out postings (E14-E25, surprise 30): any live set containing one is refused here; assemble() keeps them out of
task_statements.csv and seals them (src/task_quarantine.py) for the later full run.
"""
from __future__ import annotations

import argparse, json, re, sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import batch_runner as BR  # noqa: E402
import extract_tasks as X  # noqa: E402
import score_tasks_v3 as CLI  # noqa: E402
import spend_keys as K  # noqa: E402
import spend_tracker as S  # noqa: E402
import task_extraction_v3 as TE3  # noqa: E402
import task_quarantine as Q  # noqa: E402
import task_scoring_v3 as SV  # noqa: E402

PROMPT = ROOT / "prompts/task_extraction_v3.txt"
CODEBOOK = ROOT / "docs/task_codebook_R1_R20.md"
GOLD = ROOT / "data/eval/task_gold/task_gold_E01_E13_R1_R20_template.xlsx"
MAIN_POSTINGS = CLI.MAIN_POSTINGS
MENTIONS = Path(r"C:\master\data\processed\sprint3_batch3s_2026-11-18\prepared_mentions.csv")
RUNS = ROOT / "data/batch/runs"
CACHE = ROOT / "cache/anthropic/task_extraction"
OUT = ROOT / "reports/task_extraction_v3/2026-12-03-tuning"
MODEL, EFFORT, MAX_TOKENS = "claude-sonnet-5-5", "medium", 8000
KEY = "key2"
PROMPT_CAP = 1.00
KEY2_BUDGET = K.KEYS[KEY]["budget_usd"]
SET = "tuning13"
RUN_IDS = {1: "task_extraction_v3_tuning13_rep1", 2: "task_extraction_v3_tuning13_rep2"}
TUNING_SHEETS = tuple(f"E{i:02d}" for i in range(1, 14))


# ---------------------------------------------------------------- postings
def eval_postings() -> pd.DataFrame:
    X.POSTINGS = MAIN_POSTINGS
    return X.eval_postings()                                   # frozen set + every text hash checked


def tuning_postings() -> pd.DataFrame:
    """E01-E13 in label order, cross-checked against the gold workbook's B1 cells."""
    p = eval_postings()
    ids = Q.label_order(list(p.posting_id))[:13]
    from openpyxl import load_workbook
    wb = load_workbook(GOLD, read_only=True)
    gold = [str(next(wb[n].iter_rows(values_only=True))[1]).strip() for n in TUNING_SHEETS]
    if gold != ids:
        sys.exit("STOP: E01-E13 posting ids in the gold workbook differ from the eval25 label order")
    return p.set_index("posting_id").loc[ids].reset_index().assign(sheet=list(TUNING_SHEETS))


# ---------------------------------------------------------------- runner
def settings(rep: int) -> dict:
    return {"prompt_version": TE3.PROMPT_VERSION, "effort": EFFORT, "max_tokens": MAX_TOKENS, "batch": True,
            "system_cache_control": "ephemeral_5m", "thinking": "model default (adaptive)",
            "temperature": "not sent (Sonnet 5.5 rejects non-default sampling values)",
            "structured_output": "json_schema strict", "schema_sha256": BR.schema_sha256(TE3.SCHEMA),
            "replicate": rep}


def runner(rep: int, quarantine: bool = False, runs: Path = RUNS, cache: Path = CACHE) -> BR.BatchRunner:
    """Held-out postings get their own run folder AND request cache under the quarantine root."""
    if quarantine:
        runs, cache = Q.QUARANTINE_ROOT / "runs", Q.QUARANTINE_ROOT / "cache"
    return BR.BatchRunner(runs / f"tasks_v3_{MODEL}_{SET}_rep{rep}", cache, MODEL, PROMPT.read_text(encoding="utf-8"),
                          TE3.SCHEMA, settings(rep), MAX_TOKENS, EFFORT, check=lambda ans, c: TE3.schema_problem(ans))


def refuse_held_out(ids, held: set[str]):
    hit = sorted(set(ids) & held)
    if hit:
        sys.exit(f"STOP: {len(hit)} held-out postings (E14-E25 / surprise 30) in this set, e.g. {hit[:3]}; "
                 f"not approved for any run in this prompt")


# ---------------------------------------------------------------- spend
def v3_batch_files() -> list[Path]:
    return [*RUNS.glob("tasks_v3_*/batches.json"), *(Q.QUARANTINE_ROOT / "runs").glob("tasks_v3_*/batches.json")]


def caps(new_usd: float, prompt_runners: list[BR.BatchRunner], prompt_run_ids, files=None) -> dict:
    """Call with K.lock(KEY) held. Stops if the prompt cap or the key2 budget would be passed."""
    recorded = K.recorded_event_ids(KEY)
    p_spent = K.spent(KEY, set(prompt_run_ids))
    p_pend = sum(BR.pending_usd(r.state(), recorded) for r in prompt_runners)
    k_spent = K.spent(KEY)
    k_pend = sum(BR.pending_usd(json.loads(f.read_text()), recorded) for f in (files or v3_batch_files()))
    st = {"prompt_total": p_spent + p_pend + new_usd, "key2_total": k_spent + k_pend + new_usd,
          "prompt_spent": p_spent, "prompt_pending": p_pend, "key2_spent": k_spent, "key2_pending": k_pend,
          "new": new_usd}
    print(f"prompt cap: spent ${p_spent:.4f} + pending ${p_pend:.4f} + new ${new_usd:.4f} = ${st['prompt_total']:.4f} "
          f"(cap ${PROMPT_CAP:.2f}); key2: spent ${k_spent:.4f} + pending ${k_pend:.4f} + new = "
          f"${st['key2_total']:.4f} (budget ${KEY2_BUDGET:.0f}, provisional)")
    if st["prompt_total"] > PROMPT_CAP + 1e-12:
        sys.exit(f"STOP: ${st['prompt_total']:.4f} would pass this prompt's ${PROMPT_CAP:.2f} cap; nothing submitted")
    if st["key2_total"] > KEY2_BUDGET + 1e-12:
        sys.exit(f"STOP: would pass the key2 budget ${KEY2_BUDGET:.0f}; nothing submitted")
    return st


def live_client():
    from env_file import load
    load()
    import anthropic
    return anthropic.Anthropic()


def recorder(rep: int):
    return lambda c, u, eid: K.record(KEY, RUN_IDS[rep], MODEL, c, u, eid)


def run(a):
    p = tuning_postings()
    refuse_held_out(p.posting_id, Q.default_ids())
    R = runner(a.rep)
    req = dict(zip(p.posting_id, p.description))
    plan = R.plan(req)
    print(f"rep {a.rep}: {len(req)} postings; " + ", ".join(f"{k} {len(v)}" for k, v in plan.items()))
    if a.live:
        client = live_client()
        R.lock()
        try:
            R.resolve_intents(None)
            todo = R.plan(req)["todo"]
            if not todo:
                print("nothing to submit")
            else:
                n_in = [client.messages.count_tokens(**{k: v for k, v in R.params(req[c]).items() if k != "max_tokens"})
                        .input_tokens for c in todo]
                new = {c: X.worst_case_usd(MODEL, n, MAX_TOKENS) for c, n in zip(todo, n_in)}
                print(f"count_tokens input: {sum(n_in):,} ({min(n_in):,}-{max(n_in):,} per request); worst case "
                      f"${sum(new.values()):.4f}")
                with K.lock(KEY):
                    caps(sum(new.values()), [runner(1), runner(2)], RUN_IDS.values())
                    intent = R.reserve(req, todo, new)
                bid = R.send(client, intent, req)
                print(f"submitted {bid} ({len(todo)} requests)")
        finally:
            R.unlock()
    assemble(R, p)


def collect(a):
    if not a.live:
        sys.exit("collect talks to the API: add --live")
    p = tuning_postings()
    R = runner(a.rep)
    req = dict(zip(p.posting_id, p.description))
    client = live_client()
    R.lock()
    try:
        print(R.collect(client, req, recorder(a.rep)))
    finally:
        R.unlock()
    assemble(R, p)


# ---------------------------------------------------------------- assemble (with quarantine split)
def assemble(R: BR.BatchRunner, p: pd.DataFrame, held: set[str] | None = None) -> pd.DataFrame:
    rows, status = [], []
    for r in p.itertuples():
        c = R.cached(r.description)
        if c is None:
            status.append({"posting_id": r.posting_id, "status": "not_collected", "n_items": 0})
            continue
        g = TE3.gate(r.posting_id, r.description, c["output"])
        rows += [{**x, "model": c["model"], "batch_id": c["batch_id"], "request_custom_id": c["custom_id"]} for x in g]
        status.append({"posting_id": r.posting_id, "status": "done" if g else "no_tasks", "n_items": len(g),
                       "no_tasks": c["output"].get("no_tasks"), "posting_flags": ";".join(TE3.posting_flags(c["output"])),
                       "n_kept": sum(x["status"] in SV.KEPT_STATUSES for x in g), "batch_id": c["batch_id"]})
    ts = pd.DataFrame(rows, columns=TE3.ROW_COLUMNS + ["model", "batch_id", "request_custom_id"])
    sd = pd.DataFrame(status)
    held = Q.default_ids() if held is None else held
    ts, ts_q = Q.split(ts, held)
    sd, _ = Q.split(sd, held)
    Q.seal(ts_q, R.run_dir.name)
    R.run_dir.mkdir(parents=True, exist_ok=True)
    ts.to_csv(R.run_dir / "task_statements.csv", index=False)
    sd.to_csv(R.run_dir / "posting_status.csv", index=False)
    print(f"assembled: postings {sd.status.value_counts().to_dict() if len(sd) else {}}; rows {len(ts)} "
          f"{ts.status.value_counts().to_dict() if len(ts) else {}}; sealed {len(ts_q)} -> {R.run_dir}")
    return ts


# ---------------------------------------------------------------- free checks
def join_check(batch: pd.Series, eval_ids, gold_ids: dict, mention_ids: pd.Series, surprise_ids) -> dict:
    """posting_id join of the task pipeline with the skill corpus (batch3s_2000.csv)."""
    B = set(batch)
    fmt = lambda s: pd.Series(list(s), dtype=str).str.extract(r"^([A-Za-z]+_)")[0].fillna("<none>").value_counts().to_dict()
    ws = lambda s: int(sum(x != x.strip() for x in s))
    tune = {k: v for k, v in gold_ids.items() if k in TUNING_SHEETS}
    test = {k: v for k, v in gold_ids.items() if k in Q.TEST_SHEETS}
    return {
        "batch3s": {"rows": int(len(batch)), "unique": len(B), "id_prefix": fmt(batch), "whitespace": ws(batch)},
        "eval25_in_batch3s": f"{sum(x in B for x in eval_ids)}/{len(eval_ids)}",
        "E01_E13_in_batch3s": f"{sum(v in B for v in tune.values())}/{len(tune)}",
        "E14_E25_in_batch3s": f"{sum(v in B for v in test.values())}/{len(test)}",
        "gold_sheet_ids_equal_label_order": [gold_ids.get(f"E{i + 1:02d}") for i in range(len(eval_ids))]
                                           == Q.label_order(list(eval_ids))[:len(gold_ids)],
        "skill_mentions": {"rows": int(len(mention_ids)), "rows_with_id_in_batch3s": int(mention_ids.isin(B).sum()),
                           "postings": int(mention_ids.nunique()), "id_prefix": fmt(mention_ids),
                           "whitespace": ws(mention_ids)},
        "surprise30": {"rows": len(surprise_ids), "in_batch3s": sum(x in B for x in surprise_ids),
                       "id_prefix": fmt(surprise_ids)},
        "format_mismatch": any(set(f) != {"li_"} for f in (fmt(batch), fmt(mention_ids), fmt(eval_ids),
                                                           fmt(gold_ids.values()), fmt(surprise_ids))),
    }


def cmd_join_check(_a):
    from openpyxl import load_workbook
    b = pd.read_csv(MAIN_POSTINGS, usecols=["posting_id"], dtype=str, encoding="utf-8-sig").posting_id
    e = pd.read_csv(ROOT / "data/task_extraction/eval_25.csv", dtype=str).posting_id.tolist()
    wb = load_workbook(GOLD, read_only=True)
    gold = {n: str(next(wb[n].iter_rows(values_only=True))[1]).strip() for n in wb.sheetnames if re.fullmatch(r"E\d+", n)}
    m = pd.read_csv(MENTIONS, usecols=["posting_id"], dtype=str, keep_default_na=False).posting_id
    s = pd.read_csv(Q.SURPRISE, dtype=str, encoding="utf-8-sig").posting_id.tolist()
    res = join_check(b, e, gold, m, s)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "join_check.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


def cmd_dry_run(_a):
    """No API call. Input = (prompt + posting chars) / 3.5; output from the v2 eval25 run of the same posting (key1
    ledger) as LOW, 2x as HIGH (v3 adds unsure / notes / rules_applied per task), MAX_TOKENS as WORST."""
    p = tuning_postings()
    system = PROMPT.read_text(encoding="utf-8")
    led = pd.read_csv(K.KEYS["key1"]["ledger"])
    v2 = led[led.run_id == "task_extraction_v2_eval25"].set_index("posting_id")
    pr = S.PRICES[MODEL]
    usd = lambda inp, out, cached=0: (inp * pr["inp"] + cached * pr["read"] + out * pr["out"]) / 1e6 * 0.5
    sys_tok = len(system) / X.CHARS_PER_TOKEN
    rows = []
    for r in p.itertuples():
        inp = (len(system) + len(r.description)) / X.CHARS_PER_TOKEN
        out_lo = int(v2.output_tokens.get(r.posting_id, v2.output_tokens.mean()))
        rows.append({"sheet": r.sheet, "posting_id": r.posting_id, "input_tokens_est": round(inp),
                     "output_low": out_lo, "output_high": 2 * out_lo,
                     "usd_low": round(usd(inp, out_lo), 5), "usd_high": round(usd(inp, 2 * out_lo), 5),
                     "usd_high_system_cached": round(usd(inp - sys_tok, 2 * out_lo, sys_tok), 5),
                     "usd_worst": round(X.worst_case_usd(MODEL, inp, MAX_TOKENS), 5)})
    d = pd.DataFrame(rows)
    full = pd.read_csv(MAIN_POSTINGS, usecols=["description"], encoding="utf-8-sig", keep_default_na=False)
    inp_all = (len(system) + full.description.str.len()) / X.CHARS_PER_TOKEN
    o = v2.output_tokens.mean()
    res = {"method": "offline, no API call; input tokens = (prompt + posting chars) / 3.5; output LOW = the v2 eval25 "
                     "output tokens of the same posting (key1 ledger), HIGH = 2x LOW (v3 adds unsure / notes / "
                     "rules_applied per task), WORST = MAX_TOKENS; batch 50%; prices spend_tracker.PRICES",
           "prices": {k: v for k, v in pr.items()}, "batch_discount": 0.5, "system_prompt_tokens_est": round(sys_tok),
           "per_posting": rows,
           "E01_E13_total": {k: round(float(d[k].sum()), 4) for k in ("usd_low", "usd_high", "usd_high_system_cached",
                                                                       "usd_worst")},
           "two_tuning_runs_high": round(2 * float(d.usd_high.sum()), 4),
           "full_2000": {"postings": len(full), "input_tokens_est": int(inp_all.sum()),
                         "output_tokens_low": int(o * len(full)), "output_tokens_high": int(2 * o * len(full)),
                         "usd_low": round(float(sum(usd(i, o) for i in inp_all)), 2),
                         "usd_high": round(float(sum(usd(i, 2 * o) for i in inp_all)), 2),
                         "usd_high_system_cached": round(float(sum(usd(i - sys_tok, 2 * o, sys_tok) for i in inp_all)), 2),
                         "usd_worst": round(float(sum(X.worst_case_usd(MODEL, i, MAX_TOKENS) for i in inp_all)), 2),
                         "v2_mean_output_tokens": round(float(o))}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dry_run.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(d.to_string(index=False))
    print(json.dumps({k: res[k] for k in ("E01_E13_total", "two_tuning_runs_high", "full_2000")}, indent=1))


# ---------------------------------------------------------------- scoring / agreement / errors
def preds_of(rep: int) -> tuple[pd.DataFrame, Path]:
    path = runner(rep).run_dir / "task_statements.csv"
    if Q.is_quarantine_path(path):
        sys.exit("STOP: quarantined outputs are opened only through src/task_quarantine.open_sealed")
    return pd.read_csv(path, dtype=str, keep_default_na=False), path


def cmd_score(a):
    texts, sectors = CLI.postings_texts(MAIN_POSTINGS)
    ts, path = preds_of(a.rep)
    res = CLI.run(GOLD, texts, sectors, ts, include_in_progress=True, pred_path=path)
    kept = ts[ts.status.isin(SV.KEPT_STATUSES)]
    flags = pd.Series([f.split(":")[0] for x in ts["flags"] for f in x.split("; ") if f]).value_counts().to_dict()
    st = pd.read_csv(path.with_name("posting_status.csv"), dtype=str, keep_default_na=False)
    p = tuning_postings().set_index("sheet")
    e09 = p.posting_id["E09"]
    led = [r for r in K.rows(KEY) if r["run_id"] == RUN_IDS[a.rep]]
    res["v3"] = {"label": res["label"], "rep": a.rep, "statuses": ts.status.value_counts().to_dict(),
                 "gate_flags_by_type (all rows)": flags,
                 "gate_flags_by_type (kept rows)": pd.Series([f.split(":")[0] for x in kept["flags"] for f in x.split("; ")
                                                              if f]).value_counts().to_dict(),
                 "E09": {"posting_id": e09, "gold": "NONE",
                         "model_no_tasks": st.set_index("posting_id").no_tasks.get(e09),
                         "model_rows": int((ts.posting_id == e09).sum()),
                         "model_kept_rows": int((kept.posting_id == e09).sum())},
                 "actual_cost_usd": round(sum(float(r["usd"]) for r in led), 6), "responses": len(led),
                 "tokens": {k: sum(int(r[k]) for r in led) for k in ("input_tokens", "cache_write_5m", "cache_read",
                                                                    "output_tokens")}}
    out = CLI.write(res)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"run{a.rep}_score_TUNING.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(CLI.summary(res))
    print(json.dumps(res["v3"], indent=1))
    print("written:", out, "and", OUT / f"run{a.rep}_score_TUNING.json")


def items_of(ts: pd.DataFrame, texts: dict) -> dict[str, list]:
    out = {}
    for k, r in enumerate(ts[ts.status.isin(SV.KEPT_STATUSES)].itertuples()):
        ev = r.evidence_model or r.evidence_text
        out.setdefault(r.posting_id, []).append(SV.Item(id=r.task_statement_id, task=r.task,
                                                        spans=SV.pred_spans(texts[r.posting_id], ev)[0],
                                                        section=r.section, responsibility=r.responsibility, index=k,
                                                        evidence=ev))
    return out


def agreement(a_items: dict, b_items: dict, ids: list[str]) -> dict:
    """b scored against a (a plays the gold). only_in_a / only_in_b = no LENIENT counterpart in the other run."""
    rows, only_a, only_b = [], [], []
    for pid in ids:
        ga, pb = a_items.get(pid, []), b_items.get(pid, [])
        r = SV.score_posting(ga, pb)
        rows.append({"posting_id": pid, "gold_status": "", **r})
        la, lb = {x for x, _ in r["lenient_pairs"]}, {y for _, y in r["lenient_pairs"]}
        only_a += [g.id for g in ga if g.id not in la]
        only_b += [p.id for p in pb if p.id not in lb]
    m = SV.micro(rows)
    return {"run1_tasks": m["n_gold"], "run2_tasks": m["n_pred"], "strict": m["strict"], "lenient": m["lenient"],
            "ci95": SV.bootstrap(rows), "only_in_run1": only_a, "only_in_run2": only_b,
            "per_posting": [{k: r[k] for k in ("posting_id", "n_gold", "n_pred", "tp_strict", "tp_lenient")}
                            for r in rows]}


def cmd_agreement(_a):
    texts, _ = CLI.postings_texts(MAIN_POSTINGS)
    p = tuning_postings()
    (t1, _), (t2, _) = preds_of(1), preds_of(2)
    res = agreement(items_of(t1, texts), items_of(t2, texts), list(p.posting_id))
    OUT.mkdir(parents=True, exist_ok=True)
    # both runs number tasks <posting_id>:task:<n>, so ids are prefixed with the run and texts looked up per run
    res["only_in_run1"] = [f"run1:{i}" for i in res["only_in_run1"]]
    res["only_in_run2"] = [f"run2:{i}" for i in res["only_in_run2"]]
    (OUT / "agreement_run2_vs_run1.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    txt = {"run1": t1.set_index("task_statement_id").task, "run2": t2.set_index("task_statement_id").task}
    detail = pd.DataFrame([{"run": i.split(":", 1)[0], "task_statement_id": i.split(":", 1)[1],
                            "task": txt[i.split(":", 1)[0]][i.split(":", 1)[1]]}
                           for i in res["only_in_run1"] + res["only_in_run2"]])
    detail.to_excel(OUT / "agreement_only_one_run.xlsx", index=False)       # gitignored (task text)
    print(json.dumps({k: v for k, v in res.items() if k != "per_posting"}, indent=1))


FRAME_VERBS = {SV.verb_lemma(w) for w in ("use", "utilize", "work", "collaborate", "engage", "interact", "operate",
                                              "partner", "liaise")}     # scorer v3 lemmas (collaborate -> collaborat)
VAGUE_VERBS = {SV.verb_lemma(w) for w in ("handle", "maintain", "perform", "process", "work", "support", "engage",
                                              "liaise")}
EXCLUSION_CUES = re.compile(r"\b(experience|years?|ability|able to|knowledge|familiar|proficien\w*|degree|"
                            r"certif\w*|other duties|as assigned|ensure|passion|self-starter)\b", re.I)
GROUP_ORDER = ("verb choice (R5/R19)", "R3/R16 splitting", "R19 frames", "R6 vague", "R20 including",
               "R12 requirements duties", "R7-R10 exclusions", "other")


def group_of(item, side: str, lenient_only: bool, overlaps_other: bool) -> str:
    """First matching group in GROUP_ORDER (fixed before looking at results)."""
    v = item.verb
    if lenient_only:
        return "verb choice (R5/R19)"
    if overlaps_other:
        return "R3/R16 splitting"
    if v in FRAME_VERBS:
        return "R19 frames"
    if v in VAGUE_VERBS:
        return "R6 vague"
    if re.search(r"\bincluding\b", item.evidence or "", re.I):
        return "R20 including"
    if item.section in ("requirements", "preferred"):
        return "R12 requirements duties"
    if EXCLUSION_CUES.search(item.evidence or ""):
        return "R7-R10 exclusions"
    return "other"


def error_groups(postings: list[dict]) -> pd.DataFrame:
    """postings: [{sheet, posting_id, golds, preds}] -> one row per miss (gold without strict match) and per extra
    (prediction without strict match), with its rule group."""
    out = []
    for s in postings:
        g, p = s["golds"], s["preds"]
        sp, lp = SV.assign(g, p, True), SV.assign(g, p, False)
        sg, spd = {i for i, _ in sp}, {j for _, j in sp}
        lg, lpd = {i for i, _ in lp}, {j for _, j in lp}
        for side, items, matched, len_m, other in (("miss", g, sg, lg, p), ("extra", p, spd, lpd, g)):
            for i, it in enumerate(items):
                if i in matched:
                    continue
                ov = any(SV.overlap(it.spans, o.spans) >= SV.OVERLAP_MIN for o in other)
                out.append({"sheet": s["sheet"], "posting_id": s["posting_id"], "side": side, "id": it.id,
                            "group": group_of(it, side, i in len_m, ov), "verb": it.verb, "section": it.section,
                            "task": it.task, "evidence": it.evidence})
    return pd.DataFrame(out)


def cmd_errors(a):
    texts, _ = CLI.postings_texts(MAIN_POSTINGS)
    sheets, _ = CLI.load_gold(GOLD, texts, include_in_progress=True)
    SV.test_guard([s["sheet"] for s in sheets], False)
    ts, _ = preds_of(a.rep)
    preds = items_of(ts, texts)
    df = error_groups([{**s, "preds": preds.get(s["posting_id"], [])} for s in sheets])
    counts = df.groupby(["group", "side"]).size().unstack(fill_value=0)
    counts["total"] = counts.sum(axis=1)
    counts = counts.sort_values("total", ascending=False)
    top = list(counts.index[:5])
    ex = {g: df[df.group == g].sort_values(["sheet", "id"]).head(2)[["side", "id"]].to_dict("records") for g in top}
    res = {"label": SV.TUNING_LABEL, "rep": a.rep, "n_misses": int((df.side == "miss").sum()),
           "n_extras": int((df.side == "extra").sum()), "group_order": GROUP_ORDER,
           "counts": counts.reset_index().to_dict("records"), "top5": top, "examples_ids": ex}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"run{a.rep}_errors_TUNING.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    df.to_excel(OUT / f"run{a.rep}_errors_detail.xlsx", index=False)       # gitignored (task text + evidence)
    print(counts.to_string())
    for g in top:
        print(f"\n## {g}")
        print(df[df.group == g].sort_values(["sheet", "id"]).head(2)[["side", "id", "task", "evidence"]].to_string(index=False))


# ---------------------------------------------------------------- verb-choice breakdown (round 1, free)
VERB_KINDS = ("a: model verb not in its evidence (R5)", "b: model kept an R19 frame verb (R19)",
              "c: another verb from the same evidence")


def verb_kind(model_item) -> str:
    """Kind of one model (extra) item whose only problem is the verb. Fixed order: a, b, c."""
    if model_item is None:
        return VERB_KINDS[2]
    if model_item.verb not in TE3._evidence_lemmas(model_item.evidence):
        return VERB_KINDS[0]
    if model_item.verb in TE3.R19_FRAME_VERBS:
        return VERB_KINDS[1]
    return VERB_KINDS[2]


def verb_breakdown(postings: list[dict]) -> pd.DataFrame:
    """Every verb-choice error (lenient match, no strict match): its kind comes from the model item (for a miss,
    the model item it matches leniently)."""
    out = []
    for s in postings:
        g, p = s["golds"], s["preds"]
        sp, lp = SV.assign(g, p, True), SV.assign(g, p, False)
        sg, spd = {i for i, _ in sp}, {j for _, j in sp}
        for i, j in lp:
            if i not in sg:
                out.append({"sheet": s["sheet"], "side": "miss", "id": g[i].id, "pair": p[j].id,
                            "kind": verb_kind(p[j]), "gold_verb": g[i].verb, "model_verb": p[j].verb})
            if j not in spd:
                out.append({"sheet": s["sheet"], "side": "extra", "id": p[j].id, "pair": g[i].id,
                            "kind": verb_kind(p[j]), "gold_verb": g[i].verb, "model_verb": p[j].verb})
    return pd.DataFrame(out).drop_duplicates(["side", "id"])


def cmd_verb_breakdown(a):
    texts, _ = CLI.postings_texts(MAIN_POSTINGS)
    sheets, _ = CLI.load_gold(GOLD, texts, include_in_progress=True)
    SV.test_guard([s["sheet"] for s in sheets], False)
    ts, _ = preds_of(a.rep)
    preds = items_of(ts, texts)
    df = verb_breakdown([{**s, "preds": preds.get(s["posting_id"], [])} for s in sheets])
    res = {"label": SV.TUNING_LABEL, "rep": a.rep, "n_items": len(df),
           "by_side": df.side.value_counts().to_dict(),
           "counts": {k: int((df.kind == k).sum()) for k in VERB_KINDS},
           "examples": {k: df[df.kind == k].sort_values(["side", "sheet", "id"]).drop_duplicates("sheet").head(2)[
               ["sheet", "side", "id", "pair", "gold_verb", "model_verb"]].to_dict("records") for k in VERB_KINDS},
           "rule": "kind from the model item: a = its first-word lemma is not in its evidence; b = that lemma is an "
                   "R19 frame verb (use, utilize, work, collaborate, engage, interact, operate); c = otherwise"}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"run{a.rep}_verb_breakdown_TUNING.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


# ---------------------------------------------------------------- round 2 (prompt v3.1, Sonnet + Haiku, retry)
import task_completeness as TC  # noqa: E402

PROMPT_3_1 = ROOT / "prompts/task_extraction_v3_1.txt"
MODELS = {"sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}
SET2 = "tuning13_r2"
OUT2 = ROOT / "reports/task_extraction_v3/2026-12-03-round2"
FULL_N = 2000


def run_id2(m: str, rep: int, attempt: int = 1) -> str:
    return f"task_extraction_v3_1_{m}_tuning13_rep{rep}" + ("_retry" if attempt == 2 else "")


ROUND2_RUN_IDS = [run_id2(m, r, a) for m in MODELS for r in (1, 2) for a in (1, 2)]


def settings2(rep: int, attempt: int = 1) -> dict:
    """Same request params for every attempt and replicate; only the local cache key differs."""
    s = {"prompt_version": TE3.PROMPT_VERSION_3_1, "effort": EFFORT, "max_tokens": MAX_TOKENS, "batch": True,
         "system_cache_control": "ephemeral_5m", "thinking": "model default (adaptive)",
         "temperature": "not sent (Sonnet 5.5 and Haiku 5.5 reject non-default sampling values)",
         "structured_output": "json_schema strict", "schema_sha256": BR.schema_sha256(TE3.SCHEMA), "replicate": rep}
    return {**s, "attempt": 2} if attempt == 2 else s


def runner2(m: str, rep: int, attempt: int = 1, runs: Path = RUNS, cache: Path = CACHE) -> BR.BatchRunner:
    name = f"tasks_v3_1_{MODELS[m]}_{SET2}_rep{rep}" + ("_retry" if attempt == 2 else "")
    return BR.BatchRunner(runs / name, cache, MODELS[m], PROMPT_3_1.read_text(encoding="utf-8"), TE3.SCHEMA,
                          settings2(rep, attempt), MAX_TOKENS, EFFORT, check=lambda ans, c: TE3.schema_problem(ans))


def round2_runners() -> list[BR.BatchRunner]:
    return [runner2(m, r, a) for m in MODELS for r in (1, 2) for a in (1, 2)]


def attempts(R1: BR.BatchRunner, R2: BR.BatchRunner, p: pd.DataFrame) -> dict:
    """{posting_id: (duty_sentences, first state, retry state)}; states from task_completeness.attempt_state."""
    f1, f2 = R1.failures(), R2.failures()
    out = {}
    for r in p.itertuples():
        nd = TC.duty_sentences(r.description)["n"]
        out[r.posting_id] = (nd, TC.attempt_state(R1.cached(r.description), f1, r.posting_id, nd),
                             TC.attempt_state(R2.cached(r.description), f2, r.posting_id, nd))
    return out


def retry_ids(R2: BR.BatchRunner, att: dict, req: dict) -> list[str]:
    """Incomplete first answers with no retry answer, no retry in flight / reserved: each is re-sent ONCE."""
    pl = R2.plan({c: req[c] for c in att})
    busy = set(pl["in_flight"]) | set(pl["blocked_intent"])
    return [c for c, (_, first, retry) in att.items()
            if first is not None and first["reasons"] and retry is None and c not in busy]


def submit2(client, R: BR.BatchRunner, req: dict, ids: list[str]) -> str | None:
    """count_tokens -> worst case -> caps (this prompt = all round-2 run ids, retries included) -> reserve -> send."""
    sub = {c: req[c] for c in ids}
    R.lock()
    try:
        R.resolve_intents(None)
        failed = {f["custom_id"] for f in R.failures()}
        todo = [c for c in R.plan(sub)["todo"] if c not in failed]      # a failed attempt is never re-sent
        if not todo:
            return None
        n_in = [client.messages.count_tokens(**{k: v for k, v in R.params(sub[c]).items() if k != "max_tokens"})
                .input_tokens for c in todo]
        new = {c: X.worst_case_usd(R.model, n, MAX_TOKENS) for c, n in zip(todo, n_in)}
        print(f"{R.run_dir.name}: count_tokens input {sum(n_in):,}; worst case ${sum(new.values()):.4f}")
        with K.lock(KEY):
            caps(sum(new.values()), round2_runners(), ROUND2_RUN_IDS)
            intent = R.reserve(sub, todo, new)
        bid = R.send(client, intent, sub)
        print(f"submitted {bid} ({len(todo)} requests)")
        return bid
    finally:
        R.unlock()


def cmd_round2(a):
    """Idempotent step: collect ended batches, send first attempts, send ONE retry per incomplete posting, assemble.
    Repeat until every posting is complete / retried_ok / needs_review."""
    p = tuning_postings()
    refuse_held_out(p.posting_id, Q.default_ids())
    R1, R2 = runner2(a.model, a.rep, 1), runner2(a.model, a.rep, 2)
    req = dict(zip(p.posting_id, p.description))
    if a.live:
        client = live_client()
        for R, att in ((R1, 1), (R2, 2)):
            R.lock()
            try:
                rid = run_id2(a.model, a.rep, att)
                print(R.run_dir.name, R.collect(client, req, lambda c, u, eid, rid=rid, mod=R.model:
                                                 K.record(KEY, rid, mod, c, u, eid)))
            finally:
                R.unlock()
        submit2(client, R1, req, list(req))
        retry = retry_ids(R2, attempts(R1, R2, p), req)
        if retry:
            print("retry (incomplete first answers):", retry)
            submit2(client, R2, req, retry)
    else:
        print("plan first:", {k: len(v) for k, v in R1.plan(req).items()},
              "| retry candidates:", retry_ids(R2, attempts(R1, R2, p), req))
    assemble2(a.model, a.rep, p)


def assemble2(m: str, rep: int, p: pd.DataFrame, held: set[str] | None = None) -> pd.DataFrame:
    """Both attempts gated (gate_v3.1) and kept in task_statements_all.csv (column attempt); the chosen attempt per
    posting (task_completeness.choose) goes to task_statements.csv; posting_status.csv has the completeness record."""
    R1, R2 = runner2(m, rep, 1), runner2(m, rep, 2)
    att = attempts(R1, R2, p)
    texts = dict(zip(p.posting_id, p.description))
    rows, status = [], []
    for pid, (nd, first, retry) in att.items():
        use, comp = TC.choose(first, retry)
        for name, st, R in (("first", first, R1), ("retry", retry, R2)):
            if st is None or st.get("output") is None:
                continue
            c = R.cached(texts[pid]) or {}
            g = TE3.gate(pid, texts[pid], st["output"], prompt_version=TE3.PROMPT_VERSION_3_1)
            rows += [{**x, "model": R.model, "batch_id": c.get("batch_id", ""), "request_custom_id": pid,
                      "attempt": name, "used": name == use} for x in g]
        ch = {"first": first, "retry": retry}.get(use) or {}
        out = ch.get("output") or {}
        status.append({"posting_id": pid, "status": comp, "duty_sentences": nd, "used_attempt": use or "",
                       "first_n_tasks": None if first is None else first["n_tasks"],
                       "first_stop_reason": None if first is None else first["stop_reason"],
                       "first_reasons": "" if first is None else ";".join(first["reasons"]),
                       "retry_sent": retry is not None or pid in set(R2.plan({pid: texts[pid]})["in_flight"]),
                       "retry_n_tasks": None if retry is None else retry["n_tasks"],
                       "retry_reasons": "" if retry is None else ";".join(retry["reasons"]),
                       "no_tasks": out.get("no_tasks"), "posting_flags": ";".join(
                           TE3.posting_flags(out) + (["needs_review"] if comp == "needs_review" else []))})
    cols = TE3.ROW_COLUMNS + ["model", "batch_id", "request_custom_id", "attempt", "used"]
    ts_all = pd.DataFrame(rows, columns=cols)
    sd = pd.DataFrame(status)
    held = Q.default_ids() if held is None else held
    ts_all, ts_q = Q.split(ts_all, held)
    sd, _ = Q.split(sd, held)
    Q.seal(ts_q, R1.run_dir.name)
    R1.run_dir.mkdir(parents=True, exist_ok=True)
    ts = ts_all[ts_all.used.astype(bool)]
    ts_all.to_csv(R1.run_dir / "task_statements_all.csv", index=False)
    ts.to_csv(R1.run_dir / "task_statements.csv", index=False)
    sd.to_csv(R1.run_dir / "posting_status.csv", index=False)
    print(f"assembled {m} rep{rep}: postings {sd.status.value_counts().to_dict() if len(sd) else {}}; "
          f"rows used {len(ts)} of {len(ts_all)} -> {R1.run_dir}")
    return ts


def preds2(m: str, rep: int) -> tuple[pd.DataFrame, Path]:
    path = runner2(m, rep).run_dir / "task_statements.csv"
    if Q.is_quarantine_path(path):
        sys.exit("STOP: quarantined outputs are opened only through src/task_quarantine.open_sealed")
    return pd.read_csv(path, dtype=str, keep_default_na=False), path


def cmd_score2(a):
    texts, sectors = CLI.postings_texts(MAIN_POSTINGS)
    ts, path = preds2(a.model, a.rep)
    res = CLI.run(GOLD, texts, sectors, ts, include_in_progress=True, pred_path=path)
    kept = ts[ts.status.isin(SV.KEPT_STATUSES)]
    st = pd.read_csv(path.with_name("posting_status.csv"), dtype=str, keep_default_na=False)
    e09 = tuning_postings().set_index("sheet").posting_id["E09"]
    rids = {run_id2(a.model, a.rep, 1), run_id2(a.model, a.rep, 2)}
    led = [r for r in K.rows(KEY) if r["run_id"] in rids]
    fl = lambda d: pd.Series([f.split(":")[0] for x in d["flags"] for f in x.split("; ") if f]).value_counts().to_dict()
    res["v3_1"] = {"label": res["label"], "model": MODELS[a.model], "rep": a.rep, "gate": TE3.GATE_VERSION_3_1,
                   "statuses": ts.status.value_counts().to_dict(), "gate_flags_by_type (all rows)": fl(ts),
                   "gate_flags_by_type (kept rows)": fl(kept),
                   "completeness": st.status.value_counts().to_dict(),
                   "retries": st[st.retry_sent == "True"][["posting_id", "first_reasons", "first_n_tasks",
                                                           "duty_sentences", "retry_n_tasks", "retry_reasons",
                                                           "status"]].to_dict("records"),
                   "E09": {"posting_id": e09, "gold": "NONE", "model_no_tasks": st.set_index("posting_id").no_tasks.get(e09),
                           "model_rows": int((ts.posting_id == e09).sum()),
                           "model_kept_rows": int((kept.posting_id == e09).sum())},
                   "actual_cost_usd": round(sum(float(r["usd"]) for r in led), 6),
                   "actual_cost_first_attempts_usd": round(sum(float(r["usd"]) for r in led
                                                               if r["run_id"] == run_id2(a.model, a.rep, 1)), 6),
                   "responses": len(led), "postings": len(st),
                   "tokens": {k: sum(int(r[k]) for r in led) for k in ("input_tokens", "cache_write_5m", "cache_read",
                                                                      "output_tokens")}}
    OUT2.mkdir(parents=True, exist_ok=True)
    f = OUT2 / f"{a.model}_rep{a.rep}_score_TUNING.json"
    f.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(CLI.summary(res))
    print(json.dumps({k: v for k, v in res["v3_1"].items() if k != "retries"}, indent=1))
    print("written:", f)


def cmd_agreement2(a):
    texts, _ = CLI.postings_texts(MAIN_POSTINGS)
    p = tuning_postings()
    (t1, _), (t2, _) = preds2(a.model, 1), preds2(a.model, 2)
    res = agreement(items_of(t1, texts), items_of(t2, texts), list(p.posting_id))
    res["only_in_run1"] = [f"run1:{i}" for i in res["only_in_run1"]]
    res["only_in_run2"] = [f"run2:{i}" for i in res["only_in_run2"]]
    OUT2.mkdir(parents=True, exist_ok=True)
    (OUT2 / f"{a.model}_agreement_rep2_vs_rep1.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "per_posting"}, indent=1))


def model_rule(s: dict, h: dict) -> dict:
    """Fixed in the brief before the runs. s / h: {'f1': mean strict F1 of rep 1 and rep 2 vs gold,
    'agree': strict F1 of rep 2 scored against rep 1}. Haiku if both conditions hold, else Sonnet."""
    c1 = h["f1"] >= s["f1"] - 0.03 - 1e-12
    c2 = h["agree"] >= s["agree"] - 0.02 - 1e-12
    return {"haiku_f1_within_0.03": c1, "haiku_agreement_ge_sonnet_minus_0.02": c2,
            "choice": MODELS["haiku"] if c1 and c2 else MODELS["sonnet"]}


def cmd_decide(_a):
    p = tuning_postings()
    full = pd.read_csv(MAIN_POSTINGS, usecols=["description"], encoding="utf-8-sig", keep_default_na=False)
    ratio = float(full.description.str.len().mean() / p.description.str.len().mean())
    led = K.rows(KEY)
    per, cost = {}, {}
    for m in MODELS:
        sc = [json.loads((OUT2 / f"{m}_rep{r}_score_TUNING.json").read_text()) for r in (1, 2)]
        ag = json.loads((OUT2 / f"{m}_agreement_rep2_vs_rep1.json").read_text())
        f1s = [x["micro"]["strict"]["f1"] for x in sc]
        per[m] = {"f1": float(np.mean(f1s)), "f1_rep1": f1s[0], "f1_rep2": f1s[1], "agree": ag["strict"]["f1"]}
        usd = sum(float(r["usd"]) for r in led if r["run_id"] in {run_id2(m, k, t) for k in (1, 2) for t in (1, 2)})
        pp = usd / (2 * len(p))
        cost[m] = {"usd_round2_incl_retries": round(usd, 6), "posting_runs": 2 * len(p),
                   "usd_per_posting": round(pp, 6), "projected_2000_usd": round(pp * FULL_N * ratio, 2)}
    res = {"label": SV.TUNING_LABEL, "rule": "Haiku 5.5 if its strict F1 >= Sonnet's - 0.03 AND its run-to-run strict "
                                             "F1 >= Sonnet's - 0.02; else Sonnet 5.5. Strict F1 = mean of rep 1 and "
                                             "rep 2 vs gold; run-to-run = rep 2 scored against rep 1.",
           "models": per, **model_rule(per["sonnet"], per["haiku"]),
           "cost": cost, "length_ratio_2000_vs_E01_E13": round(ratio, 4),
           "mean_chars": {"batch3s_2000": round(float(full.description.str.len().mean()), 1),
                          "E01_E13": round(float(p.description.str.len().mean()), 1)}}
    OUT2.mkdir(parents=True, exist_ok=True)
    (OUT2 / "model_decision.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("join-check")
    sub.add_parser("dry-run")
    sub.add_parser("agreement")
    for n in ("run", "collect", "score", "errors", "verb-breakdown"):
        r = sub.add_parser(n)
        r.add_argument("--rep", type=int, choices=(1, 2), required=True)
        if n in ("run", "collect"):
            r.add_argument("--live", action="store_true")
    for n in ("round2", "score2", "agreement2"):
        r = sub.add_parser(n)
        r.add_argument("--model", choices=tuple(MODELS), required=True)
        if n != "agreement2":
            r.add_argument("--rep", type=int, choices=(1, 2), required=True)
        if n == "round2":
            r.add_argument("--live", action="store_true")
    sub.add_parser("decide")
    a = ap.parse_args()
    {"join-check": cmd_join_check, "dry-run": cmd_dry_run, "run": run, "collect": collect, "score": cmd_score,
     "agreement": cmd_agreement, "errors": cmd_errors, "verb-breakdown": cmd_verb_breakdown, "round2": cmd_round2,
     "score2": cmd_score2, "agreement2": cmd_agreement2, "decide": cmd_decide}[a.cmd](a)


if __name__ == "__main__":
    main()
