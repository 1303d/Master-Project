"""Task 2 (eval180): run prompts v8 and v9 on the 150 dev postings, same model and settings, spread over days.

    python scripts/run_eval180.py            # loops until both prompts have all 150 postings; safe to restart
    python scripts/run_eval180.py --status   # progress only, no API calls

Input:  data/eval/dev_150.csv, built once from eval_set_180.csv (split = dev), contacts masked with
        gold_tool.hide_contacts. Order = rank, then sector, so every block of 10 covers all 3 sectors.
Runs:   v8 and v9 alternate in blocks of 10 postings (--limit 10, 20, ...): both prompts see the same quota days.
        A block with failures (Groq daily limit) is retried after a pause; the cache makes retries free.
Output: data/eval/runs/<prompt>_<model>_<start date>/ (statements, typed, extraction_postings, cache_keys).
        One line per finished prompt in data/eval/LOG.md.
"""
import argparse, subprocess, sys, time
from datetime import date, datetime
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gold_tool import hide_contacts  # noqa: E402  (same masker as the sample and Greenhouse; do not change)

E = ROOT / "data" / "eval"
DEV = E / "dev_150.csv"
MODEL, PROVIDER = "qwen/qwen3.8-27b", "groq"
PROMPTS = {"v8": ROOT / "prompts" / "skill_extraction_v8.txt", "v9": ROOT / "prompts" / "skill_extraction_v9.txt"}
SETTINGS = ["--typed", "--types", "skill,knowledge,tool", "--temperature", "0", "--delay", "40"]  # = v8 dev run 10-30
STEP, PAUSE = 10, 1800


def build_dev():
    e = pd.read_csv(E / "eval_set_180.csv", encoding="utf-8-sig")
    d = e[e.split == "dev"].sort_values(["rank", "sector"]).copy()
    assert len(d) == 150 and not d.posting_id.isin(e[e.split == "surprise"].posting_id).any()
    d["description"] = d.description.map(hide_contacts)
    d.insert(0, "n", range(1, len(d) + 1))
    d = d[["n", "posting_id", "sector", "role_group", "title", "company_name", "description"]]
    if DEV.exists():
        old = pd.read_csv(DEV, encoding="utf-8-sig")
        if list(old.posting_id) != list(d.posting_id):
            sys.exit("dev_150.csv exists with other postings/order. Stop: the runs must use one fixed file.")
        return
    d.to_csv(DEV, index=False, encoding="utf-8-sig")
    print(f"wrote {DEV} (150 postings, contacts masked)")


def run_dir(pv):
    slug = MODEL.replace("/", "_")
    found = sorted((E / "runs").glob(f"{pv}_{slug}_*"))
    return found[0] if found else E / "runs" / f"{pv}_{slug}_{date.today()}"


def progress(pv):
    f = run_dir(pv) / f"extraction_postings_{MODEL.replace('/', '_')}_eval180dev_{pv}.csv"
    if not f.exists():
        return 0, 0
    p = pd.read_csv(f)
    return int((p.status == "done").sum()), int((p.status == "failed").sum())


def extract(pv, k):
    out = run_dir(pv)
    out.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(ROOT / "src" / "extract_skills.py"), "--provider", PROVIDER, "--model", MODEL,
           "--prompt", str(PROMPTS[pv]), "--postings", str(DEV), "--limit", str(k), "--tag", f"eval180dev_{pv}",
           "--out-dir", str(out), *SETTINGS]
    subprocess.run(cmd, cwd=ROOT)
    return progress(pv)


def log_done(pv):
    done, failed = progress(pv)
    line = (f"| {date.today()} | {PROMPTS[pv].name} | {MODEL} ({PROVIDER}) | {' '.join(SETTINGS)}, reasoning hidden | "
            f"dev_150 (masked) | {done} done, {failed} failed | {run_dir(pv).relative_to(ROOT)} |\n")
    log = E / "LOG.md"
    if not log.exists():
        log.write_text("# eval180 run log\n\n| date | prompt | model | settings | set | postings | folder |\n"
                       "|---|---|---|---|---|---|---|\n", encoding="utf-8")
    with log.open("a", encoding="utf-8") as f:
        f.write(line)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    build_dev()
    if a.status:
        for pv in PROMPTS:
            print(pv, "done/failed:", progress(pv), run_dir(pv))
        return
    k = STEP
    while True:
        k = min(k, 150)
        res = {pv: extract(pv, k) for pv in PROMPTS}
        print(f"[{datetime.now():%Y-%m-%d %H:%M}] block up to {k}: {res}", flush=True)
        if all(done >= k for done, _ in res.values()):
            if k == 150:
                break
            k += STEP
        else:
            print(f"failures (likely Groq daily limit); pausing {PAUSE // 60} min, cache resumes", flush=True)
            time.sleep(PAUSE)
    for pv in PROMPTS:
        log_done(pv)
    print("both prompts finished on all 150 dev postings")


if __name__ == "__main__":
    main()
