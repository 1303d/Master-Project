"""The same demo story (scripts/demo_flow.py, fresh sample seed) gives the same normalised transcript on
DB_BACKEND=sqlite and on DB_BACKEND=supabase. Each run is a separate process; the Supabase run uses its own throwaway
app-state schema (dropped afterwards) and reads the shared serving schema. Skipped without SUPABASE_DB_URL (a teammate
without Supabase keys). Free: no paid calls."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

RUN = """
import json, sys, tempfile
from pathlib import Path
sys.path[:0] = [{root!r}, {src!r}, {scripts!r}]
import demo_flow
from app import state
try:
    print("TRANSCRIPT" + json.dumps(demo_flow.fresh_run(Path(tempfile.mkdtemp()))))
finally:
    for s in list(state.made_schemas):
        state.drop_pg_schema(s)
"""


def story(backend: str) -> list:
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "APP_STATE_PG_PER_PATH")}
    env.update(DB_BACKEND=backend, HF_HUB_OFFLINE="1")
    if backend == "supabase":
        env["APP_STATE_PG_PER_PATH"] = "1"
    code = RUN.format(root=str(ROOT), src=str(ROOT / "src"), scripts=str(ROOT / "scripts"))
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=1200,
                         encoding="utf-8")
    line = next((l for l in out.stdout.splitlines() if l.startswith("TRANSCRIPT")), None)
    assert out.returncode == 0 and line, (backend, out.stderr[-3000:])
    return json.loads(line[len("TRANSCRIPT"):])


@pytest.mark.skipif("--allow-supabase-egress" not in sys.argv,
                    reason="runs the story on Supabase (~100 MB egress): needs --allow-supabase-egress")
@pytest.mark.skipif(not os.getenv("SUPABASE_DB_URL"), reason="no SUPABASE_DB_URL (local sqlite-only setup)")
@pytest.mark.skipif(not (ROOT / "data/serving/serving_v1.sqlite").exists(), reason="serving DB not built")
def test_same_demo_story_same_transcript_on_sqlite_and_supabase():
    a, b = story("sqlite"), story("supabase")
    diff = [x["step"] for x, y in zip(a, b) if x != y]
    assert len(a) == len(b) == 45 and not diff, f"steps that differ: {diff[:5]}"
    saved = json.loads((ROOT / "docs/api/demo_transcript.json").read_text(encoding="utf-8"))
    assert b == saved
