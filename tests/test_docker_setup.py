"""Docker demo setup (docs/docker_changes_for_priyanka.md): static checks of the safety rules. Free, no Docker needed.
The image build, the container run and the demo story over HTTP are checked by hand (docs/releases/demo-2026-12-11.md).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def lines(p):
    return [x.strip() for x in (ROOT / p).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]


def test_dockerignore_is_an_allowlist_without_data():
    ig = lines(".dockerignore")
    assert ig[0] == "*"
    allowed = [x[1:] for x in ig if x.startswith("!")]
    # one exception: the serving release file (the hosted API starts from it; private registry only)
    assert not any(a.startswith(("data", "cache", "reports", "exports", ".env")) for a in allowed
                   if a != "data/serving/serving_v1.sqlite")
    assert ig.index("!data/serving/serving_v1.sqlite") > ig.index("**/*.sqlite")   # only that file, nothing else
    assert {"**/.env", "**/*.env", "**/*.sqlite"} <= set(ig)


def test_no_secret_or_data_baked_into_the_image():
    df = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "APP_SESSION_SECRET=" not in df and "API_KEY" not in df and "CORS_ORIGINS" not in df
    assert "HF_HUB_OFFLINE=1" in df and "AS demo" in df and df.rstrip().splitlines()[-1].startswith("CMD")  # pipeline last


def test_compose_mounts_the_db_read_only_and_keeps_state_on_a_volume():
    dc = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "./data/serving:/app/data/serving:ro" in dc and "app_state:/state" in dc
    assert "APP_SESSION_SECRET: ${APP_SESSION_SECRET:-}" in dc and "CORS_ORIGINS: ${CORS_ORIGINS:-" in dc
    assert '"127.0.0.1:${API_PORT:-8000}:8000"' in dc


def test_entrypoint_hides_api_keys_and_migrates_before_start():
    sh = (ROOT / "scripts/docker_entrypoint.sh").read_text(encoding="utf-8")
    order = [sh.index(s) for s in ("unset ANTHROPIC_API_KEY", "session_secret.py", "migrate_app.py",
                                   "seed_sample_app.py", "uvicorn")]
    assert order == sorted(order)


def test_compose_serves_the_ui_and_allows_it_through_cors():
    dc = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    ui = dc[dc.index("  ui:"):]
    assert '"127.0.0.1:${UI_PORT:-3000}:3000"' in ui and "./ui:/ui:ro" in ui and "http.server" in ui
    assert "CORS_ORIGINS: ${CORS_ORIGINS:-http://localhost:3000" in dc
    js = (ROOT / "ui/js/api.js").read_text(encoding="utf-8")
    assert "credentials: 'include'" in js and "'http://localhost:8000'" in js
