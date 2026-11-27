"""Check the v8 model outputs and score them. Read-only on project data; writes into the audit folder.

    .venv/bin/python reports/it_ai_data_validation/2026-11-15_1218/scripts/evaluate_outputs.py --model qwen|opus

Per posting: output structure, allowed types, evidence = exact substring of the posting, duplicates, heuristic rule
checks, items whose name is not supported by the text, misses vs the expectation, and matches against both
Lightcast workbooks (exact / normalised / possible alias / unmatched; a missing match is never a rejection).

Scores:
- REAL dev postings vs HUMAN gold: gold_labels_v2.csv (primary; v1 + rule E trait removal), v1, and
  gold_labels_v3_dev_proposed.csv (PROPOSED audit, not approved). Matching = src/evaluate.py match() (strict, lenient).
- SYNTHETIC postings vs AI-REVIEWED EXPECTATIONS (Claude, written before the run). Reported separately.
Outputs (per model, in results_<model>/): extraction_results.jsonl, extraction_items.csv, extraction_scores.csv,
extraction_scores_per_posting.csv, model_run_metadata.json. Postings without an output are listed, never scored.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd

AUDIT = Path(__file__).resolve().parents[1]
ROOT = AUDIT.parents[2]
sys.path.insert(0, str(ROOT / "src"))
import extract_skills as ex  # noqa: E402
from evaluate import match, norm, prf, split  # noqa: E402

import argparse  # noqa: E402

MODELS = {
    "qwen": {"run": "run", "run_name": "qwen_qwen3.8-27b_itai_audit", "cache": "groq", "script": "run_extraction.py",
             "provider": "groq (OpenAI-compatible chat API)", "endpoint": "POST https://api.groq.com/openai/v1/chat/completions",
             "model_id": "qwen/qwen3.8-27b", "key_var": "GROQ_API_KEY", "delay_s": 40,
             "request": {"response_format": {"type": "json_object"}, "system": "prompt + JSON hint",
                         "temperature": 0, "reasoning_format": "hidden"},
             "price_per_mtok": None,
             "cost_note": "Groq free tier: no billing; no per-token price recorded in the repo, so no USD figure."},
    "opus": {"run": "run_opus", "run_name": "claude-opus-5-5_itai_audit", "cache": "anthropic",
             "script": "run_extraction_opus.py", "provider": "anthropic (official anthropic Python SDK)",
             "endpoint": "POST https://api.anthropic.com/v1/messages (SDK messages.create)",
             "model_id": "claude-opus-5-5", "key_var": "ANTHROPIC_API_KEY", "delay_s": 1,
             "request": {"max_tokens": 16000, "system": "prompt only (no JSON hint; schema enforced instead)",
                         "output_config.format": "json_schema, strict, type enum skill|knowledge|tool",
                         "temperature": "not sent (runner sends none for anthropic)",
                         "thinking": "not sent -> adaptive (always on for claude-opus-5-5)",
                         "effort": "not sent -> model default 'medium'"},
             "price_per_mtok": {"input": 4.00, "output": 20.00,
                                "source": "claude-api skill model table (cached 2026-10-06), Anthropic first-party rates"},
             "cost_note": "computed from recorded input/output tokens; thinking tokens are billed as output and are "
                          "included in the recorded output tokens."},
}
ap = argparse.ArgumentParser()
ap.add_argument("--model", choices=MODELS, required=True)
CFG = MODELS[ap.parse_args().model]
RUN = AUDIT / CFG["run"]
RUN_NAME = CFG["run_name"]
OUT = AUDIT / f"results_{ap.parse_args().model}"
OUT.mkdir(exist_ok=True)
GOLDS = {"v2 (human; primary)": ROOT / "data/gold/gold_labels_v2.csv",
         "v1 (human)": ROOT / "data/gold/gold_labels.csv",
         "v3_dev_proposed (PROPOSED, not approved)": ROOT / "data/gold/gold_labels_v3_dev_proposed.csv"}
ALLOWED_TYPES = {"skill", "knowledge", "tool"}
TRAITS = re.compile(r"\b(self[- ]?(starter|motivated|directed)|independent(ly)?|passion(ate)?|detail[- ]oriented|"
                    r"attention to detail|dependab\w*|punctual\w*|calm under pressure|team player|eager\w*|adaptab\w*|"
                    r"love to learn|willingness|motivat\w*|forward[- ]thinking|integrity|ethic\w*)\b", re.I)
CERT = re.compile(r"\b(certif\w*|certificate|licen[cs]\w*|CISSP|CISA|CISM|CPA|CIA|Security\+|A\+|CCNA|MCSA|MCSE|PStat|"
                  r"Specialty|Associate)\b", re.I)
DEGREE_YEARS = re.compile(r"\b(bachelor|master'?s|phd|degree|\d+\+? ?years?)\b", re.I)
FILLER = re.compile(r"^(strong|excellent|proficiency in|proficient in|knowledge of|experience with|familiarity with)\b|"
                    r"\bskills?$", re.I)
NONSKILL = re.compile(r"\b(401k|benefits?|equal opportunity|eeo|remote work|health insurance|schedule)\b", re.I)


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------- reference library index ----------------
def n1(s):
    s = str(s).casefold().replace(" ", " ")
    s = re.sub(r"[-_]+", " ", s)
    return re.sub(r"\s+", " ", s).strip().rstrip(".")


def build_index():
    rows = pd.read_csv(AUDIT / "workbook_rows.csv")
    idx = {"exact": {}, "n1": {}, "norm": {}, "alias": {}}
    for r in rows.itertuples():
        ref = {"file": r.filename, "row": int(r.row), "name": r.skill_name, "decision": r.counts_under_our_rules,
               "sector": r.sector}
        idx["exact"].setdefault(r.skill_name, []).append(ref)
        idx["n1"].setdefault(n1(r.skill_name), []).append(ref)
        idx["norm"].setdefault(" ".join(norm(r.skill_name)), []).append(ref)
        m = re.match(r"^(.*?)\s*\(([^)]*)\)\s*$", r.skill_name)
        if m:  # "Amazon Simple Storage Service (S3)" -> 's3' and 'amazon simple storage service'
            for k in (m.group(1), m.group(2)):
                idx["alias"].setdefault(" ".join(norm(k)), []).append(ref)
    return rows, idx


def ref_match(skill, rows, idx):
    if skill in idx["exact"]:
        return "exact", idx["exact"][skill]
    if n1(skill) in idx["n1"]:
        return "normalised", idx["n1"][n1(skill)]
    k = " ".join(norm(skill))
    if k in idx["norm"]:
        return "normalised", idx["norm"][k]
    if k in idx["alias"]:
        return "possible alias", idx["alias"][k]
    # vendor-prefix / one extra word: all skill tokens inside a library name that has at most one more token
    toks = set(norm(skill))
    if toks:
        cands = [ref for key, refs in idx["norm"].items() for ref in refs
                 if toks <= set(key.split()) and len(key.split()) <= len(toks) + 1]
        if cands:
            return "possible alias", cands[:3]
    return "unmatched", []


def cost_block(usage, results):
    tin = sum((r.get("tokens") or {}).get("in") or 0 for r in results if "model_output" in r)
    tout = sum((r.get("tokens") or {}).get("out") or 0 for r in results if "model_output" in r)
    pr = CFG["price_per_mtok"]
    out = {"tokens_in_all_outputs": tin, "tokens_out_all_outputs": tout, "note": CFG["cost_note"]}
    if pr:
        out.update({"price_usd_per_mtok": pr, "usd_input": round(tin * pr["input"] / 1e6, 4),
                    "usd_output": round(tout * pr["output"] / 1e6, 4),
                    "usd_total": round(tin * pr["input"] / 1e6 + tout * pr["output"] / 1e6, 4)})
    return out


def main():
    tests = [json.loads(l) for l in (AUDIT / "test_inputs.jsonl").read_text(encoding="utf-8").splitlines()]
    manifest = pd.read_csv(RUN / f"cache_keys_{RUN_NAME}.csv")
    status = pd.read_csv(RUN / f"extraction_postings_{RUN_NAME}.csv").set_index("posting_id")
    rows, idx = build_index()
    golds = {k: pd.read_csv(v, encoding="utf-8-sig").set_index("posting_id") for k, v in GOLDS.items()}

    results, items_out, score_rows = [], [], []
    for t in tests:
        pid, text = t["posting_id"], t["description"]
        key = manifest.loc[manifest.posting_id == pid, "cache_key"].iloc[0]
        cpath = ROOT / "cache" / CFG["cache"] / f"{key}.json"
        rec = {"posting_id": pid, "sector": t["sector"], "source": t["source"], "title": t["title"],
               "selection_reason": t["selection_reason"], "case_tags": t["case_tags"], "original_text": text,
               "cache_file": str(cpath.relative_to(ROOT)), "errors": []}
        if not cpath.exists():
            rec["errors"].append(f"no model output (status: {status.loc[pid, 'status'] if pid in status.index else 'not run (run stopped before this posting)'}); not scored")
            results.append(rec)
            continue
        data = json.loads(cpath.read_text(encoding="utf-8"))
        out = data["output"]
        rec["model_output"] = out
        rec["tokens"] = {"in": data.get("tokens_in"), "out": data.get("tokens_out")}
        rec["model_recorded"], rec["provider_recorded"] = data.get("model"), data.get("provider")
        # ---- structure ----
        struct = {"is_object_with_skills_list": isinstance(out, dict) and isinstance(out.get("skills"), list)}
        raw_items = out.get("skills", []) if struct["is_object_with_skills_list"] else []
        struct["extra_top_level_keys"] = sorted(set(out) - {"skills"}) if isinstance(out, dict) else []
        struct["n_items"] = len(raw_items)
        struct["items_missing_fields"] = sum(1 for s in raw_items if not isinstance(s, dict) or
                                             not all(isinstance(s.get(k), str) and s.get(k).strip() for k in ("skill", "evidence", "type")))
        struct["items_extra_fields"] = sum(1 for s in raw_items if isinstance(s, dict) and set(s) - {"skill", "evidence", "type"})
        struct["disallowed_types"] = sorted({str(s.get("type")) for s in raw_items if isinstance(s, dict)
                                             and str(s.get("type", "")).lower() not in ALLOWED_TYPES})
        struct["valid"] = (struct["is_object_with_skills_list"] and not struct["items_missing_fields"]
                           and not struct["disallowed_types"])
        rec["structure"] = struct
        # ---- per item ----
        seen, items = {}, []
        low_text, ws_text = text.lower(), re.sub(r"\s+", " ", text)
        for i, s in enumerate(raw_items):
            if not isinstance(s, dict):
                continue
            sk, ev, ty = str(s.get("skill", "")).strip(), str(s.get("evidence", "")), str(s.get("type", ""))
            k = " ".join(norm(sk)) if sk else ""
            flags = []
            ev_exact = bool(ev) and ev in text
            ev_ci = bool(ev) and ev.lower() in low_text
            ev_ws = bool(ev) and re.sub(r"\s+", " ", ev) in ws_text
            if not ev_exact:
                flags.append("evidence_not_exact_substring" + (" (matches ignoring case)" if ev_ci else
                                                               " (matches ignoring whitespace)" if ev_ws else ""))
            if k in seen:
                flags.append(f"duplicate_of_item_{seen[k]}")
            seen.setdefault(k, i)
            sk_words = [w for w in norm(sk)]
            if sk_words and not any(w in ev.lower() for w in sk_words):
                flags.append("skill_words_not_in_evidence (rewritten or inferred)")
            if sk_words and not all(w in low_text for w in sk_words):
                flags.append("skill_name_not_fully_in_posting (rewrite allowed by rule D; check it is not inferred)")
            if TRAITS.search(sk):
                flags.append("rule5_trait")
            if CERT.search(sk):
                flags.append("rule5_certification")
            if DEGREE_YEARS.search(sk):
                flags.append("rule5_degree_or_years")
            if FILLER.search(sk):
                flags.append("rule2_filler_left")
            if len(sk.split()) > 4:
                flags.append("rule2_longer_than_4_words")
            if NONSKILL.search(sk):
                flags.append("rule5_benefit_or_eeo")
            mtype, refs = ref_match(sk, rows, idx)
            # decision flags only for exact/normalised matches; an alias guess (e.g. 'VMware' -> 'VMware Certification')
            # is a lead for a human, not evidence about the item
            ref_decisions = sorted({r["decision"] for r in refs}) if mtype in ("exact", "normalised") else []
            if any(d == "no: certification" for d in ref_decisions):
                flags.append("reference_row_is_certification")
            if any(d == "depends on context" for d in ref_decisions):
                flags.append("reference_says_depends_on_context (check the evidence)")
            it = {"i": i, "skill": sk, "type": ty, "evidence": ev, "evidence_exact": ev_exact,
                  "evidence_case_insensitive": ev_ci, "flags": flags, "reference_match": mtype,
                  "reference_rows": [{k2: r[k2] for k2 in ("file", "row", "name", "decision")} for r in refs[:3]]}
            items.append(it)
            items_out.append({"posting_id": pid, "sector": t["sector"], "source": t["source"], **{k2: v for k2, v in it.items()
                              if k2 != "reference_rows"}, "flags": "; ".join(flags),
                              "reference_rows": "; ".join(f"{r['file'].split('library_')[1][:-5]} row {r['row']} "
                                                          f"'{r['name']}' = {r['decision']}" for r in refs[:3])})
        rec["items"] = items
        pred = [it["skill"] for it in items if it["type"].lower() in ALLOWED_TYPES]
        # ---- expectations ----
        comps = {}
        if t["source"] == "real_dev":
            for gname, g in golds.items():
                gold = split(g.loc[pid, "gold_skills"]) if pid in g.index else []
                tp_s, _, _ = match(gold, pred, lenient=False)
                tp_l, fn, fp = match(gold, pred, lenient=True)
                comps[gname] = {"gold": gold, "tp_strict": tp_s, "tp_lenient": tp_l, "missed_lenient": fn,
                                "extra_lenient": fp}
                score_rows.append({"posting_id": pid, "sector": t["sector"], "source": "real_dev",
                                   "expectation": gname, "gold": len(gold), "pred": len(pred), "tp_strict": tp_s,
                                   "tp_lenient": tp_l})
        else:
            exp = t["ai_expected_skills"]
            tp_s, _, _ = match(exp, pred, lenient=False)
            tp_l, fn, fp = match(exp, pred, lenient=True)
            excl_hits = [p for p in pred for e in t["ai_expected_exclusions"]
                         if match([re.sub(r"\s*\(.*$", "", e)], [p], lenient=False)[0]]
            comps["AI-reviewed expectation (Claude; not human gold)"] = {
                "expected": exp, "tp_strict": tp_s, "tp_lenient": tp_l, "missed_lenient": fn, "extra_lenient": fp,
                "excluded_items_extracted": excl_hits, "open_items_not_scored": t.get("ai_open_items_not_scored", [])}
            score_rows.append({"posting_id": pid, "sector": t["sector"], "source": "synthetic",
                               "expectation": "AI-reviewed (Claude)", "gold": len(exp), "pred": len(pred),
                               "tp_strict": tp_s, "tp_lenient": tp_l, "excluded_hits": len(excl_hits)})
        rec["comparison"] = comps
        results.append(rec)

    with (OUT / "extraction_results.jsonl").open("w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    pd.DataFrame(items_out).to_csv(OUT / "extraction_items.csv", index=False)
    sc = pd.DataFrame(score_rows)
    sc.to_csv(OUT / "extraction_scores_per_posting.csv", index=False)
    agg = []
    for (src, exp, sector), g in sc.groupby(["source", "expectation", "sector"]):
        ps, rs, fs = prf(g.tp_strict.sum(), g.pred.sum(), g.gold.sum())
        pl, rl, fl = prf(g.tp_lenient.sum(), g.pred.sum(), g.gold.sum())
        agg.append({"source": src, "expectation": exp, "sector": sector, "postings": len(g), "gold_items": int(g.gold.sum()),
                    "pred_items": int(g.pred.sum()), "P_strict": round(ps, 3), "R_strict": round(rs, 3), "F1_strict": round(fs, 3),
                    "P_lenient": round(pl, 3), "R_lenient": round(rl, 3), "F1_lenient": round(fl, 3),
                    "excluded_hits": int(g.excluded_hits.sum()) if "excluded_hits" in g else None})
    pd.DataFrame(agg).to_csv(OUT / "extraction_scores.csv", index=False)
    print(pd.DataFrame(agg).to_string(index=False))

    # ---------------- run metadata ----------------
    ex.use_typed_schema(["skill", "knowledge", "tool"])
    prompt_src = ROOT / " review_inputs" / "skill_extraction_v8.txt"
    system_text = prompt_src.read_text(encoding="utf-8")
    (AUDIT / "prompt" / "system_message_as_sent.txt").write_text(system_text + ex.JSON_HINT, encoding="utf-8")
    usage = pd.read_csv(RUN / "token_usage.csv") if (RUN / "token_usage.csv").exists() else pd.DataFrame()
    calls = pd.read_csv(RUN / "token_calls.csv") if (RUN / "token_calls.csv").exists() else pd.DataFrame()
    settings = json.loads(manifest.settings.iloc[0])
    meta = {
        "provider": CFG["provider"], "endpoint": CFG["endpoint"],
        "model_id_requested": CFG["model_id"],
        "model_id_recorded_in_outputs": sorted({str(r.get("model_recorded")) for r in results if r.get("model_recorded")}),
        "api_key_env_var": CFG["key_var"] + " (loaded from .env by the runner; never printed)",
        "request_settings": CFG["request"],
        "runner": f"src/extract_skills.py main() via scripts/{CFG['script']} (output paths redirected only)",
        "command": (RUN / "command.txt").read_text(encoding="utf-8").strip(),
        "call_settings": settings, "typed": True,
        "allowed_types": ["skill", "knowledge", "tool"], "delay_s": CFG["delay_s"], "retry": "8 attempts, back-off on 429/5xx",
        "langfuse": "disabled for this audit",
        "prompt_file": str(prompt_src.relative_to(ROOT)), "prompt_file_sha256_bytes": sha_file(prompt_src),
        "prompt_text_sha256_as_read_by_runner": hashlib.sha256(system_text.encode()).hexdigest(),
        "note_prompt": "the received file has CRLF line ends; the runner reads it with read_text(), which gives the same "
                       "text as prompts/skill_extraction_v8.txt (sha b246b244...). The file bytes match the v8 dev run "
                       "manifest sha 5f0302cd... (reports/v8_dev_evaluation_2026-10-30/01_run_manifest.csv).",
        "json_hint": ex.JSON_HINT if CFG["cache"] == "groq" else "not sent (anthropic path uses output_config schema)",
        "system_message_file": "prompt/system_message_as_sent.txt (Groq); Anthropic system = prompt text only",
        "inputs": {"test_inputs_sha256": sha_file(AUDIT / "test_inputs.jsonl"),
                   "runner_csv_sha256": sha_file(AUDIT / "inputs" / "postings_for_runner.csv"),
                   "postings": [{"posting_id": t["posting_id"], "sector": t["sector"], "source": t["source"],
                                 "text_sha256": t["text_sha256"]} for t in tests]},
        "reference_inputs_sha256": {p.name: sha_file(p) for p in sorted((ROOT / " review_inputs").iterdir()) if p.is_file()},
        "gold_files_sha256": {k: sha_file(v) for k, v in GOLDS.items()},
        "execution": {"run_log": str((RUN / "run.log").relative_to(AUDIT)),
                      "postings_without_output": [r["posting_id"] for r in results if "model_output" not in r],
                      "posting_status": status.reset_index()[["posting_id", "status", "n_skills"]].to_dict("records"),
                      "postings_done": int((status.status == "done").sum()), "postings_failed": int((status.status == "failed").sum())},
        "token_usage": {"new_api_calls": int(usage.api_calls.sum()) if len(usage) else 0,
                        "tokens_in": int(usage.tokens_in.sum()) if len(usage) else 0,
                        "tokens_out": int(usage.tokens_out.sum()) if len(usage) else 0,
                        "per_call_log": "run/token_calls.csv", "calls_logged": len(calls)},
        "cost": cost_block(usage, results),
    }
    (OUT / "model_run_metadata.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
