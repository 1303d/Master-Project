"""Task extraction from our postings (offline development stage; prompt prompts/task_extraction_v1.txt).

  python scripts/extract_tasks.py freeze           # freeze 30 pilot postings (10 per sector) + input hashes, once
  python scripts/extract_tasks.py verify           # check the frozen pilot against data/batch/batch3s_2000.csv
  python scripts/extract_tasks.py label-sheets     # blank human labelling workbook (posting text; local only)
  python scripts/extract_tasks.py check-labels FILE  # format + verbatim-evidence check of a filled workbook
  python scripts/extract_tasks.py run              # DRY RUN (default): plan, offline cost estimate, assemble cache
  python scripts/extract_tasks.py run --live       # PAID: needs approval + the secrets file; submit + record ids
  python scripts/extract_tasks.py collect --live   # collect ended batches, then assemble
  (resume after any interruption = run the same command again; see src/batch_runner.py for the guarantees)

Inputs: data/batch/batch3s_2000.csv (masked description = the text the model sees and the offset basis; never
modified). Outputs (gitignored): data/batch/runs/tasks_v1_<model>_pilot30/ (batches.json, failures.jsonl, run.json,
task_statements.csv, posting_status.csv), cache/anthropic/task_extraction/, data/eval/task_gold/.
Pilot IDs + hashes (no text): data/task_extraction/pilot_30.csv + pilot_30_manifest.json.
"""
from __future__ import annotations

import argparse, hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import batch_runner as BR  # noqa: E402
import task_extraction as TE  # noqa: E402

POSTINGS = ROOT / "data/batch/batch3s_2000.csv"
IDS = ROOT / "data/batch/batch3s_2000_ids.csv"
PILOT_DIR = ROOT / "data/task_extraction"
PILOT, PILOT_MANIFEST = PILOT_DIR / "pilot_30.csv", PILOT_DIR / "pilot_30_manifest.json"
PROMPT = ROOT / "prompts/task_extraction_v1.txt"
CACHE = ROOT / "cache/anthropic/task_extraction"
RUNS = ROOT / "data/batch/runs"
GOLD_DIR = ROOT / "data/eval/task_gold"
PER_SECTOR, SEED = 10, "task_pilot_v1"
MODEL, EFFORT, MAX_TOKENS = "claude-sonnet-5-5", "medium", 16000
OUT_GUESS = 1500        # output tokens per posting for the OFFLINE estimate only (heuristic, unmeasured)
CHARS_PER_TOKEN = 3.5   # heuristic for the offline estimate; live runs use the free count_tokens endpoint
MAX_USD_PILOT = 0.50    # hard cap for one live submission (pilot)
BLANK_ROWS = 40


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_postings() -> pd.DataFrame:
    p = pd.read_csv(POSTINGS, encoding="utf-8-sig", keep_default_na=False, dtype={"n": int})
    ids = pd.read_csv(IDS)
    if list(p.posting_id) != list(ids.posting_id):
        sys.exit("batch3s_2000.csv does not match batch3s_2000_ids.csv: stopping")
    return p


# ---------------------------------------------------------------- freeze
def select_pilot(p: pd.DataFrame) -> pd.DataFrame:
    """10 per sector; inside a sector, role groups are taken in turn (round robin) and postings in
    sha256(SEED|posting_id) order, so the choice is deterministic and spreads over role groups."""
    p = p.assign(_h=[sha256_bytes(f"{SEED}|{x}".encode()) for x in p.posting_id])
    out = []
    for sec in sorted(p.sector.unique()):
        groups = {g: list(d.sort_values("_h").posting_id) for g, d in p[p.sector == sec].groupby("role_group")}
        order, picked = sorted(groups), []
        while len(picked) < PER_SECTOR and any(groups.values()):
            for g in order:
                if groups[g] and len(picked) < PER_SECTOR:
                    picked.append(groups[g].pop(0))
        out += picked
    return p.set_index("posting_id").loc[out].reset_index()


