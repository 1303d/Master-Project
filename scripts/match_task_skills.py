"""Task -> skill matching prototype (task_skill_match_v3). Rules: docs/task_skill_match_plan.md.

  python scripts/match_task_skills.py dry-run [--max-candidates N] [--compare DIR] [--no-export]   # OFFLINE
  python scripts/match_task_skills.py export-coverage --from DIR  # OFFLINE: blind coverage workbook from a dry-run folder
  python scripts/match_task_skills.py run --from DIR --live --max-usd X   # PAID (needs approval): submit DIR's payloads
  python scripts/match_task_skills.py collect --from DIR --live   # collect, gate, validate, model-link review export

Inputs (read only): eval25 task run (data/batch/runs/tasks_v2_claude-sonnet-5-5_eval25/task_statements.csv), the masked
posting texts (data/batch/batch3s_2000.csv, checked against the frozen eval_25 hashes), our canonical skills
(canonical_er: unique_skills, entity_resolution, embeddings) + kind from the typed v9a statements + tree from
sprint4_er_final, skill mentions (prepared_mentions.csv). Section A / O*NET task maps are NOT used.
Outputs: DIR = data/batch/task_skill/<name>/ (gitignored; holds posting text). A live run uses its own run folder
data/batch/runs/task_skill_v1_<model>_pilot12/ and ledger run id task_skill_match_v1_pilot12; budget and run cap are
the existing ones (extract_tasks.enforce_caps over all run folders). Nothing here changes taxonomy or extraction files.
"""
from __future__ import annotations

import argparse, hashlib, json, os, random, sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import batch_runner as BR  # noqa: E402
import task_extraction as TE  # noqa: E402
import task_skill_match as M  # noqa: E402

RUN = ROOT / "data/processed/sprint3_batch3s_2026-11-18"
SKILLS = RUN / "canonical_er/unique_skills.csv"
ER = RUN / "canonical_er/entity_resolution.csv"
VEC_DIR = RUN / "canonical_er/embeddings"
MEMBERSHIP, NOISE = RUN / "sprint4_er_final/skill_membership.csv", RUN / "sprint4_er_final/noise_display.csv"
MENTIONS = RUN / "prepared_mentions.csv"
TYPED = ROOT / "data/batch/runs/batch3s_v9a_claude-sonnet-5-5_2026-11-17/typed_claude-sonnet-5-5_batch3s_v9a.csv"
TASKS = ROOT / "data/batch/runs/tasks_v2_claude-sonnet-5-5_eval25/task_statements.csv"
PROMPT = ROOT / "prompts/task_skill_match_v2.txt"     # v1 prompt kept unchanged
OUT_ROOT = ROOT / "data/batch/task_skill"
RUNS = ROOT / "data/batch/runs"
CACHE = ROOT / "cache/anthropic/task_skill_match"
MODEL, EFFORT = "claude-sonnet-5-5", "medium"
RUN_TAG = "pilot12"
EMBED_MODEL, EMBED_REV = "BAAI/bge-small-en-v1.5", "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
PILOT12 = {  # sheet -> posting id (frozen eval25 ids; 4 per sector)
    "E03": "li_3905855257", "E04": "li_3905842941", "E13": "li_3891093340", "E16": "li_3901684681",     # AI/Data
    "E05": "li_3906200102", "E17": "li_3884823049", "E21": "li_3904415240", "E23": "li_3904717946",     # IT
    "E14": "li_3904365170", "E19": "li_3906095580", "E20": "li_3901617560", "E24": "li_3900066913"}     # Legal
REVIEW_PER_POSTING, REVIEW_SEED = 7, 25
EXPECTED_LINKS_PER_TASK = 3          # assumption for the output-size estimate
TOKENS_PER_TASK_BASE, TOKENS_PER_LINK = 40, 75
THINKING_FACTOR = 1.0                # thinking allowance as a multiple of the visible JSON (assumption)


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _rel(p: Path) -> str:
    try:
        return str(Path(p).relative_to(ROOT))
    except ValueError:
        return str(p)


# ---------------------------------------------------------------- inputs
def load_skills() -> tuple[dict, dict]:
    us = pd.read_csv(SKILLS, keep_default_na=False)
    er = pd.read_csv(ER, keep_default_na=False)
    cid = er.drop_duplicates("canonical_name").set_index("canonical_name").canonical_skill_id
    pm = pd.read_csv(MENTIONS, keep_default_na=False, usecols=["statement_id", "skill_key"])
    typed = pd.read_csv(TYPED, keep_default_na=False, usecols=["statement_id", "type"])
    t = pm.merge(typed, on="statement_id")
    t["cid"] = t.skill_key.map(er.set_index("raw_name").canonical_skill_id)
    kind = t.groupby("cid").type.agg(lambda s: "tool" if s.value_counts().idxmax() == "tool" else "concept")
    tree = pd.concat([pd.read_csv(MEMBERSHIP, keep_default_na=False)[["skill_key", "tree"]],
                      pd.read_csv(NOISE, keep_default_na=False)[["skill_key"]].assign(tree="Noise")]).drop_duplicates("skill_key")
    tree = tree.set_index("skill_key").tree
    names = defaultdict(set)
    for r in er.itertuples():
        names[r.canonical_skill_id] |= {r.raw_name, r.alias_canonical, r.canonical_name}
    skills = {}
    for r in us.itertuples():
        sid = cid[r.skill_key]
        skills[sid] = M.Skill(skill_id=sid, key=r.skill_key, label=r.display_label, kind=kind.get(sid, "concept"),
                              tree=tree.get(r.skill_key, ""), names=sorted(n.lower() for n in names[sid] | {r.skill_key} if n),
                              posting_count=int(r.posting_count))
    index = defaultdict(set)
    for sid, s in skills.items():
        for n in s.names:
            index[n].add(sid)
    return skills, dict(index)


