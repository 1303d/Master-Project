"""The app runs without ANTHROPIC_API_KEY (the shared class key, paid runs only with Dhanush's approval), and no
deploy file passes it on: not the image, compose, the entrypoint or the demo scripts."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROBE = """
import os, sys
sys.path[:0] = [{root!r}, {src!r}]
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
ok = 401 if os.getenv("AUTH_MODE") == "supabase" else 200     # supabase: the sign-in gate answers (no token here)
assert c.get("/roles").status_code == ok
assert c.post("/roles/match", json={{"title": "Data Scientist"}}).status_code == ok
assert "ANTHROPIC_API_KEY" not in os.environ, "the app loaded the paid key"
print("ok")
"""


def test_api_starts_and_answers_without_the_paid_key(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    env.update(HF_HUB_OFFLINE="1", TAXONOMY_ENV_FILE=str(tmp_path / "none.env"))
    if not (ROOT / "data/serving/serving_v1.sqlite").exists():
        import pytest
        pytest.skip("serving DB not built")
    out = subprocess.run([sys.executable, "-c", PROBE.format(root=str(ROOT), src=str(ROOT / "src"))], env=env,
                         capture_output=True, text=True, timeout=600)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stderr[-2000:]


def test_the_test_session_has_no_paid_key():
    assert "ANTHROPIC_API_KEY" not in os.environ


def test_no_deploy_file_passes_the_paid_key_on():
    for f in ("Dockerfile", "docker-compose.yml"):
        assert "ANTHROPIC" not in (ROOT / f).read_text(encoding="utf-8"), f
    assert "unset ANTHROPIC_API_KEY" in (ROOT / "scripts/docker_entrypoint.sh").read_text(encoding="utf-8")
    for f in ("scripts/run_demo.ps1", "scripts/reset_demo.ps1"):
        assert "Remove-Item Env:ANTHROPIC_API_KEY" in (ROOT / f).read_text(encoding="utf-8"), f
    ignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
    assert "**/.env" in ignore and "**/*.env" in ignore
    for p in (ROOT / "app").rglob("*.py"):                # the API loads only named keys (only=...), never all
        for line in p.read_text(encoding="utf-8").splitlines():
            if "env_file" in line and ".load(" in line:
                assert "only=" in line, (p.name, line.strip())
