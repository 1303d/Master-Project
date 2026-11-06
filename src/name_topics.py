"""Name all leaf topics with a free Groq model, about 10 topics per call, one prompt for all (Sprint 4).

    py src/name_topics.py --dry-run        # build the batches, print one payload, no API calls
    py src/name_topics.py                  # live Groq calls (cached: a re-run costs nothing)
    py src/name_topics.py --report-only    # agreement with Lochan's names from the cache, no API calls

Input (read only): the frozen Sprint 4 snapshot + topic features made with Lochan's code via src/sprint4_lochan.py
(data/processed/sprint4_input_<run>/, sprint4_features_<run>/). Per topic the payload shows: size, the 10
representative skills (closest to the centroid), up to 10 further ASSIGNED members spread evenly from the centre to
the edge, up to 5 ESCO concepts linked (known_skill) to assigned members, and the 3 nearest topics' top 3 skills.
Weak members, the current label and Lochan's names are never shown.
Model qwen/qwen3.8-27b (Groq, free tier), temperature 0, JSON mode, reasoning hidden. Batches = topics in topic_id
order, BATCH per call. Cache: cache/groq/topic_naming/<sha256(model|prompt sha|settings|payload)>.json.
Output: reports/sprint4_naming_v2/topic_names.csv, agreement_with_lochan.csv, top30_disagreements.csv, summary.md.
Agreement with Lochan's names (his hierarchy_proposal_v2_2.csv, pinned commit): exact = equal after lowercasing and
dropping punctuation / "and" / "&"; close = bge-small cosine of the two names >= 0.80; else different.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
RUN = "hdbscan_10_umap10_ms1_2026-10-23"
SNAP = ROOT / f"data/processed/sprint4_input_{RUN}"
FEAT = ROOT / f"data/processed/sprint4_features_{RUN}"
INDEX = ROOT / "data/processed/sprint3_full_2026-10-22/canonical_v2/embeddings/skill_index.csv"
LOCHAN_NAMES = ROOT / f"lochan/reports/sprint4_naming/{RUN}/hierarchy_proposal_v2_2/hierarchy_proposal.csv"
PROMPT = ROOT / "prompts/topic_naming_batch_v1.txt"
OUT = ROOT / "reports/sprint4_naming_v2"
CACHE = ROOT / "cache/groq/topic_naming"
MODEL = "qwen/qwen3.8-27b"
URL = "https://api.groq.com/openai/v1/chat/completions"
BATCH, N_EXTRA, N_REF, N_NB = 10, 10, 5, 3
SETTINGS = {"temperature": 0.0, "response_format": "json_object", "reasoning_format": "hidden", "batch": BATCH}
# --model gpt-oss (2026-11-05): Qwen's daily Groq quota was used by the v3 batch; names must come from one model.
MODELS = {"qwen": (MODEL, SETTINGS, OUT),
          "gpt-oss": ("openai/gpt-oss-120b", {"temperature": 0.0, "response_format": "json_object",
                                              "reasoning_effort": "low", "include_reasoning": False, "batch": BATCH},
                      ROOT / "reports/sprint4_naming")}
CALLS_LOG = ROOT / "reports/token_calls.csv"
FLAGS = {"ok", "vague", "mixed", "not_a_skill"}


def payloads():
    show = pd.read_csv(INDEX, keep_default_na=False).set_index("skill_key").display_label
    mem = pd.read_csv(SNAP / "memberships.csv", keep_default_na=False)
    mem = mem[mem.state == "assigned"]
    ref = pd.read_csv(SNAP / "reference_links.csv", keep_default_na=False).set_index("skill_key")
    rep = pd.read_csv(FEAT / "representative_skills.csv", keep_default_na=False)
    nb = pd.read_csv(FEAT / "topic_neighbors.csv", keep_default_na=False)
    topics = sorted(mem.topic_id.unique())
    reps = {t: g.sort_values("rank").skill_key.tolist() for t, g in rep.groupby("topic_id")}
    out = []
    for t in topics:
        m = mem[mem.topic_id == t].sort_values("score", ascending=False)
        rest = [k for k in m.skill_key if k not in set(reps[t])]
        pick = [rest[int(i)] for i in np.linspace(0, len(rest) - 1, min(N_EXTRA, len(rest)))] if rest else []
        esco = [ref.ref_label[k] for k in m.skill_key if k in ref.index and ref.verdict[k] == "known_skill"
                and ref.source[k].startswith("ESCO")]
        esco = pd.Series(esco).value_counts().head(N_REF).index.tolist() if esco else []
        nbs = nb[nb.topic_id == t].sort_values("rank").neighbour_id.head(N_NB)
        out.append({"topic_id": t, "n_members": len(m),
                    "central_skills": [show.get(k, k) for k in reps[t]],
                    "more_members_centre_to_edge": [show.get(k, k) for k in pick],
                    "esco_hints": esco,
                    "neighbour_topics": [[show.get(k, k) for k in reps[n][:3]] for n in nbs]})
    return out


def call(system, batch, key):
    extra = {k: v for k, v in SETTINGS.items() if k not in ("temperature", "response_format", "batch")}
    body = {"model": MODEL, "temperature": 0.0, "response_format": {"type": "json_object"}, **extra,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": json.dumps({"topics": batch}, ensure_ascii=False)}]}
    for i in range(8):
        r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=180)
        if r.status_code == 200:
            d = r.json()
            return json.loads(d["choices"][0]["message"]["content"]), d.get("usage", {})
        if r.status_code != 429 and r.status_code < 500:
            raise RuntimeError(f"{r.status_code}: {r.text[:200]}")
        wait = float(r.headers.get("retry-after") or min(120, 5 * 2 ** i))
        print(f"  {r.status_code}, retrying in {wait:.0f}s", flush=True)
        time.sleep(wait)
    raise RuntimeError("too many retries")


def valid(ans, batch):
    want = [b["topic_id"] for b in batch]
    got = {x.get("topic_id"): x for x in ans.get("topics", []) if isinstance(x, dict)}
    bad = [t for t in want if t not in got or not str(got[t].get("name", "")).strip() or got[t].get("flag") not in FLAGS]
    return [got[t] for t in want] if not bad else None


def norm(s):
    s = re.sub(r"[^\w\s]", " ", str(s).lower().replace("&", " "))
    return " ".join(w for w in s.split() if w != "and")


def report(names):
    from sentence_transformers import SentenceTransformer
    lo = pd.read_csv(LOCHAN_NAMES, keep_default_na=False)[["topic_id", "provisional_name"]]
    d = names.merge(lo.rename(columns={"provisional_name": "lochan_name"}), on="topic_id", how="left")
    model = SentenceTransformer("BAAI/bge-small-en-v1.5")
    a = model.encode(d.name.tolist(), normalize_embeddings=True)
    b = model.encode(d.lochan_name.tolist(), normalize_embeddings=True)
    d["cosine"] = (a * b).sum(axis=1).round(3)
    d["agreement"] = np.where(d.name.map(norm) == d.lochan_name.map(norm), "exact",
                              np.where(d.cosine >= 0.80, "close", "different"))
    d.to_csv(OUT / "agreement_with_lochan.csv", index=False)
    top = d[d.agreement == "different"].sort_values(["cosine", "n_members"], ascending=[True, False]).head(30)
    top.to_csv(OUT / "top30_disagreements.csv", index=False)
    return d, top


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--delay", type=float, default=8.0, help="seconds between live calls")
    ap.add_argument("--model", choices=MODELS, default="qwen")
    ap.add_argument("--max-calls", type=int, default=0, help="stop after this many live calls (0 = no limit)")
    args = ap.parse_args()
    global MODEL, SETTINGS, OUT
    MODEL, SETTINGS, OUT = MODELS[args.model]
    live = 0
    system = PROMPT.read_text(encoding="utf-8")
    psha = hashlib.sha256(system.encode()).hexdigest()
    P = payloads()
    batches = [P[i:i + BATCH] for i in range(0, len(P), BATCH)]
    print(f"{len(P)} topics, {len(batches)} batches; prompt sha {psha[:12]}")
    if args.dry_run:
        print(json.dumps(batches[0][:2], indent=1, ensure_ascii=False))
        return
    load_dotenv(ROOT / ".env")
    key = os.getenv("GROQ_API_KEY")
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    rows, failed, tin, tout = [], [], 0, 0
    for i, batch in enumerate(batches):
        text = json.dumps({"topics": batch}, ensure_ascii=False, sort_keys=True)
        ck = hashlib.sha256(f"{MODEL}|{psha}|{json.dumps(SETTINGS, sort_keys=True)}|{text}".encode()).hexdigest()
        f = CACHE / f"{ck}.json"
        if f.exists():
            ans = json.loads(f.read_text(encoding="utf-8"))["answer"]
        elif args.report_only or (args.max_calls and live >= args.max_calls):
            failed.append(i)
            continue
        else:
            ans = None
            for attempt in range(2):  # one retry on an invalid answer (same request; answers are not cached then)
                try:
                    a, u = call(system, batch, key)
                except (RuntimeError, ValueError, requests.RequestException) as e:
                    print(f"batch {i}: {e}", flush=True)
                    break
                live += 1
                tin, tout = tin + u.get("prompt_tokens", 0), tout + u.get("completion_tokens", 0)
                with open(CALLS_LOG, "a", encoding="utf-8") as fh:
                    fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())},groq,{MODEL},"
                             f"topic_naming_batch_v1,batch_{i:02d},{u.get('prompt_tokens', 0)},"
                             f"{u.get('completion_tokens', 0)}\n")
                if valid(a, batch):
                    ans = a
                    f.write_text(json.dumps({"model": MODEL, "prompt_sha256": psha, "settings": SETTINGS,
                                             "topics": [b["topic_id"] for b in batch], "usage": u, "answer": a},
                                            ensure_ascii=False, indent=1), encoding="utf-8")
                    break
                print(f"batch {i}: invalid answer (attempt {attempt + 1})", flush=True)
            time.sleep(args.delay)
            if ans is None:
                failed.append(i)
                continue
        for x, b in zip(valid(ans, batch), batch):
            rows.append({"topic_id": b["topic_id"], "n_members": b["n_members"], "name": x["name"].strip(),
                         "flag": x["flag"], "reason": x.get("reason", ""),
                         "central_skills": "; ".join(b["central_skills"])})
        print(f"batch {i + 1}/{len(batches)} ok", flush=True)
    print(f"tokens this run: in {tin}, out {tout}; failed batches: {failed}")
    if failed:
        sys.exit("not all batches named: re-run (finished batches come from the cache)")
    names = pd.DataFrame(rows)
    names.to_csv(OUT / "topic_names.csv", index=False)
    d, top = report(names)
    md = [f"# Topic names v2: {MODEL} (Groq, free), {len(names)} HDBSCAN topics, {BATCH} per call", "",
          f"Prompt `prompts/topic_naming_batch_v1.txt` (sha {psha[:12]}); script `src/name_topics.py`; one prompt for all.",
          "AI-generated, unreviewed.", "", "## Flags", "", names.flag.value_counts().to_frame("topics").to_markdown(),
          "", "## Agreement with Lochan's names (exact / close = cosine >= .80 / different)", "",
          d.agreement.value_counts().to_frame("topics").to_markdown(), "",
          "30 biggest disagreements (lowest name cosine): `top30_disagreements.csv`.", ""]
    (OUT / "summary.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