def load_vectors(skills: dict) -> tuple[np.ndarray, list[str]]:
    meta = json.loads((VEC_DIR / "metadata.json").read_text())
    if sha(VEC_DIR / "vectors.npy") != meta["files_sha256"]["vectors.npy"] or \
            sha(VEC_DIR / "skill_index.csv") != meta["files_sha256"]["skill_index.csv"] or sha(SKILLS) != meta["unique_skills_sha256"]:
        sys.exit("STOP: skill vectors / index / unique_skills do not match the embedding metadata hashes")
    ix = pd.read_csv(VEC_DIR / "skill_index.csv", keep_default_na=False)
    us = pd.read_csv(SKILLS, keep_default_na=False)
    if list(ix.skill_key) != list(us.skill_key) or list(ix.vector_row) != list(range(len(ix))):
        sys.exit("STOP: vector rows are not aligned with unique_skills")
    key2id = {s.key: sid for sid, s in skills.items()}
    return np.load(VEC_DIR / "vectors.npy"), [key2id[k] for k in ix.skill_key]


def load_tasks(postings: list[str]) -> list[M.Task]:
    ts = pd.read_csv(TASKS, dtype=str, keep_default_na=False)
    ts = ts[ts.posting_id.isin(postings) & ts.status.isin(["accepted", "review"])]
    out = []
    for r in ts.itertuples():
        s, e = int(r.evidence_start), int(r.evidence_end)
        starts = [int(x) for x in str(r.all_starts).split(";") if x.strip().isdigit()] or [s]
        out.append(M.Task(task_id=r.task_statement_id, posting_id=r.posting_id, task=r.task, evidence=r.evidence_text,
                          spans=[(a, a + e - s) for a in starts], status=r.status, flags=r.flags))
    return out


def load_mentions(texts: dict[str, str], key2id: dict) -> dict[str, dict[str, list[dict]]]:
    """{posting_id: {skill_id: [{statement_id, quote, spans (ALL occurrences)}]}}"""
    er = pd.read_csv(ER, keep_default_na=False).set_index("raw_name").canonical_skill_id
    pm = pd.read_csv(MENTIONS, keep_default_na=False)
    pm = pm[pm.posting_id.isin(texts)]
    out = defaultdict(lambda: defaultdict(list))
    for r in pm.itertuples():
        out[r.posting_id][er[r.skill_key]].append({"statement_id": r.statement_id, "quote": r.evidence,
                                                   "spans": M.all_spans(texts[r.posting_id], r.evidence)})
    return out


def embed_tasks(tasks: list[M.Task]) -> np.ndarray:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")                     # never download: the pinned revision is cached
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(EMBED_MODEL, revision=EMBED_REV, device="cpu")
    return m.encode([t.task for t in tasks], normalize_embeddings=True, batch_size=64, show_progress_bar=False)


class _Sim:
    def __init__(self, row, row_of):
        self.row, self.row_of = row, row_of

    def get(self, sid, default=0.0):
        j = self.row_of.get(sid)
        return default if j is None else float(self.row[j])


