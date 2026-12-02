"""Task extraction from our postings (offline development stage; prompt prompts/task_extraction_v2.txt;
v1 prompt kept unchanged).

  python scripts/extract_tasks.py freeze           # freeze 30 pilot postings (10 per sector) + input hashes, once
  python scripts/extract_tasks.py verify           # check the frozen pilot against data/batch/batch3s_2000.csv
  python scripts/extract_tasks.py label-sheets     # blank v2 labelling workbook (posting text; local only)
  python scripts/extract_tasks.py check-labels FILE  # format + verbatim-evidence check of a filled workbook
  python scripts/extract_tasks.py run              # DRY RUN (default): plan, offline cost estimate, assemble cache
  python scripts/extract_tasks.py run --live       # PAID: needs approval + the secrets file; submit + record ids
  python scripts/extract_tasks.py collect --live   # collect ended batches, then assemble
  python scripts/extract_tasks.py adopt-batch msgbatch_... --intent-id ID   # record a batch id seen in the Console
  python scripts/extract_tasks.py reassemble       # OFFLINE: snapshot current outputs, re-run the gate on cached answers
  python scripts/extract_tasks.py freeze-eval      # freeze the 25-posting evaluation set (pilot minus the 5 smoke)
  python scripts/extract_tasks.py verify-eval      # check set + prompt + schema + gate + settings are still frozen
  python scripts/extract_tasks.py label-sheets --set eval25   # blind labelling workbook for the 25 (local only)
  python scripts/extract_tasks.py run --set eval25 [--live]   # later, separately approved: run exactly the 25
  python scripts/extract_tasks.py collect --set eval25 --live  # collect ONLY the eval25 run's batches
  (--set eval25 always uses its own run folder tasks_v2_<model>_eval25/ and ledger run id task_extraction_v2_eval25;
   the pilot / smoke folder tasks_v2_<model>_pilot30/ is never read or written by eval25 commands. The request cache
   is shared, so an identical request is never paid twice. run / collect / adopt-batch / reassemble all take --set.)
  python scripts/extract_tasks.py run --limit 5    # smoke subset: sectors taken in turn (2 / 2 / 1), frozen order
  (resume after any interruption = run the same command again; see src/batch_runner.py for the guarantees)

Inputs: data/batch/batch3s_2000.csv (masked description = the text the model sees and the offset basis; never
modified). Outputs (gitignored): data/batch/runs/tasks_v2_<model>_pilot30/ (batches.json, failures.jsonl, run.json,
task_statements.csv, posting_status.csv), cache/anthropic/task_extraction/, data/eval/task_gold/.
Pilot IDs + hashes (no text): data/task_extraction/pilot_30.csv + pilot_30_manifest.json.

Spend safety (live): the run-wide cap --max-usd (default 0.50) bounds completed spend of this run folder + its
pending reservations + the new worst case, and the $25 budget bounds all ledger spend + all pending reservations +
the new worst case. Both are checked and the reservation (intent) written under spend_tracker.spend_lock(). A create
call that fails keeps its reservation until `adopt-batch` or `--abandon-intent`. Older submit paths that are NOT
covered by this: see the "Protection levels" note in scripts/spend_tracker.py.
"""
from __future__ import annotations

import argparse, hashlib, json, re, sys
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
PROMPT = ROOT / "prompts/task_extraction_v2.txt"     # v1 file kept unchanged
CACHE = ROOT / "cache/anthropic/task_extraction"
RUNS = ROOT / "data/batch/runs"
GOLD_DIR = ROOT / "data/eval/task_gold"
PER_SECTOR, SEED = 10, "task_pilot_v1"
MODEL, EFFORT, MAX_TOKENS = "claude-sonnet-5-5", "medium", 16000
CHARS_PER_TOKEN = 3.5   # heuristic for the offline (dry-run) input estimate; live runs use count_tokens
MAX_USD_PILOT = 0.50    # RUN-WIDE cap: completed spend of this run folder + its pending reservations + new worst case
RUN_TAG = "pilot30"          # pilot / smoke run folder + ledger run id
EVAL_RUN_TAG = "eval25"      # the frozen evaluation set gets its OWN run folder + ledger run id (never the smoke one)
BLANK_ROWS = 40
EVAL_SET, EVAL_MANIFEST = PILOT_DIR / "eval_25.csv", PILOT_DIR / "eval_25_manifest.json"
SMOKE_N = 5                         # the smoke test ran select_limit(pilot, 5); those postings are excluded
EVAL_BLANK_ROWS = 60
EVAL_LABEL_SEED = "task_eval25_label_order"
STATUS_VALUES = ("not_started", "in_progress", "complete_with_tasks", "complete_no_tasks")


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