def freeze(force=False):
    if PILOT.exists() and not force:
        sys.exit(f"{PILOT} exists (frozen). Use `verify`; --force only to rebuild on purpose.")
    p = load_postings()
    s = select_pilot(p)
    s["description_sha256"] = [sha256_bytes(d.encode("utf-8")) for d in s.description]
    s["n_chars"] = s.description.str.len()
    PILOT_DIR.mkdir(parents=True, exist_ok=True)
    s[["posting_id", "n", "sector", "role_group", "n_chars", "description_sha256"]].to_csv(PILOT, index=False)
    m = {"created_at": BR.now(), "method": f"10 per sector, role groups round robin, order sha256('{SEED}|posting_id')",
         "source_file": str(POSTINGS.relative_to(ROOT)), "source_sha256": sha256_bytes(POSTINGS.read_bytes()),
         "pilot_file_sha256": sha256_bytes(PILOT.read_bytes()), "n": len(s),
         "by_sector": s.sector.value_counts().sort_index().to_dict(),
         "by_role_group": s.role_group.value_counts().sort_index().to_dict()}
    PILOT_MANIFEST.write_text(json.dumps(m, indent=1), encoding="utf-8")
    print(f"frozen {len(s)} postings -> {PILOT}\n{m['by_sector']}\n{m['by_role_group']}")


def pilot_postings() -> pd.DataFrame:
    if not PILOT.exists():
        sys.exit("no frozen pilot: run `freeze` first")
    m = json.loads(PILOT_MANIFEST.read_text(encoding="utf-8"))
    if sha256_bytes(PILOT.read_bytes()) != m["pilot_file_sha256"]:
        sys.exit(f"{PILOT} changed since freezing (sha256 mismatch): stopping")
    f = pd.read_csv(PILOT, dtype=str)
    p = load_postings().set_index("posting_id").loc[f.posting_id].reset_index()
    bad = [pid for pid, d, h in zip(p.posting_id, p.description, f.description_sha256)
           if sha256_bytes(d.encode("utf-8")) != h]
    if bad:
        sys.exit(f"{len(bad)} pilot posting texts differ from the frozen hashes, e.g. {bad[:3]}: stopping")
    return p


def verify():
    p = pilot_postings()
    m = json.loads(PILOT_MANIFEST.read_text(encoding="utf-8"))
    same_src = sha256_bytes(POSTINGS.read_bytes()) == m["source_sha256"]
    print(f"pilot OK: {len(p)} postings, every description matches its frozen sha256; "
          f"source file sha256 {'unchanged' if same_src else 'CHANGED (pilot texts still match)'}")


# ---------------------------------------------------------------- labelling sheets
RULES = [
    "Label ALL tasks in each posting, not only the main ones. Work blind: no model output is shown here.",
    "A task = an observable work activity of THIS job: verb + object (e.g. 'Draft discovery responses').",
    "One activity per row. Split different verbs ('design and implement' = 2 rows).",
    "task: short imperative phrase in the posting's words (3-12 words). Keep named tools/documents if stated.",
    "evidence: copy the shortest exact text from the posting (character for character). It is checked by a program.",
    "section: duties | requirements | preferred | summary | other.",
    "Not tasks: skills or tools alone, qualifications, years of experience, degrees, traits, benefits, company text.",
    "Requirements about the past or abilities ('5+ years building pipelines') are not tasks.",
    "If a posting has no tasks, write NONE in the first task cell. Use 'unsure' = y for borderline rows.",
    "Do not edit posting_id or the posting text. Add rows below the numbered ones if you need more.",
]