def chunks(tasks: list[M.Task], size: int) -> dict[str, list[M.Task]]:
    by_post = defaultdict(list)
    for t in sorted(tasks, key=lambda x: (x.posting_id, int(x.task_id.rsplit(":", 1)[-1]))):
        by_post[t.posting_id].append(t)
    out = {}
    for pid, ts in by_post.items():
        n = -(-len(ts) // size)
        for k in range(n):
            out[f"{pid}__{k + 1:02d}"] = ts[k * size:(k + 1) * size]
    return out


# ---------------------------------------------------------------- sizes / cost
def token_estimate(chars: int) -> float:
    import extract_tasks as X
    return chars / X.CHARS_PER_TOKEN


def output_estimate(n_tasks: int) -> dict:
    visible = n_tasks * (TOKENS_PER_TASK_BASE + EXPECTED_LINKS_PER_TASK * TOKENS_PER_LINK)
    return {"visible": visible, "with_thinking": int(visible * (1 + THINKING_FACTOR))}


def cost_table(payloads: dict[str, str], tasks_per_req: dict[str, int], system: str, options) -> list[dict]:
    import extract_tasks as X
    import spend_tracker as S
    rows = []
    for max_tokens in options:
        worst = est = 0.0
        over = 0
        for cid, p in payloads.items():
            n_in = token_estimate(len(system) + len(p))
            out = output_estimate(tasks_per_req[cid])["with_thinking"]
            over += out > max_tokens
            worst += X.worst_case_usd(MODEL, n_in, max_tokens)
            est += S.cost(MODEL, {"input_tokens": n_in, "cache_write_5m": 0, "cache_write_1h": 0, "cache_read": 0,
                                  "output_tokens": min(out, max_tokens)}, batch=True)
        rows.append({"max_tokens": max_tokens, "requests": len(payloads), "worst_case_usd": round(worst, 4),
                     "estimated_usd": round(est, 4), "requests_whose_estimated_output_exceeds_max_tokens": over})
    return rows


# ---------------------------------------------------------------- review sample + exports
def review_sample(tasks: list[M.Task], cands: dict[str, list[dict]]) -> dict[str, str]:
    """{task_id: reason}; per posting: ambiguous, named tool, likely no-match, review-flagged first, then seeded fill."""
    rng = random.Random(REVIEW_SEED)
    out = {}
    by_post = defaultdict(list)
    for t in tasks:
        by_post[t.posting_id].append(t)
    def cats(t):
        cs = [c for c in cands[t.task_id] if c["sent_to_model"]]
        strong = [c for c in cs if c["sig_overlap"] or c["sig_same_sentence"] or c["sig_lexical"]]
        return {"ambiguous_label": any(c["ambiguous"] for c in strong),
                "named_tool": any(c["kind"] == "tool" and (c["sig_overlap"] or c["sig_lexical"]) for c in cs),
                "likely_no_match": not strong, "review_flagged": t.status == "review"}
    for pid, ts in sorted(by_post.items()):
        ts = sorted(ts, key=lambda t: t.task_id)
        chosen = {}
        for cat in ("ambiguous_label", "named_tool", "likely_no_match", "review_flagged"):
            pool = [t for t in ts if cats(t)[cat] and t.task_id not in chosen]
            if pool and len(chosen) < REVIEW_PER_POSTING:
                chosen[rng.choice(pool).task_id] = cat
        rest = [t for t in ts if t.task_id not in chosen]
        rng.shuffle(rest)
        for t in rest[:max(0, REVIEW_PER_POSTING - len(chosen))]:
            chosen[t.task_id] = "random_fill"
        out.update(chosen)
    return out


def _sheet(ws, header, rows, widths, dv=None):
    from openpyxl.styles import Alignment, Font
    from openpyxl.worksheet.datavalidation import DataValidation
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w
        if w >= 40:
            for row in ws.iter_rows(min_row=2, min_col=i, max_col=i):
                row[0].alignment = Alignment(wrap_text=True, vertical="top")
    for col, vals in (dv or {}).items():
        v = DataValidation(type="list", formula1='"' + ",".join(vals) + '"', allow_blank=True)
        v.add(f"{col}2:{col}{len(rows) + 1}")
        ws.add_data_validation(v)
    ws.freeze_panes = "A2"


def export_coverage_blind(path: Path, sample: dict, tasks: list[M.Task], cands: dict, texts: dict, sector: dict,
                          skills: dict | None = None):
    """Blind candidate-coverage review: NO model output, no ranks or scores. Candidates in alphabetical order.
    Reviewer additions: any valid taxonomy id (sheet 'taxonomy', all skills; the id columns are validated against it)."""
    from openpyxl import Workbook
    if path.exists():
        sys.exit(f"STOP: {path} exists")
    wb = Workbook()
    h = wb.active
    h.title = "how_to"
    for line in ["Blind candidate-coverage review (task_skill_match_v1). No model output is shown; do not look at model links first.",
                 "Sheet candidates: for every task x candidate skill, judge: correct_explicit (the task names the skill), "
                 "correct_inferred (not named but needed for THIS task), not_relevant, unsure.",
                 "Same-posting presence and quotes are context, not proof: judge whether THIS task needs the skill.",
                 "Sheet tasks: add correct skills that are NOT in the candidate list in missing_skill_id_1..3 (any id from sheet "
                 "'taxonomy'; the cells only accept valid ids), more in missing_other, or mark no_skill_applies = y.",
                 "Unconfirmed = an ambiguous label whose meaning the task's own context does not confirm (shown, not assumed).",
                 "Ambiguous labels (Teams, Access, R, Go, C, Office, Zoom, Slack): correct only if the context makes the meaning clear.",
                 "Fill reviewer and review_date. Selection reason is recorded for transparency."]:
        h.append([line])
    h.column_dimensions["A"].width = 140
    by_id = {t.task_id: t for t in tasks}
    crow, trow = [], []
    for tid in sorted(sample):
        t = by_id[tid]
        ctx = M.context_of(texts[t.posting_id], t.spans)
        trow.append([tid, t.posting_id, sector[t.posting_id], t.task, t.evidence, ctx, sample[tid], "", "", "", "", "",
                     "", "", ""])
        for c in sorted((c for c in cands[tid] if c["sent_to_model"]), key=lambda c: c["label"].lower()):
            crow.append([tid, sector[t.posting_id], t.task, c["skill_id"], c["label"], c["kind"],
                         "y" if c["ambiguous"] else "", "y" if c.get("unconfirmed") else "",
                         "y" if c["sig_same_posting"] else "", " | ".join(c["mention_quotes"][:M.MAX_QUOTES]), "", ""])
    _sheet(wb.create_sheet("candidates"), ["task_id", "sector", "task", "skill_id", "skill_label", "kind", "ambiguous_label",
                                           "unconfirmed", "mentioned_in_posting", "posting_quotes", "judgment", "notes"], crow,
           [26, 9, 45, 14, 30, 8, 9, 10, 9, 45, 16, 30],
           {"K": ("correct_explicit", "correct_inferred", "not_relevant", "unsure")})
    ts = wb.create_sheet("tasks")
    _sheet(ts, ["task_id", "posting_id", "sector", "task", "evidence", "evidence_context", "selection_reason",
                "missing_skill_id_1", "missing_skill_id_2", "missing_skill_id_3", "missing_other", "no_skill_applies",
                "reviewer", "review_date", "notes"], trow, [26, 14, 9, 45, 45, 60, 16, 16, 16, 16, 30, 10, 14, 12, 30],
           {"L": ("y", "n")})
    if skills:
        tx = wb.create_sheet("taxonomy")
        rows = sorted(([s.skill_id, s.label, s.kind, s.tree] for s in skills.values()), key=lambda r: r[1].lower())
        _sheet(tx, ["skill_id", "label", "kind", "tree"], rows, [14, 40, 8, 9])
        from openpyxl.worksheet.datavalidation import DataValidation
        v = DataValidation(type="list", formula1=f"=taxonomy!$A$2:$A${len(rows) + 1}", allow_blank=True,
                           showErrorMessage=True, errorTitle="Not a taxonomy id", error="Use a skill_id from sheet taxonomy")
        v.add(f"H2:J{len(trow) + 1}")
        ts.add_data_validation(v)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def export_link_review(path: Path, links: list[dict], task_rows: list[dict], tasks: list[M.Task], texts: dict):
    """Model-link review: every gated link (incl. rejected / unresolved) + every task's match status."""
    from openpyxl import Workbook
    if path.exists():
        sys.exit(f"STOP: {path} exists")
    by_id = {t.task_id: t for t in tasks}
    wb = Workbook()
    wb.active.title = "how_to"
    wb.active.append(["Model-link review (task_skill_match_v1). Statuses come from the gate; judge each link for THIS task: "
                      "correct / incorrect / unsure, and whether the relation (explicit / inferred) is right. "
                      "Rejected and unresolved links are listed on purpose."])
    lrows = [[l["task_id"], (by_id[l["task_id"]].task if l["task_id"] in by_id else ""), l.get("skill_id"), l.get("label", ""),
              l.get("kind", ""), l.get("relation"), l.get("support_quote"), l.get("rationale"), l["status"], l["reasons"],
              l.get("retrieval", ""), "", "", ""] for l in links]
    _sheet(wb.create_sheet("links"), ["task_id", "task", "skill_id", "skill_label", "kind", "relation", "support_quote",
                                      "rationale", "gate_status", "gate_reasons", "retrieval", "link_correct",
                                      "relation_correct", "notes"], lrows,
           [26, 40, 14, 26, 8, 9, 40, 40, 11, 30, 18, 12, 12, 30],
           {"L": ("correct", "incorrect", "unsure"), "M": ("yes", "no", "n/a")})
    trows = [[r["task_id"], r["task"], r["match_status"], r["n_links"], r["n_accepted"], r["n_review"], r["n_unresolved"],
              r["n_rejected"], M.context_of(texts[r["posting_id"]], by_id[r["task_id"]].spans) if r["task_id"] in by_id else "",
              "", ""] for r in task_rows]
    _sheet(wb.create_sheet("tasks"), ["task_id", "task", "match_status", "n_links", "n_accepted", "n_review",
                                      "n_unresolved", "n_rejected", "evidence_context", "no_match_correct", "notes"],
           trows, [26, 40, 22, 8, 8, 8, 8, 8, 60, 14, 30], {"J": ("yes", "no", "unsure", "n/a")})
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


# ---------------------------------------------------------------- dry run
def build(chunk_size: int, max_candidates: int = M.MAX_CANDIDATES):
    import extract_tasks as X
    P = X.eval_postings()                                               # verifies the frozen eval_25 text hashes
    P = P[P.posting_id.isin(PILOT12.values())]
    if len(P) != 12:
        sys.exit("STOP: pilot postings not all in the frozen eval set")
    texts, sector = dict(zip(P.posting_id, P.description)), dict(zip(P.posting_id, P.sector))
    skills, index = load_skills()
    V, vec_ids = load_vectors(skills)
    tasks = load_tasks(list(texts))
    mentions = load_mentions(texts, {s.key: sid for sid, s in skills.items()})
    TV = embed_tasks(tasks)
    sims = TV @ V.T
    row_of = {sid: j for j, sid in enumerate(vec_ids)}
    cands = {}
    for i, t in enumerate(tasks):
        top = np.argsort(-sims[i])[:M.EMBED_K]
        sim = _Sim(sims[i], row_of)                                     # task-specific cosine for ANY skill
        cands[t.task_id] = M.build_candidates(texts[t.posting_id], t, skills, mentions[t.posting_id], index,
                                              [(vec_ids[j], float(sims[i, j])) for j in top], sim, max_candidates)
    reqs = chunks(tasks, chunk_size)
    payloads = {cid: M.build_payload(cid.split("__")[0], texts[cid.split("__")[0]], ts, cands) for cid, ts in reqs.items()}
    return dict(P=P, texts=texts, sector=sector, skills=skills, tasks=tasks, mentions=mentions, TV=TV, cands=cands,
                reqs=reqs, payloads=payloads)


def dry_run(a):
    out = OUT_ROOT / a.name
    if out.exists():
        sys.exit(f"STOP: {out} exists (dry-run folders are never overwritten)")
    b = build(a.chunk, a.max_candidates)
    system = PROMPT.read_text(encoding="utf-8")
    tasks, cands, payloads, reqs = b["tasks"], b["cands"], b["payloads"], b["reqs"]
    allc = [c for cs in cands.values() for c in cs]
    sent = [c for c in allc if c["sent_to_model"]]
    comp = Counter(M.retrieval_sources(c) for c in sent)
    per_task_sent = Counter(c["task_id"] for c in sent)
    amb = [c for c in sent if c["ambiguous"]]
    tpr = {cid: len(ts) for cid, ts in reqs.items()}
    out.mkdir(parents=True)
    pd.DataFrame([{"task_id": t.task_id, "posting_id": t.posting_id, "sector": b["sector"][t.posting_id], "task": t.task,
                   "evidence": t.evidence, "spans": ";".join(f"{s}-{e}" for s, e in t.spans), "task_status": t.status,
                   "flags": t.flags, "request_id": next(c for c, ts in reqs.items() if t in ts)} for t in tasks]
                 ).to_csv(out / "tasks.csv", index=False)
    with open(out / "candidates.jsonl", "w", encoding="utf-8") as f:
        for c in allc:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    pd.DataFrame([{**{k: v for k, v in c.items() if k not in ("mention_quotes", "mention_spans")},
                   "retrieval": M.retrieval_sources(c), "mention_quotes": " || ".join(c["mention_quotes"]),
                   "mention_spans": ";".join(f"{s}-{e}" for s, e in c["mention_spans"])} for c in allc]
                 ).to_csv(out / "candidates.csv", index=False)
    with open(out / "payloads.jsonl", "w", encoding="utf-8") as f:
        for cid, p in sorted(payloads.items()):
            f.write(json.dumps({"custom_id": cid, "payload": p}, ensure_ascii=False) + "\n")
    np.save(out / "task_vectors.npy", b["TV"])
    sample = review_sample(tasks, cands)
    if not a.no_export:
        export_coverage_blind(out / "coverage_review_blind.xlsx", sample, tasks, cands, b["texts"], b["sector"], b["skills"])
    strong_out = [c for c in allc if not c["sent_to_model"] and (c["sig_overlap"] or c["sig_same_sentence"] or c["sig_lexical"])]
    pd.DataFrame([{"task_id": c["task_id"], "task": next(t.task for t in tasks if t.task_id == c["task_id"]),
                   "skill_id": c["skill_id"], "label": c["label"], "kind": c["kind"], "bucket": c["bucket"],
                   "overlap": c["sig_overlap"], "same_sentence": c["sig_same_sentence"], "lexical": c["sig_lexical"],
                   "relevance": c["relevance"], "candidate_rank": c["candidate_rank"]} for c in strong_out]
                 ).to_csv(out / "strong_not_sent.csv", index=False)
    import extract_tasks as X
    R = runner(a.chunk)
    st = X.spend_status(R)
    pay_tokens = {cid: round(token_estimate(len(system) + len(p))) for cid, p in payloads.items()}
    rep = {
        "match_version": M.MATCH_VERSION, "gate_version": M.GATE_VERSION, "model": MODEL, "effort": EFFORT,
        "pilot": PILOT12, "chunk_size": a.chunk, "max_candidates": a.max_candidates, "allocation": M.ALLOCATION,
        "generic_stop": sorted(M.GENERIC_STOP), "coverage_workbook": not a.no_export, "embed_model": EMBED_MODEL, "embed_revision": EMBED_REV,
        "inputs_sha256": {_rel(p): sha(p) for p in (TASKS, SKILLS, ER, VEC_DIR / "vectors.npy", VEC_DIR / "skill_index.csv",
                                                    MEMBERSHIP, NOISE, MENTIONS, TYPED, PROMPT, ROOT / "src/task_skill_match.py",
                                                    ROOT / "scripts/match_task_skills.py")},
        "outputs_sha256": {n: sha(out / n) for n in ("tasks.csv", "candidates.jsonl", "payloads.jsonl")},
        "counts": {"postings": len(b["texts"]), "tasks": len(tasks), "tasks_by_sector": dict(Counter(b["sector"][t.posting_id] for t in tasks)),
                   "review_flagged_tasks": sum(t.status == "review" for t in tasks),
                   "candidates_total": len(allc), "candidates_sent": len(sent), "candidates_not_sent": len(allc) - len(sent),
                   "sent_per_task": {"min": min(per_task_sent.values()), "median": float(np.median(list(per_task_sent.values()))),
                                     "max": max(per_task_sent.values())},
                   "tasks_without_candidates": sum(1 for t in tasks if per_task_sent[t.task_id] == 0),
                   "tasks_without_strong_signal": sum(1 for t in tasks if not any(c["sig_overlap"] or c["sig_same_sentence"]
                                                      or c["sig_lexical"] for c in cands[t.task_id] if c["sent_to_model"])),
                   "same_posting_skills_with_repeated_quotes": sum(1 for p in b["mentions"].values() for ms in p.values()
                                                                   if sum(len(m["spans"]) for m in ms) > len(ms))},
        "retrieval_composition_sent": dict(comp.most_common()),
        "signals_sent": {"overlap": sum(c["sig_overlap"] for c in sent), "same_sentence": sum(c["sig_same_sentence"] for c in sent),
                         "lexical": sum(bool(c["sig_lexical"]) for c in sent), "embedding": sum(c["embed_rank"] is not None for c in sent),
                         "tools": sum(c["kind"] == "tool" for c in sent), "noise_tree": sum(c["tree"] == "Noise" for c in sent)},
        "ambiguous_sent": {"n": len(amb), "resolved": sum(bool(c["ambiguity_resolved"]) for c in amb),
                           "unconfirmed": sum(bool(c.get("unconfirmed")) for c in amb),
                           "by_skill": {k: dict(Counter("resolved" if c["ambiguity_resolved"] else "unconfirmed"
                                                        for c in amb if c["skill_key"] == k))
                                        for k in sorted({c["skill_key"] for c in amb})}},
        "lexical_suppressed": dict(Counter(c["lexical_suppressed"].split(":")[0] for c in allc if c.get("lexical_suppressed"))),
        "lexical_suppressed_top": Counter(c["lexical_suppressed"] for c in allc if c.get("lexical_suppressed")).most_common(15),
        "selection": {"by_bucket": dict(Counter(c.get("bucket") for c in sent)),
                      "by_selected_by": dict(Counter(c.get("selected_by") for c in sent))},
        "catalogue_dedup": {"candidate_refs": len(sent), "catalogue_entries": sum(len(json.loads(p)["skills"]) for p in payloads.values())},
        "strong_not_sent": {"n": len(strong_out), "overlap": sum(c["sig_overlap"] for c in strong_out),
                            "same_sentence_only": sum(c["sig_same_sentence"] and not c["sig_overlap"] for c in strong_out),
                            "lexical_only": sum(bool(c["sig_lexical"]) and not (c["sig_overlap"] or c["sig_same_sentence"]) for c in strong_out),
                            "tools": sum(c["kind"] == "tool" for c in strong_out),
                            "tasks_affected": len({c["task_id"] for c in strong_out})},
        "requests": {"n": len(payloads), "tasks_per_request": dict(Counter(tpr.values())),
                     "payload_chars": {"min": min(map(len, payloads.values())), "max": max(map(len, payloads.values())),
                                       "total": sum(map(len, payloads.values()))},
                     "system_chars": len(system), "input_tokens_est": {"min": min(pay_tokens.values()), "max": max(pay_tokens.values()),
                                                                       "total": sum(pay_tokens.values())},
                     "output_tokens_est_per_request": {"max_visible": output_estimate(max(tpr.values()))["visible"],
                                                       "max_with_thinking": output_estimate(max(tpr.values()))["with_thinking"]},
                     "assumptions": {"chars_per_token": X.CHARS_PER_TOKEN, "expected_links_per_task": EXPECTED_LINKS_PER_TASK,
                                     "tokens_per_task_base": TOKENS_PER_TASK_BASE, "tokens_per_link": TOKENS_PER_LINK,
                                     "thinking_factor": THINKING_FACTOR}},
        "cost": cost_table(payloads, tpr, system, (8000, 16000)),
        "spend_status": {k: round(v, 6) for k, v in st.items()},
        "review_sample": {"n": len(sample), "by_reason": dict(Counter(sample.values()))},
    }
    if a.compare:
        rep["comparison_vs"] = compare(a.compare, out, cands, payloads)
    (out / "dryrun_report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("counts", "retrieval_composition_sent", "signals_sent", "ambiguous_sent",
                                          "lexical_suppressed", "lexical_suppressed_top", "selection", "catalogue_dedup",
                                          "strong_not_sent",
                                          "requests", "cost", "spend_status", "review_sample", "comparison_vs") if k in rep},
                     indent=1, default=str))
    print(f"-> {_rel(out)}")