def select_limit(p: pd.DataFrame, n: int | None) -> pd.DataFrame:
    """First n postings taking sectors in turn (sorted sector names), each sector in its frozen order: --limit 5
    on the frozen pilot gives AI/Data 2, IT 2, Legal 1. The frozen pilot file itself is not changed."""
    if not n:
        return p
    queues = {s: list(d.index) for s, d in p.groupby("sector", sort=True)}
    pick = []
    while len(pick) < n and any(queues.values()):
        for s in queues:
            if queues[s] and len(pick) < n:
                pick.append(queues[s].pop(0))
    return p.loc[pick].reset_index(drop=True)


def worst_case_usd(model: str, input_tokens: float, max_tokens: int = MAX_TOKENS) -> float:
    """Upper bound for one batch request: every input token priced at the 5-minute cache-WRITE rate (the highest
    input-side rate this request can incur) and the full max_tokens of output (thinking + answer). Prices come
    from scripts/spend_tracker.PRICES (page checked 2026-11-15, not re-verified here)."""
    import spend_tracker as S
    return S.cost(model, {"input_tokens": 0, "cache_write_5m": input_tokens, "cache_write_1h": 0, "cache_read": 0,
                          "output_tokens": max_tokens}, batch=True)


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


# ---------------------------------------------------------------- evaluation set (frozen)
def _rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()   # '/' on every OS: frozen manifests store POSIX paths (2026-12-02 fix)
    except ValueError:
        return str(path)


def frozen_config(R) -> dict:
    """Everything that defines the evaluated system. A live eval run stops if any of it differs from the manifest."""
    return {"model": R.model, "effort": EFFORT, "max_tokens": MAX_TOKENS, "api": "Message Batches",
            "prompt_file": _rel(PROMPT), "prompt_version": TE.PROMPT_VERSION,
            "prompt_sha256": R.prompt_sha, "schema_sha256": BR.schema_sha256(TE.SCHEMA),
            "gate_version": TE.GATE_VERSION,
            "gate_source_sha256": sha256_bytes((ROOT / "src/task_extraction.py").read_bytes()),
            "settings": R.settings}


def freeze_eval():
    if EVAL_SET.exists() or EVAL_MANIFEST.exists():
        sys.exit(f"{EVAL_SET.name} already frozen. Use `verify-eval`; never rebuild an evaluation set in place.")
    p = pilot_postings()                                   # verifies the pilot file and every text hash
    smoke = list(select_limit(p, SMOKE_N).posting_id)
    e = p[~p.posting_id.isin(smoke)].copy()
    e["description_sha256"] = [sha256_bytes(d.encode("utf-8")) for d in e.description]
    e["n_chars"] = e.description.str.len()
    e[["posting_id", "n", "sector", "role_group", "n_chars", "description_sha256"]].to_csv(EVAL_SET, index=False)
    R = runner(MODEL)
    m = {"created_at": BR.now(), "n": len(e),
         "derived_from": {"pilot_file": _rel(PILOT), "pilot_file_sha256": sha256_bytes(PILOT.read_bytes()),
                          "pilot_manifest_sha256": sha256_bytes(PILOT_MANIFEST.read_bytes())},
         "excluded_smoke": {"rule": f"select_limit(pilot, {SMOKE_N}) = the postings of the live smoke test",
                            "posting_ids": smoke},
         "eval_file_sha256": sha256_bytes(EVAL_SET.read_bytes()),
         "by_sector": e.sector.value_counts().sort_index().to_dict(),
         "by_role_group": e.role_group.value_counts().sort_index().to_dict(),
         "frozen_config": frozen_config(R)}
    BR._write_json(EVAL_MANIFEST, m)
    print(f"frozen {len(e)} evaluation postings -> {EVAL_SET}\n{m['by_sector']}")


def eval_postings() -> pd.DataFrame:
    if not EVAL_SET.exists():
        sys.exit("no frozen evaluation set: run `freeze-eval` first")
    m = json.loads(EVAL_MANIFEST.read_text(encoding="utf-8"))
    if sha256_bytes(EVAL_SET.read_bytes()) != m["eval_file_sha256"]:
        sys.exit(f"{EVAL_SET} changed since freezing (sha256 mismatch): stopping")
    if sha256_bytes(PILOT_MANIFEST.read_bytes()) != m["derived_from"]["pilot_manifest_sha256"]:
        sys.exit(f"{PILOT_MANIFEST} changed since the evaluation set was frozen: stopping")
    f = pd.read_csv(EVAL_SET, dtype=str)
    if set(f.posting_id) & set(m["excluded_smoke"]["posting_ids"]):
        sys.exit("evaluation set overlaps the smoke postings: stopping")
    p = pilot_postings().set_index("posting_id").loc[f.posting_id].reset_index()
    bad = [pid for pid, d, h in zip(p.posting_id, p.description, f.description_sha256)
           if sha256_bytes(d.encode("utf-8")) != h]
    if bad:
        sys.exit(f"{len(bad)} evaluation texts differ from the frozen hashes, e.g. {bad[:3]}: stopping")
    return p