def label_sheets(out: Path | None, force=False):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    p = pilot_postings()
    out = out or GOLD_DIR / "task_gold_30_blank.xlsx"
    if out.exists() and not force:
        sys.exit(f"{out} exists (may already hold labels): not overwriting")
    out.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "how_to"
    ws.append(["Task gold labelling (task_extraction_v1 rules)"])
    ws["A1"].font = Font(bold=True)
    for r in RULES:
        ws.append([r])
    ws.column_dimensions["A"].width = 120
    ix = wb.create_sheet("index")
    ix.append(["sheet", "posting_id", "sector", "role_group", "title", "labeller", "done (y/n)"])
    for k, r in enumerate(p.itertuples(), 1):
        name = f"P{k:02d}"
        ix.append([name, r.posting_id, r.sector, r.role_group, r.title, "", ""])
        s = wb.create_sheet(name)
        s.append(["posting_id", r.posting_id, "sector", r.sector, "role_group", r.role_group])
        s.append(["title", r.title])
        s.append(["posting text (masked)"])
        s.append([r.description])
        s.merge_cells(start_row=4, start_column=1, end_row=4, end_column=6)
        s.cell(4, 1).alignment = Alignment(wrap_text=True, vertical="top")
        s.row_dimensions[4].height = min(409, 15 * (len(r.description) // 110 + r.description.count("\n") + 2))
        s.append([])
        s.append(["task_index", "task", "evidence (verbatim)", "section", "unsure (y/n)", "notes"])
        for c in range(1, 7):
            s.cell(6, c).font = Font(bold=True)
        for i in range(1, BLANK_ROWS + 1):
            s.append([i, "", "", "", "", ""])
        for col, w in zip("ABCDEF", (10, 45, 70, 14, 12, 30)):
            s.column_dimensions[col].width = w
    wb.save(out)
    print(f"blank labelling workbook: {len(p)} postings x {BLANK_ROWS} rows -> {out}")


def check_labels(path: Path):
    """Read a filled workbook; check sections and that every evidence is verbatim in the posting text."""
    from openpyxl import load_workbook
    texts = load_postings().set_index("posting_id").description
    wb = load_workbook(path, read_only=True, data_only=True)
    rows = []
    for name in [n for n in wb.sheetnames if n.startswith("P")]:
        ws = wb[name]
        vals = list(ws.iter_rows(values_only=True))
        pid = vals[0][1]
        for r in vals[6:]:
            task, ev, sec = [(str(x).strip() if x is not None else "") for x in r[1:4]]
            if not task:
                continue
            loc = TE.locate_evidence(texts[pid], ev) if task.upper() != "NONE" else {"match_type": "n/a"}
            rows.append({"sheet": name, "posting_id": pid, "task": task, "section": sec,
                         "section_ok": task.upper() == "NONE" or sec in TE.SECTIONS,
                         "evidence_match": loc["match_type"]})
    df = pd.DataFrame(rows)
    if df.empty:
        print("no labels yet")
        return
    print(f"{len(df)} labelled rows in {df.posting_id.nunique()} postings; evidence match "
          f"{df.evidence_match.value_counts().to_dict()}; bad section {int((~df.section_ok).sum())}")
    print(df[(df.evidence_match.isin(["none", "fuzzy"])) | ~df.section_ok][["sheet", "task", "section",
                                                                          "evidence_match"]].to_string())


# ---------------------------------------------------------------- run / collect / assemble
def runner(model) -> BR.BatchRunner:
    system = PROMPT.read_text(encoding="utf-8")
    settings = {"prompt_version": TE.PROMPT_VERSION, "effort": EFFORT, "max_tokens": MAX_TOKENS, "batch": True,
                "system_cache_control": "ephemeral_5m", "thinking": "model default (adaptive)",
                "structured_output": "json_schema strict",
                "schema_sha256": sha256_bytes(json.dumps(TE.SCHEMA, sort_keys=True).encode())}
    return BR.BatchRunner(RUNS / f"tasks_v1_{model}_pilot30", CACHE, model, system, TE.SCHEMA, settings,
                          MAX_TOKENS, EFFORT, check=lambda ans, c: TE.schema_problem(ans))


def pending_usd_all_runs() -> float:
    """Projected cost of batches submitted (or intended) but not collected, in any run folder."""
    tot = 0.0
    for f in [*RUNS.glob("*/batches.json"), *(ROOT / "data/eval/runs").glob("*/batches.json")]:
        tot += sum(b.get("projected_usd", 0) for b in json.loads(f.read_text()) if b["status"] in ("submitted", "intent"))
    return tot


def run(a):
    p = pilot_postings()
    if a.limit:
        p = p.head(a.limit)
    R = runner(a.model)
    req = dict(zip(p.posting_id, p.description))
    plan = R.plan(req, a.retry_invalid)
    print(f"{len(req)} postings: " + ", ".join(f"{k} {len(v)}" for k, v in plan.items()))
    from spend_tracker import cost, cumulative, BUDGET
    est_in = sum(len(R.system) + len(req[c]) for c in plan["todo"]) / CHARS_PER_TOKEN
    est = cost(a.model, {"input_tokens": est_in, "cache_write_5m": 0, "cache_write_1h": 0, "cache_read": 0,
                         "output_tokens": OUT_GUESS * len(plan["todo"])}, batch=True)
    print(f"offline estimate (heuristic: chars/{CHARS_PER_TOKEN}, {OUT_GUESS} output tokens/posting, no cache hits): "
          f"${est:.4f}; ledger ${cumulative():.2f} of ${BUDGET:.0f}; pending in other runs ${pending_usd_all_runs():.4f}")
    if plan["blocked_intent"]:
        print(f"BLOCKED: {len(plan['blocked_intent'])} postings are in a submission without a recorded batch id")
    if a.live:
        live_submit(a, R, req, plan)
    assemble(R, p, a.live)


def live_client():
    from env_file import load
    load()
    import anthropic
    return anthropic.Anthropic()


def live_submit(a, R, req, plan):
    import spend_tracker as S
    client = live_client()
    R.lock(a.force_unlock)
    try:
        R.resolve_intents("abandon" if a.abandon_intent else None)
        R.collect(client, req, lambda c, u: S.record(f"{TE.PROMPT_VERSION}_pilot30", a.model, c, u))
        plan = R.plan(req, a.retry_invalid)
        todo = plan["todo"]
        if not todo:
            print("nothing to submit")
            return
        n_in = [client.messages.count_tokens(**{k: v for k, v in R.params(req[c]).items() if k != "max_tokens"})
                .input_tokens for c in todo]
        proj = sum(S.cost(a.model, {"input_tokens": n, "cache_write_5m": 0, "cache_write_1h": 0, "cache_read": 0,
                                    "output_tokens": OUT_GUESS}, batch=True) for n in n_in)
        print(f"projected (count_tokens input, {OUT_GUESS} output guess): ${proj:.4f}")
        S.check_budget(proj + pending_usd_all_runs())
        if proj > a.max_usd:
            sys.exit(f"STOP: projected ${proj:.4f} is over --max-usd ${a.max_usd}")
        bid = R.submit(client, req, todo, proj)
        _write_run_json(R, a.model)
        print(f"submitted {bid} ({len(todo)} requests); collect later with `collect --live`")
    finally:
        R.unlock()


def collect(a):
    import spend_tracker as S
    p = pilot_postings()
    R = runner(a.model)
    req = dict(zip(p.posting_id, p.description))
    client = live_client()
    R.lock(a.force_unlock)
    try:
        print(R.collect(client, req, lambda c, u: S.record(f"{TE.PROMPT_VERSION}_pilot30", a.model, c, u)))
        S.write_md()
    finally:
        R.unlock()
    assemble(R, p, True)


def _write_run_json(R, model):
    R.run_dir.mkdir(parents=True, exist_ok=True)
    BR._write_json(R.run_dir / "run.json", {
        "prompt": PROMPT.name, "prompt_version": TE.PROMPT_VERSION, "prompt_sha256": R.prompt_sha, "model": model,
        "provider": "anthropic", "api": "Message Batches", "settings": R.settings,
        "postings_file": str(POSTINGS.relative_to(ROOT)), "pilot_manifest": json.loads(PILOT_MANIFEST.read_text()),
        "written_at": BR.now()})


def assemble(R, p, live):
    """Statement rows (all statuses) + one status row per posting, from the cache and the run state."""
    st = R.state()
    in_flight = {c for b in st if b["status"] == "submitted" for c in b["posting_ids"]}
    intent = {c for b in st if b["status"] == "intent" for c in b["posting_ids"]}
    last_fail = {f["custom_id"]: f for f in R.failures()}
    rows, status = [], []
    for r in p.itertuples():
        c = R.cached(r.description)
        if c is not None:
            g = TE.gate(r.posting_id, r.description, c["output"])
            rows += [{**x, "model": c["model"], "batch_id": c["batch_id"]} for x in g]
            acc = sum(x["status"] in ("accepted", "review") for x in g)
            status.append({"posting_id": r.posting_id, "sector": r.sector, "status": "done" if g else "no_tasks",
                           "n_items": len(g), "n_kept": acc, "n_review": sum(x["status"] == "review" for x in g),
                           "n_rejected": len(g) - acc, "batch_id": c["batch_id"]})
            continue
        s = ("in_flight" if r.posting_id in in_flight else "blocked_intent" if r.posting_id in intent else
             ("failed_" + last_fail[r.posting_id]["kind"]) if r.posting_id in last_fail else "not_run")
        status.append({"posting_id": r.posting_id, "sector": r.sector, "status": s, "n_items": 0, "n_kept": 0,
                       "n_review": 0, "n_rejected": 0, "batch_id": last_fail.get(r.posting_id, {}).get("batch_id", "")})
    R.run_dir.mkdir(parents=True, exist_ok=True)
    cols = TE.ROW_COLUMNS + ["model", "batch_id"]
    pd.DataFrame(rows, columns=cols).to_csv(R.run_dir / "task_statements.csv", index=False)
    sdf = pd.DataFrame(status)
    sdf.to_csv(R.run_dir / "posting_status.csv", index=False)
    print(f"assembled ({'live' if live else 'dry run'}): postings {sdf.status.value_counts().to_dict()}; "
          f"statements {len(rows)}" + (f" {pd.Series([x['status'] for x in rows]).value_counts().to_dict()}"
                                       if rows else "") + f" -> {R.run_dir}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--force", action="store_true")
    sub.add_parser("verify")
    ls = sub.add_parser("label-sheets")
    ls.add_argument("--out", type=Path)
    ls.add_argument("--force", action="store_true")
    cl = sub.add_parser("check-labels")
    cl.add_argument("file", type=Path)
    for name in ("run", "collect"):
        r = sub.add_parser(name)
        r.add_argument("--model", default=MODEL)
        r.add_argument("--live", action="store_true", help="paid API use (needs approval and the secrets file)")
        r.add_argument("--limit", type=int)
        r.add_argument("--max-usd", type=float, default=MAX_USD_PILOT)
        r.add_argument("--retry-invalid", action="store_true")
        r.add_argument("--abandon-intent", action="store_true")
        r.add_argument("--force-unlock", action="store_true")
    a = ap.parse_args()
    if a.cmd == "freeze":
        freeze(a.force)
    elif a.cmd == "verify":
        verify()
    elif a.cmd == "label-sheets":
        label_sheets(a.out, a.force)
    elif a.cmd == "check-labels":
        check_labels(a.file)
    elif a.cmd == "run":
        run(a)
    else:
        if not a.live:
            sys.exit("collect talks to the API: add --live (approval needed)")
        collect(a)


if __name__ == "__main__":
    main()