# ---------------------------------------------------------------- live (needs separate approval)
def compare(old_dir: Path, out: Path, cands: dict, payloads: dict) -> dict:
    """Candidate additions / removals per task vs an earlier dry run (sent sets), payload sizes, coverage risks."""
    old = defaultdict(dict)
    for c in map(json.loads, (old_dir / "candidates.jsonl").read_text().splitlines()):
        old[c["task_id"]][c["skill_id"]] = c
    old_rep = json.loads((old_dir / "dryrun_report.json").read_text())
    rows, risk = [], []
    for tid, cs in cands.items():
        new_sent = {c["skill_id"]: c for c in cs if c["sent_to_model"]}
        old_sent = {s: c for s, c in old[tid].items() if c["sent_to_model"]}
        for sid in set(new_sent) | set(old_sent):
            st = "kept" if sid in new_sent and sid in old_sent else "added" if sid in new_sent else "removed"
            c = new_sent.get(sid) or old_sent.get(sid)
            newc = next((x for x in cs if x["skill_id"] == sid), None)
            rows.append({"task_id": tid, "skill_id": sid, "label": c["label"], "kind": c["kind"], "change": st,
                         "v2_bucket": newc["bucket"] if newc else "", "v2_relevance": newc["relevance"] if newc else None,
                         "v2_lexical_suppressed": newc["lexical_suppressed"] if newc else "not_a_v2_candidate",
                         "old_overlap": old_sent.get(sid, {}).get("sig_overlap"),
                         "old_same_sentence": old_sent.get(sid, {}).get("sig_same_sentence"),
                         "old_lexical": old_sent.get(sid, {}).get("sig_lexical", "")})
            if st == "removed" and (c["sig_overlap"] or c["sig_same_sentence"] or (c["sig_lexical"] and not
                                    (newc or {}).get("lexical_suppressed"))):
                risk.append(rows[-1])
    df = pd.DataFrame(rows)
    df.to_csv(out / "comparison_candidates.csv", index=False)
    pd.DataFrame(risk).to_csv(out / "comparison_removed_strong.csv", index=False)
    per_task = df.groupby(["task_id", "change"]).size().unstack(fill_value=0)
    return {"vs": _rel(old_dir), "changes": df.change.value_counts().to_dict(),
            "added_by_v2_bucket": df[df.change == "added"].v2_bucket.value_counts().to_dict(),
            "removed_reason": df[df.change == "removed"].v2_lexical_suppressed.replace("", "ranked_out").value_counts().to_dict(),
            "removed_with_strong_v1_signal": len(risk),
            "removed_strong_by_reason": pd.Series([r["v2_lexical_suppressed"] or "ranked_out" for r in risk]).value_counts().to_dict() if risk else {},
            "per_task_removed": {"median": float(per_task.get("removed", pd.Series([0])).median()),
                                 "max": int(per_task.get("removed", pd.Series([0])).max())},
            "payload_chars_total": {"old": old_rep["requests"]["payload_chars"]["total"],
                                    "new": sum(map(len, payloads.values()))},
            "input_tokens_est_total": {"old": old_rep["requests"]["input_tokens_est"]["total"]},
            "old_ambiguous_sent": old_rep["ambiguous_sent"]}