def eval_config_problems(R) -> list[str]:
    want = json.loads(EVAL_MANIFEST.read_text(encoding="utf-8"))["frozen_config"]
    have = frozen_config(R)
    return [f"{k}: frozen {want.get(k)!r} != now {have.get(k)!r}" for k in sorted(set(want) | set(have))
            if want.get(k) != have.get(k)]


def verify_eval():
    p = eval_postings()
    probs = eval_config_problems(runner(MODEL))
    print(f"evaluation set OK: {len(p)} postings {p.sector.value_counts().sort_index().to_dict()}, texts match hashes, "
          f"no overlap with the smoke postings")
    print("frozen config: " + ("OK (prompt, schema, gate, settings unchanged)" if not probs else
                               "CHANGED:\n  " + "\n  ".join(probs)))
    return probs


# ---------------------------------------------------------------- labelling sheets
RULES = [   # v2 rules (task_extraction_v2); the v1 workbook task_gold_30_blank.xlsx keeps its own v1 text
    "Label ALL tasks in each posting, not only the main ones. Work blind: no model output is shown here.",
    "A task = an observable work activity of THIS job: verb + object (e.g. 'Draft discovery responses').",
    "One activity per row. Split different verbs ('design and implement' = 2 rows).",
    "task: short imperative phrase in the posting's words. Usually 3-12 words; use more when needed to keep a "
    "named tool, system, document, object or condition the posting states. Never pad.",
    "Keep assist / help / support wording: 'Help maintain case files' stays 'Help maintain case files'.",
    "responsibility: assist (worker assists/helps/supports others), lead (the evidence itself says lead, supervise, "
    "manage people, direct or oversee), else perform. Decide from the evidence only, never from the job title.",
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
    out = out or GOLD_DIR / "task_gold_30_v2_blank.xlsx"
    if out.exists() and not force:
        sys.exit(f"{out} exists (may already hold labels): not overwriting")
    out.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "how_to"
    ws.append([f"Task gold labelling ({TE.PROMPT_VERSION} rules)"])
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
        s.append(["task_index", "task", "evidence (verbatim)", "section", "responsibility", "unsure (y/n)", "notes"])
        for c in range(1, 8):
            s.cell(6, c).font = Font(bold=True)
        for i in range(1, BLANK_ROWS + 1):
            s.append([i, "", "", "", "", "", ""])
        for col, w in zip("ABCDEFG", (10, 45, 70, 14, 14, 12, 30)):
            s.column_dimensions[col].width = w
    wb.save(out)
    print(f"blank labelling workbook: {len(p)} postings x {BLANK_ROWS} rows -> {out}")


EVAL_RULES = [
    "BLIND LABELLING: no model output is shown here and you must not look at any model output for these postings "
    "until your labels are handed in and locked.",
    "COMPLETION: set annotation_status on every sheet. not_started / in_progress = not labelled yet (excluded). "
    "complete_with_tasks = every task row is filled. complete_no_tasks = you read the posting and it states no "
    "tasks (leave the task rows empty). An empty sheet is NEVER read as 'no tasks'.",
    "Fill labeller (your name or initials) and completed_on (YYYY-MM-DD) when a sheet is complete.",
] + RULES + [
    "Rules source: prompts/task_extraction_v2.txt (the evaluated prompt). Label what the posting says, not what you "
    "think a model would extract.",
]


def label_sheets_eval(out: Path | None, force=False):
    """Blind workbook for the frozen 25: posting text, v2 rules, task / evidence / section / responsibility rows and
    a required annotation_status per posting. Postings in a fixed shuffled order (sectors mixed)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.worksheet.datavalidation import DataValidation
    p = eval_postings()
    p = p.assign(_h=[sha256_bytes(f"{EVAL_LABEL_SEED}|{x}".encode()) for x in p.posting_id]).sort_values("_h")
    out = out or GOLD_DIR / "task_gold_25_eval_v2_blank.xlsx"
    if out.exists() and not force:
        sys.exit(f"{out} exists (may already hold labels): not overwriting")
    out.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "how_to"
    ws.append([f"Task gold labelling, evaluation set eval_25 ({TE.PROMPT_VERSION} rules)"])
    ws["A1"].font = Font(bold=True)
    for r in EVAL_RULES:
        ws.append([r])
    ws.column_dimensions["A"].width = 130
    ix = wb.create_sheet("index")
    ix.append(["sheet", "posting_id", "sector", "role_group", "title", "annotation_status", "task rows filled",
               "labeller"])
    last = 7 + EVAL_BLANK_ROWS
    for k, r in enumerate(p.itertuples(), 1):
        name = f"E{k:02d}"
        ix.append([name, r.posting_id, r.sector, r.role_group, r.title, f"='{name}'!B3",
                   f"=COUNTA('{name}'!B8:B{last})", f"='{name}'!D3"])
        s = wb.create_sheet(name)
        s.append(["posting_id", r.posting_id, "sector", r.sector, "role_group", r.role_group])
        s.append(["title", r.title])
        s.append(["annotation_status", "not_started", "labeller", "", "completed_on", ""])
        s.append(["posting text (masked) - do not edit"])
        s.append([r.description])
        s.merge_cells(start_row=5, start_column=1, end_row=5, end_column=7)
        s.cell(5, 1).alignment = Alignment(wrap_text=True, vertical="top")
        s.row_dimensions[5].height = min(409, 15 * (len(r.description) // 120 + r.description.count("\n") + 2))
        s.append([])
        s.append(["task_index", "task", "evidence (verbatim)", "section", "responsibility", "unsure (y/n)", "notes"])
        for c in range(1, 8):
            s.cell(7, c).font = Font(bold=True)
        s.cell(3, 1).font = Font(bold=True)
        for i in range(1, EVAL_BLANK_ROWS + 1):
            s.append([i, "", "", "", "", "", ""])
        for rng, vals in ((f"B3", STATUS_VALUES), (f"D8:D{last}", TE.SECTIONS), (f"E8:E{last}", TE.RESPONSIBILITY),
                          (f"F8:F{last}", ("y", "n"))):
            dv = DataValidation(type="list", formula1='"' + ",".join(vals) + '"', allow_blank=True)
            dv.add(rng)
            s.add_data_validation(dv)
        for col, w in zip("ABCDEFG", (18, 45, 70, 14, 14, 12, 30)):
            s.column_dimensions[col].width = w
    wb.save(out)
    print(f"blind evaluation workbook: {len(p)} postings x {EVAL_BLANK_ROWS} rows, annotation_status required -> {out}")


def check_labels(path: Path):
    """Read a filled workbook (v1 or v2 layout); check sections, responsibility (v2) and verbatim evidence."""
    from openpyxl import load_workbook
    texts = load_postings().set_index("posting_id").description
    wb = load_workbook(path, read_only=True, data_only=True)
    rows = []
    for name in [n for n in wb.sheetnames if re.fullmatch(r"[PE]\d+", n)]:
        ws = wb[name]
        vals = list(ws.iter_rows(values_only=True))
        pid = vals[0][1]
        hdr = next((i for i, r in enumerate(vals) if r and r[0] == "task_index"), 5)
        v2 = "responsibility" in [str(x) for x in vals[hdr] if x is not None]
        status = vals[2][1] if len(vals) > 2 and vals[2] and vals[2][0] == "annotation_status" else None
        n_rows = sum(1 for r in vals[hdr + 1:] if len(r) > 1 and r[1] not in (None, ""))
        if status is not None:
            problem = ("tasks filled but status says no tasks" if status == "complete_no_tasks" and n_rows else
                       "status complete_with_tasks but no task rows" if status == "complete_with_tasks" and not n_rows
                       else "unknown status" if status not in STATUS_VALUES else "")
            rows.append({"sheet": name, "posting_id": pid, "task": f"[status: {status}] {problem}".strip(),
                         "section": "", "section_ok": not problem, "responsibility_ok": True,
                         "evidence_match": "status"})
        for r in vals[hdr + 1:]:
            task, ev, sec = [(str(x).strip() if x is not None else "") for x in r[1:4]]
            if not task:
                continue
            resp = (str(r[4]).strip() if len(r) > 4 and r[4] is not None else "") if v2 else ""
            none = task.upper() == "NONE"
            loc = TE.locate_evidence(texts[pid], ev) if not none else {"match_type": "n/a"}
            rows.append({"sheet": name, "posting_id": pid, "task": task, "section": sec,
                         "section_ok": none or sec in TE.SECTIONS,
                         "responsibility_ok": none or not v2 or resp in TE.RESPONSIBILITY,
                         "evidence_match": loc["match_type"]})
    df = pd.DataFrame(rows)
    if df.empty:
        print("no labels yet")
        return
    st = df[df.evidence_match == "status"]
    if len(st):
        print("annotation_status: " + str(st.task.str.extract(r"\[status: (\w+)\]")[0].value_counts().to_dict())
              + f"; status problems {int((~st.section_ok).sum())}")
        for r in st[~st.section_ok].itertuples():
            print(f"  {r.sheet} {r.posting_id}: {r.task}")
    df = df[df.evidence_match != "status"]
    if df.empty:
        print("no task rows yet")
        return
    print(f"{len(df)} labelled task rows in {df.posting_id.nunique()} postings; evidence match "
          f"{df.evidence_match.value_counts().to_dict()}; bad section {int((~df.section_ok).sum())}; "
          f"bad responsibility {int((~df.responsibility_ok).sum())}")
    print(df[(df.evidence_match.isin(["none", "fuzzy", "case_insensitive", "normalized"])) | ~df.section_ok
             | ~df.responsibility_ok][["sheet", "task", "section", "evidence_match"]].to_string())


# ---------------------------------------------------------------- run / collect / assemble
def run_tag(set_name: str = "pilot") -> str:
    """Run folder / ledger tag of a posting set: 'pilot' -> RUN_TAG (smoke + pilot), 'eval25' -> EVAL_RUN_TAG."""
    if set_name not in ("pilot", "eval25"):
        raise ValueError(f"unknown set {set_name!r}")
    return EVAL_RUN_TAG if set_name == "eval25" else RUN_TAG


def set_postings(set_name: str = "pilot") -> pd.DataFrame:
    return eval_postings() if set_name == "eval25" else pilot_postings()


def runner(model, set_name: str = "pilot") -> BR.BatchRunner:
    """Run folder depends on the set; the request cache (CACHE, keyed by model + prompt + settings + text) is shared."""
    system = PROMPT.read_text(encoding="utf-8")
    settings = {"prompt_version": TE.PROMPT_VERSION, "effort": EFFORT, "max_tokens": MAX_TOKENS, "batch": True,
                "system_cache_control": "ephemeral_5m", "thinking": "model default (adaptive)",
                "structured_output": "json_schema strict", "schema_sha256": BR.schema_sha256(TE.SCHEMA)}
    ver = TE.PROMPT_VERSION.rsplit("_", 1)[-1]                       # "v2"
    R = BR.BatchRunner(RUNS / f"tasks_{ver}_{model}_{run_tag(set_name)}", CACHE, model, system, TE.SCHEMA, settings,
                       MAX_TOKENS, EFFORT, check=lambda ans, c: TE.schema_problem(ans))
    if set_name == "eval25" and RUN_TAG == EVAL_RUN_TAG:
        raise ValueError("eval25 must not share the pilot / smoke run folder")
    return R


def run_id(set_name: str = "pilot") -> str:
    return f"{TE.PROMPT_VERSION}_{run_tag(set_name)}"


def recorder(model, set_name: str = "pilot"):
    """Ledger recorder with a durable event id per billed response (idempotent on re-collection)."""
    import spend_tracker as S
    rid = run_id(set_name)
    return lambda c, u, eid: S.record(rid, model, c, u, event_id=eid)


def batch_files() -> list[Path]:
    return [*RUNS.glob("*/batches.json"), *(ROOT / "data/eval/runs").glob("*/batches.json")]


def spend_status(R) -> dict:
    """Completed + reserved spend, read under the spend lock (re-entrant: callers may already hold it).

    run_spent    ledger rows whose event id belongs to a batch of THIS run folder (actual, collected responses)
    run_pending  this folder's outstanding reservations (BR.pending_usd: released per request once recorded)
    all_*        the same over the whole ledger and every batches.json (task runs + older claude_batch_eval runs)"""
    import spend_tracker as S
    with S.spend_lock():
        ledger = S.rows()
        recorded = {r.get("event_id") for r in ledger if r.get("event_id")}
        mine = {b["batch_id"] for b in R.state() if b.get("batch_id")}
        run_spent = sum(float(r["usd"]) for r in ledger
                        if r.get("event_id") and BR.batch_of_event(r["event_id"]) in mine)
        return {"run_spent": run_spent, "run_pending": BR.pending_usd(R.state(), recorded),
                "all_spent": sum(float(r["usd"]) for r in ledger),
                "all_pending": sum(BR.pending_usd(json.loads(f.read_text()), recorded) for f in batch_files()),
                "budget": S.BUDGET}


def pending_usd_all_runs() -> float:
    """Outstanding reservations in every run folder (kept for callers and tests)."""
    import spend_tracker as S
    with S.spend_lock():
        recorded = S.recorded_event_ids()
        return sum(BR.pending_usd(json.loads(f.read_text()), recorded) for f in batch_files())


def enforce_caps(R, new_usd: float, max_usd: float) -> dict:
    """Stop unless BOTH hold (call with spend_lock held, then reserve before releasing it):
      run cap:     run_spent + run_pending + new <= max_usd
      budget:      all_spent + all_pending + new <= BUDGET"""
    st = spend_status(R)
    run_total = st["run_spent"] + st["run_pending"] + new_usd
    all_total = st["all_spent"] + st["all_pending"] + new_usd
    print(f"run cap: spent ${st['run_spent']:.4f} + pending ${st['run_pending']:.4f} + new ${new_usd:.4f} = "
          f"${run_total:.4f} (cap ${max_usd}); budget: spent ${st['all_spent']:.4f} + pending "
          f"${st['all_pending']:.4f} + new ${new_usd:.4f} = ${all_total:.4f} (budget ${st['budget']:.2f})")
    if run_total > max_usd + 1e-12:
        sys.exit(f"STOP: run total ${run_total:.4f} would pass the run cap --max-usd ${max_usd}")
    if all_total > st["budget"] + 1e-12:
        sys.exit(f"STOP: this would pass the ${st['budget']:.0f} budget (spent + pending + new)")
    return st


def run(a):
    set_name = getattr(a, "set", "pilot")
    p = select_limit(set_postings(set_name), a.limit)
    R = runner(a.model, set_name)
    print(f"set {set_name}: run folder {_rel(R.run_dir)}, ledger run id {run_id(set_name)}")
    if set_name == "eval25":
        probs = eval_config_problems(R)
        if probs:
            msg = "frozen evaluation config changed:\n  " + "\n  ".join(probs)
            if a.live:
                sys.exit("STOP: " + msg)
            print("WARNING (dry run): " + msg)
    req = dict(zip(p.posting_id, p.description))
    plan = R.plan(req, a.retry_invalid)
    print(f"{len(req)} postings {p.sector.value_counts().sort_index().to_dict()}: "
          + ", ".join(f"{k} {len(v)}" for k, v in plan.items()))
    est = sum(worst_case_usd(a.model, (len(R.system) + len(req[c])) / CHARS_PER_TOKEN) for c in plan["todo"])
    st = spend_status(R)
    print(f"offline WORST-CASE estimate ({len(plan['todo'])} requests; input chars/{CHARS_PER_TOKEN} at the cache-write "
          f"rate, {MAX_TOKENS} output tokens each, batch 50%): ${est:.4f}")
    print(f"run cap: spent ${st['run_spent']:.4f} + pending ${st['run_pending']:.4f} + new ${est:.4f} = "
          f"${st['run_spent'] + st['run_pending'] + est:.4f} vs --max-usd ${a.max_usd}; budget: spent "
          f"${st['all_spent']:.2f} + pending ${st['all_pending']:.4f} of ${st['budget']:.0f}")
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
    S.require_event_column()          # before anything is spent: collection must be able to record event ids
    client = live_client()
    R.lock(a.force_unlock)
    try:
        R.resolve_intents("abandon" if a.abandon_intent else None)
        R.collect(client, req, recorder(a.model, getattr(a, "set", "pilot")))
        plan = R.plan(req, a.retry_invalid)
        todo = plan["todo"]
        if not todo:
            print("nothing to submit")
            return
        n_in = [client.messages.count_tokens(**{k: v for k, v in R.params(req[c]).items() if k != "max_tokens"})
                .input_tokens for c in todo]
        new = {c: worst_case_usd(a.model, n) for c, n in zip(todo, n_in)}
        proj = sum(new.values())
        print(f"projected WORST CASE (count_tokens input at cache-write rate + {MAX_TOKENS} output each): ${proj:.4f}")
        with S.spend_lock():              # check + durable reservation are one step for every task run
            enforce_caps(R, proj, a.max_usd)
            intent = R.reserve(req, todo, new)
        bid = R.send(client, intent, req)  # outside the lock; on error the reservation stays (uncertain outcome)
        _write_run_json(R, a.model, getattr(a, "set", "pilot"))
        print(f"submitted {bid} ({len(todo)} requests); collect later with `collect --live`")
    finally:
        R.unlock()


def collect(a):
    import spend_tracker as S
    S.require_event_column()
    set_name = getattr(a, "set", "pilot")
    p = set_postings(set_name)
    R = runner(a.model, set_name)
    if set_name == "eval25" and eval_config_problems(R):
        sys.exit("STOP: frozen evaluation config changed: " + "; ".join(eval_config_problems(R)))
    req = dict(zip(p.posting_id, p.description))
    client = live_client()
    R.lock(a.force_unlock)
    try:
        print(R.collect(client, req, recorder(a.model, set_name)))
        S.write_md()
    finally:
        R.unlock()
    assemble(R, p, True)


def adopt(a):
    """Offline: record a batch id seen in the Console for an open intent (see BatchRunner.adopt_batch)."""
    R = runner(a.model, getattr(a, "set", "pilot"))
    R.lock(a.force_unlock)
    try:
        R.adopt_batch(a.intent_id, a.batch_id)
    finally:
        R.unlock()
    print(f"recorded {a.batch_id} for intent {a.intent_id}; results are checked against the intent at `collect --live`")


def _write_run_json(R, model, set_name: str = "pilot"):
    R.run_dir.mkdir(parents=True, exist_ok=True)
    extra = ({"eval_set": _rel(EVAL_SET), "eval_set_sha256": sha256_bytes(EVAL_SET.read_bytes()),
              "eval_manifest_sha256": sha256_bytes(EVAL_MANIFEST.read_bytes())} if set_name == "eval25" else {})
    BR._write_json(R.run_dir / "run.json", {
        "set": set_name, "run_id": run_id(set_name), **extra,
        "prompt": PROMPT.name, "prompt_version": TE.PROMPT_VERSION, "prompt_sha256": R.prompt_sha, "model": model,
        "provider": "anthropic", "api": "Message Batches", "settings": R.settings,
        "projection": "worst case: input at 5m cache-write rate + max_tokens output, batch 50%; prices from "
                      "spend_tracker.PRICES (checked 2026-11-15)", "max_usd_per_submission": MAX_USD_PILOT,
        "postings_file": str(POSTINGS.relative_to(ROOT)), "pilot_manifest": json.loads(PILOT_MANIFEST.read_text()),
        "written_at": BR.now()})


def snapshot_outputs(R) -> Path | None:
    """Copy task_statements.csv + posting_status.csv to snapshots/<their gate_version>/ (with sha256 manifest) before
    they are rebuilt. Outputs written before gate_v2.1 have no gate_version column: they are 'gate_v2.0'."""
    files = [R.run_dir / "task_statements.csv", R.run_dir / "posting_status.csv"]
    if not all(f.exists() for f in files):
        return None
    t = pd.read_csv(files[0], keep_default_na=False, dtype=str)
    ver = t.gate_version.iloc[0] if "gate_version" in t.columns and len(t) else "gate_v2.0"
    d = R.run_dir / "snapshots" / ver
    sums = {f.name: sha256_bytes(f.read_bytes()) for f in files}
    if d.exists():
        old = json.loads((d / "manifest.json").read_text())["sha256"]
        held = {n: sha256_bytes((d / n).read_bytes()) for n in old if (d / n).exists()}
        if held != old:
            sys.exit(f"{d}: snapshot files no longer match their manifest: check by hand")
        if old != sums:
            sys.exit(f"{d} exists with different content: not overwriting a snapshot")
        return d
    d.mkdir(parents=True)
    for f in files:
        (d / f.name).write_bytes(f.read_bytes())
    BR._write_json(d / "manifest.json", {"gate_version": ver, "created_at": BR.now(), "sha256": sums,
                                          "rows": len(t)})
    return d


def reassemble(a):
    """Offline: snapshot the current outputs, then rebuild them from the cached model answers with the current gate
    (no API call). Task ids come from the item position in the cached answer, so they must not change: checked."""
    set_name = getattr(a, "set", "pilot")
    R = runner(a.model, set_name)
    snap = snapshot_outputs(R)
    old_ids = (list(pd.read_csv(snap / "task_statements.csv", dtype=str).task_statement_id) if snap else [])
    assemble(R, set_postings(set_name), False, label=f"reassembled from cache, {TE.GATE_VERSION}")
    new_ids = list(pd.read_csv(R.run_dir / "task_statements.csv", dtype=str).task_statement_id)
    if snap is None:
        print("no earlier outputs: nothing to compare")
    elif old_ids == new_ids:
        print(f"snapshot {snap}; task ids identical ({len(new_ids)})")
    else:
        m = pd.DataFrame({"old_task_statement_id": pd.Series(old_ids), "new_task_statement_id": pd.Series(new_ids)})
        m.to_csv(snap / "id_mapping.csv", index=False)
        print(f"TASK IDS CHANGED: mapping written to {snap / 'id_mapping.csv'}")


def assemble(R, p, live, label=None):
    """Statement rows (all statuses) + one status row per posting, from the cache and the run state."""
    st = R.state()
    by_status = lambda s: ({k for b in st if b["status"] == s for k in b.get("keys", {}).values()},
                           {c for b in st if b["status"] == s for c in b["posting_ids"]})
    fly_k, fly_c = by_status("submitted")
    int_k, int_c = by_status("intent")
    fail_k, fail_c = {}, {}
    for f in R.failures():                       # last failure wins; matched by request key (or legacy custom_id)
        (fail_k.__setitem__(f["key"], f) if f.get("key") else fail_c.__setitem__(f["custom_id"], f))
    rows, status = [], []
    for r in p.itertuples():
        k = R.key(r.description)
        c = R.cached(r.description)
        if c is not None:
            # each posting gets its own task ids and its own gate run, even when its request was shared
            g = TE.gate(r.posting_id, r.description, c["output"])
            rows += [{**x, "model": c["model"], "batch_id": c["batch_id"], "request_custom_id": c["custom_id"]}
                     for x in g]
            acc = sum(x["status"] in ("accepted", "review") for x in g)
            status.append({"posting_id": r.posting_id, "sector": r.sector, "status": "done" if g else "no_tasks",
                           "n_items": len(g), "n_kept": acc, "n_review": sum(x["status"] == "review" for x in g),
                           "n_rejected": len(g) - acc, "batch_id": c["batch_id"],
                           "request_custom_id": c["custom_id"], "gate_version": TE.GATE_VERSION})
            continue
        f = fail_k.get(k) or fail_c.get(r.posting_id)
        s = ("in_flight" if (k in fly_k or r.posting_id in fly_c) else
             "blocked_intent" if (k in int_k or r.posting_id in int_c) else
             ("failed_" + f["kind"]) if f else "not_run")
        status.append({"posting_id": r.posting_id, "sector": r.sector, "status": s, "n_items": 0, "n_kept": 0,
                       "n_review": 0, "n_rejected": 0, "batch_id": (f or {}).get("batch_id", ""),
                       "request_custom_id": (f or {}).get("custom_id", ""), "gate_version": TE.GATE_VERSION})
    R.run_dir.mkdir(parents=True, exist_ok=True)
    cols = TE.ROW_COLUMNS + ["model", "batch_id", "request_custom_id"]
    pd.DataFrame(rows, columns=cols).to_csv(R.run_dir / "task_statements.csv", index=False)
    sdf = pd.DataFrame(status)
    sdf.to_csv(R.run_dir / "posting_status.csv", index=False)
    print(f"assembled ({label or ('live' if live else 'dry run')}): postings {sdf.status.value_counts().to_dict()}; "
          f"statements {len(rows)}" + (f" {pd.Series([x['status'] for x in rows]).value_counts().to_dict()}"
                                       if rows else "") + f" -> {R.run_dir}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--force", action="store_true")
    sub.add_parser("verify")
    ra = sub.add_parser("reassemble", help="offline: snapshot outputs, re-run the gate on cached answers")
    ra.add_argument("--model", default=MODEL)
    ra.add_argument("--set", choices=("pilot", "eval25"), default="pilot")
    ad = sub.add_parser("adopt-batch", help="record a batch id seen in the Console for an open intent (offline)")
    ad.add_argument("batch_id")
    ad.add_argument("--intent-id", required=True)
    ad.add_argument("--model", default=MODEL)
    ad.add_argument("--force-unlock", action="store_true")
    ad.add_argument("--set", choices=("pilot", "eval25"), default="pilot")
    sub.add_parser("freeze-eval")
    sub.add_parser("verify-eval")
    ls = sub.add_parser("label-sheets")
    ls.add_argument("--set", choices=("pilot", "eval25"), default="pilot")
    ls.add_argument("--out", type=Path)
    ls.add_argument("--force", action="store_true")
    cl = sub.add_parser("check-labels")
    cl.add_argument("file", type=Path)
    for name in ("run", "collect"):
        r = sub.add_parser(name)
        r.add_argument("--model", default=MODEL)
        r.add_argument("--live", action="store_true", help="paid API use (needs approval and the secrets file)")
        r.add_argument("--limit", type=int, help="first N postings, sectors taken in turn (5 -> 2/2/1)")
        r.add_argument("--set", choices=("pilot", "eval25"), default="pilot",
                       help="eval25 = the frozen 25-posting evaluation set (frozen config is checked)")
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
        label_sheets_eval(a.out, a.force) if a.set == "eval25" else label_sheets(a.out, a.force)
    elif a.cmd == "freeze-eval":
        freeze_eval()
    elif a.cmd == "verify-eval":
        sys.exit(1 if verify_eval() else 0)
    elif a.cmd == "check-labels":
        check_labels(a.file)
    elif a.cmd == "adopt-batch":
        adopt(a)
    elif a.cmd == "reassemble":
        reassemble(a)
    elif a.cmd == "run":
        run(a)
    else:
        if not a.live:
            sys.exit("collect talks to the API: add --live (approval needed)")
        collect(a)


if __name__ == "__main__":
    main()
