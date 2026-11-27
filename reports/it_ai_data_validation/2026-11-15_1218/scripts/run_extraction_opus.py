"""Opus run of the same 20 audit postings through the project's own extractor (src/extract_skills.py main()).
Same redirects as run_extraction.py (Qwen); outputs go to run_opus/ so Qwen results in run/ are untouched.

    .venv/bin/python reports/it_ai_data_validation/2026-11-15_1218/scripts/run_extraction_opus.py

Model id claude-opus-5-5 was confirmed with `src/extract_skills.py --provider anthropic --list-models` (2026-11-15).
Provider path = AnthropicBackend: official anthropic SDK, messages.create, max_tokens 16000, structured output
(output_config json_schema, strict, type enum skill|knowledge|tool). The runner sends no temperature for anthropic
(call setting temperature = None). Cache: cache/anthropic/<sha256>.json, key includes the model id, so Opus entries
never mix with Qwen (cache/groq/) or earlier Haiku entries. Key: ANTHROPIC_API_KEY from .env (never printed).
--delay 1 as in the Haiku v8 dev run (no free-tier pacing needed).
"""
import shutil
import sys
from pathlib import Path

AUDIT = Path(__file__).resolve().parents[1]
ROOT = AUDIT.parents[2]
sys.path.insert(0, str(ROOT / "src"))
import extract_skills as ex  # noqa: E402

RUN = AUDIT / "run_opus"
RUN.mkdir(exist_ok=True)
PROMPT_SRC = ROOT / " review_inputs" / "skill_extraction_v8.txt"

ex.PROCESSED = RUN
ex.USAGE = RUN / "token_usage.csv"
ex.CALLS_LOG = RUN / "token_calls.csv"
ex.langfuse_client = lambda: None

ARGS = ["--provider", "anthropic", "--model", "claude-opus-5-5", "--typed", "--types", "skill,knowledge,tool",
        "--prompt", str(PROMPT_SRC), "--postings", str(AUDIT / "inputs" / "postings_for_runner.csv"),
        "--tag", "itai_audit", "--delay", "1"]

if __name__ == "__main__":
    (RUN / "command.txt").write_text("extract_skills.main() with argv:\n" + " ".join(ARGS) + "\n", encoding="utf-8")
    sys.argv = ["extract_skills.py"] + ARGS
    ex.main()