def export_coverage(a):
    """Blind coverage workbook rebuilt from a frozen dry-run folder (no recomputation, no model output)."""
    d = load_dir(a.from_dir)
    import extract_tasks as X
    P = X.eval_postings()
    texts, sector = dict(zip(P.posting_id, P.description)), dict(zip(P.posting_id, P.sector))
    bt = pd.read_csv(a.from_dir / "tasks.csv", dtype=str, keep_default_na=False)
    tasks = [M.Task(task_id=r.task_id, posting_id=r.posting_id, task=r.task, evidence=r.evidence,
                    spans=[tuple(map(int, x.split("-"))) for x in r.spans.split(";")], status=r.task_status, flags=r.flags)
             for r in bt.itertuples()]
    cands = defaultdict(list)
    for c in map(json.loads, (a.from_dir / "candidates.jsonl").read_text().splitlines()):
        c["mention_spans"] = [tuple(x) for x in c["mention_spans"]]
        cands[c["task_id"]].append(c)
    skills, _ = load_skills()
    sample = review_sample(tasks, cands)
    out = a.from_dir / "coverage_review_blind.xlsx"
    export_coverage_blind(out, sample, tasks, cands, texts, sector, skills)
    print(f"{len(sample)} tasks, {dict(Counter(sample.values()))} -> {_rel(out)}  (dry run {d['rep']['match_version']}, "
          f"cap {d['rep'].get('max_candidates')})")


