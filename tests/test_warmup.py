"""Startup warm-up (app/main.py lifespan): the language model is loaded before the first request, so the first
POST /roles/match after startup answers in under 1 s. Runs in a fresh process (no model cached by other tests).
Free, local; the warm-up uses a fixed internal title, no user data."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data/serving/serving_v1.sqlite").exists(), reason="serving DB not built")

RUN = """
import json, sys, time
sys.path[:0] = [{root!r}, {src!r}]
from fastapi.testclient import TestClient
from app.main import app
with TestClient(app) as c:                       # runs the startup (lifespan) with its warm-up
    t = time.perf_counter()
    r = c.post("/roles/match", json={{"title": "Pastry Chef"}})
    print("RESULT" + json.dumps({{"status": r.status_code, "seconds": time.perf_counter() - t}}))
"""


def test_first_title_match_after_startup_is_fast():
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    env["HF_HUB_OFFLINE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"            # the startup line has "…" (the Windows console code page cannot)
    out = subprocess.run([sys.executable, "-c", RUN.format(root=str(ROOT), src=str(ROOT / "src"))], env=env,
                         capture_output=True, text=True, timeout=600, encoding="utf-8")
    line = next((l for l in out.stdout.splitlines() if l.startswith("RESULT")), None)
    assert out.returncode == 0 and line, out.stderr[-2000:]
    assert "warm-up title match done in" in out.stdout
    res = json.loads(line[len("RESULT"):])
    assert res["status"] == 200 and res["seconds"] < 1.0, res
