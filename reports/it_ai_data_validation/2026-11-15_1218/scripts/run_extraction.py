"""Run the project's own extractor (src/extract_skills.py main()) on the 20 audit postings, unchanged, except
that its OUTPUT paths point into this audit folder so no existing results/logs are touched.

    .venv/bin/python reports/it_ai_data_validation/2026-11-15_1218/scripts/run_extraction.py

Same as the v8 dev run (reports/v8_dev_evaluation_2026-10-30/01_run_manifest.csv, row qwen_qwen3.8-27b_v8):
  --provider groq --model qwen/qwen3.8-27b --typed --types skill,knowledge,tool --temperature 0 (+ reasoning_format
  hidden, set by the runner) --delay 40, prompt skill_extraction_v8.txt.
Kept from the runner: prompt loading, JSON hint, cache (cache/groq/<sha256>.json, re-runs are free), 8-attempt
retry with back-off on 429/5xx, answer validation before caching, test-set guard.
Redirected: data/processed/* -> run/, reports/token_usage.csv and token_calls.csv -> run/.
Disabled: Langfuse tracing (optional in the runner; keeps this audit's postings out of the team's trace project).
API keys are read from .env by the runner and never printed.
"""
import shutil
import sys
from pathlib import Path

AUDIT = Path(__file__).resolve().parents[1]
ROOT = AUDIT.parents[2]
sys.path.insert(0, str(ROOT / "src"))
import extract_skills as ex  # noqa: E402

RUN = AUDIT / "run"
RUN.mkdir(exist_ok=True)
PROMPT_SRC = ROOT / " review_inputs" / "skill_extraction_v8.txt"
(AUDIT / "prompt").mkdir(exist_ok=True)
shutil.copyfile(PROMPT_SRC, AUDIT / "prompt" / "skill_extraction_v8.txt")  # byte copy (CRLF, as received)

ex.PROCESSED = RUN
ex.USAGE = RUN / "token_usage.csv"
ex.CALLS_LOG = RUN / "token_calls.csv"
ex.langfuse_client = lambda: None

ARGS = ["--provider", "groq", "--model", "qwen/qwen3.8-27b", "--typed", "--types", "skill,knowledge,tool",
        "--temperature", "0", "--prompt", str(PROMPT_SRC), "--postings", str(AUDIT / "inputs" / "postings_for_runner.csv"),
        "--tag", "itai_audit", "--delay", "40"]

if __name__ == "__main__":
    (RUN / "command.txt").write_text("extract_skills.main() with argv:\n" + " ".join(ARGS) + "\n", encoding="utf-8")
    sys.argv = ["extract_skills.py"] + ARGS
    ex.main()