def runner(chunk_size: int, model: str = MODEL, max_tokens: int = 16000) -> BR.BatchRunner:
    system = PROMPT.read_text(encoding="utf-8")
    settings = {"prompt_version": M.MATCH_VERSION, "effort": EFFORT, "max_tokens": max_tokens, "batch": True,
                "system_cache_control": "ephemeral_5m", "thinking": "model default (adaptive)",
                "structured_output": "json_schema strict", "schema_sha256": BR.schema_sha256(M.OUTPUT_SCHEMA),
                "chunk_size": chunk_size}
    return BR.BatchRunner(RUNS / f"task_skill_v1_{model}_{RUN_TAG}", CACHE, model, system, M.OUTPUT_SCHEMA, settings,
                          max_tokens, EFFORT, check=lambda ans, c: M.schema_problem(ans))


def load_dir(d: Path) -> dict:
    rep = json.loads((d / "dryrun_report.json").read_text())
    if rep.get("match_version", M.MATCH_VERSION) != M.MATCH_VERSION:
        sys.exit(f"STOP: {d} was made with {rep['match_version']}, code is {M.MATCH_VERSION}")
    for n, h in rep["outputs_sha256"].items():
        if sha(d / n) != h:
            sys.exit(f"STOP: {d / n} changed since the dry run")
    payloads = {j["custom_id"]: j["payload"] for j in map(json.loads, (d / "payloads.jsonl").read_text().splitlines())}
    return {"rep": rep, "payloads": payloads}


def run(a):
    import extract_tasks as X
    import spend_tracker as S
    d = load_dir(a.from_dir)
    R = runner(d["rep"]["chunk_size"], max_tokens=a.max_tokens)
    plan = R.plan(d["payloads"])
    print("plan:", {k: len(v) for k, v in plan.items()})
    if not a.live:
        print("dry plan only (add --live, with approval, to submit)")
        return
    S.require_event_column()
    client = X.live_client()
    R.lock(a.force_unlock)
    try:
        R.collect(client, d["payloads"], recorder())
        plan = R.plan(d["payloads"])
        todo = plan["todo"]
        if not todo:
            print("nothing to submit")
            return
        n_in = [client.messages.count_tokens(**{k: v for k, v in R.params(d["payloads"][c]).items() if k != "max_tokens"})
                .input_tokens for c in todo]
        new = {c: X.worst_case_usd(MODEL, n, a.max_tokens) for c, n in zip(todo, n_in)}
        with S.spend_lock():
            X.enforce_caps(R, sum(new.values()), a.max_usd)
            intent = R.reserve(d["payloads"], todo, new)
        print("submitted", R.send(client, intent, d["payloads"]))
    finally:
        R.unlock()


def recorder():
    import spend_tracker as S
    rid = f"{M.MATCH_VERSION}_{RUN_TAG}"
    return lambda c, u, eid: S.record(rid, MODEL, c, u, event_id=eid)


def assemble(d: Path, R: BR.BatchRunner) -> dict:
    """Gate every collected answer; failed / missing requests keep every task with a request_* status."""
    b_tasks = pd.read_csv(d / "tasks.csv", dtype=str, keep_default_na=False)
    import extract_tasks as X
    P = X.eval_postings()
    texts = dict(zip(P.posting_id, P.description))
    skills, _ = load_skills()
    tasks = {r.task_id: M.Task(task_id=r.task_id, posting_id=r.posting_id, task=r.task, evidence=r.evidence,
                               spans=[tuple(map(int, s.split("-"))) for s in r.spans.split(";")], status=r.task_status,
                               flags=r.flags) for r in b_tasks.itertuples()}
    cands = defaultdict(list)
    for c in map(json.loads, (d / "candidates.jsonl").read_text().splitlines()):
        c["mention_spans"] = [tuple(x) for x in c["mention_spans"]]
        cands[c["task_id"]].append(c)
    payloads = load_dir(d)["payloads"]
    fails = {f.get("custom_id"): f for f in R.failures()}
    links, trows = [], []
    for cid, p in sorted(payloads.items()):
        ts = [tasks[t["task_id"]] for t in json.loads(p)["tasks"]]
        c = R.cached(p)
        if c is None:
            trows += M.failed_task_rows(ts, cid, ("failed_" + fails[cid]["kind"]) if cid in fails else "not_collected")
            continue
        l, t = M.gate(texts[ts[0].posting_id], ts, cands, skills, c["output"], cid)
        links += l
        trows += t
    probs = M.validate(list(tasks.values()), trows, links, cands)
    return {"links": links, "tasks": trows, "problems": probs, "task_objs": list(tasks.values()), "texts": texts}


def collect(a):
    import extract_tasks as X
    import spend_tracker as S
    d = load_dir(a.from_dir)
    R = runner(d["rep"]["chunk_size"], max_tokens=a.max_tokens)
    if a.live:
        S.require_event_column()
        client = X.live_client()
        R.lock(a.force_unlock)
        try:
            print(R.collect(client, d["payloads"], recorder()))
        finally:
            R.unlock()
    res = assemble(a.from_dir, R)
    out = R.run_dir
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(res["links"]).to_csv(out / "links.csv", index=False)
    pd.DataFrame(res["tasks"]).to_csv(out / "task_match_status.csv", index=False)
    (out / "validation.json").write_text(json.dumps({"problems": res["problems"], "gate_version": M.GATE_VERSION}, indent=1))
    export_link_review(out / f"link_review_{BR.now()[:10]}.xlsx", res["links"], res["tasks"], res["task_objs"], res["texts"])
    print("problems:", res["problems"] or "none", "| task status:", dict(Counter(r["match_status"] for r in res["tasks"])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dry-run")
    d.add_argument("--name", default="pilot12_dryrun_v3")
    d.add_argument("--chunk", type=int, default=8)
    d.add_argument("--max-candidates", type=int, default=M.MAX_CANDIDATES)
    d.add_argument("--no-export", action="store_true", help="skip the blind coverage workbook (use export-coverage later)")
    e = sub.add_parser("export-coverage")
    e.add_argument("--from", dest="from_dir", type=Path, required=True)
    d.add_argument("--compare", type=Path, help="earlier dry-run folder to compare candidates and payloads with")
    for n in ("run", "collect"):
        r = sub.add_parser(n)
        r.add_argument("--from", dest="from_dir", type=Path, required=True)
        r.add_argument("--live", action="store_true")
        r.add_argument("--max-tokens", type=int, default=16000)
        r.add_argument("--force-unlock", action="store_true")
        if n == "run":
            r.add_argument("--max-usd", type=float, default=0.50)
    a = ap.parse_args()
    {"dry-run": dry_run, "run": run, "collect": collect, "export-coverage": export_coverage}[a.cmd](a)


if __name__ == "__main__":
    main()
