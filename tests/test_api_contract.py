"""API contract: the live OpenAPI spec must equal the committed docs/api/openapi_v1.json unless the version was bumped
(app.main.API_VERSION). After a deliberate change: bump the version, run python scripts/export_openapi.py, commit.
Also: CORS origins come only from env CORS_ORIGINS.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
COMMITTED = ROOT / "docs/api/openapi_v1.json"


def test_live_spec_matches_committed_file_unless_version_bumped():
    import export_openapi as E
    live, saved = E.spec(), json.loads(COMMITTED.read_text(encoding="utf-8"))
    if E.dump(live) == E.dump(saved):
        return
    assert live["info"]["version"] != saved["info"]["version"], (
        "API spec drifted from docs/api/openapi_v1.json without a version bump: bump app.main.API_VERSION, then run "
        "python scripts/export_openapi.py and commit (or revert the API change)")


def test_committed_spec_lists_every_demo_endpoint():
    paths = json.loads(COMMITTED.read_text(encoding="utf-8"))["paths"]
    want = {"/personas": "get", "/session": "post", "/users/me": "get", "/roles": "get", "/roles/{role_id}/tasks": "get",
            "/requirements/suggest": "post", "/requisitions": "post", "/requisitions/{req_id}/items": "put",
            "/requisitions/{req_id}/transitions": "post", "/requisitions/{req_id}/history": "get",
            "/candidates": "get", "/intro-requests": "post", "/intro-requests/pending": "get",
            "/intro-requests/{intro_id}/respond": "post", "/consent/withdraw": "post", "/engagement": "get"}
    for p, m in want.items():
        assert m in paths.get(p, {}), (p, m)
    assert {"get", "put"} <= set(paths.get("/org/standards", {}))                      # added in 1.1.0


def test_committed_spec_version_matches_the_code_version():
    from app.main import API_VERSION
    saved = json.loads(COMMITTED.read_text(encoding="utf-8"))
    assert saved["info"]["version"] == API_VERSION == "1.3.1"
    item = saved["components"]["schemas"]["ItemIn"]["properties"]
    assert set(item["source"]["enum"]) == {"posting_data", "company_standard", "added_by_user"}
    assert "StandardsIn" in saved["components"]["schemas"]
    assert "user_note" in item and item["reason"].get("deprecated") is True           # 1.1.1: reason = input alias


CORS_PROBE = """
import sys; sys.path[:0] = [{root!r}, {src!r}]
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
for o in ("http://localhost:5173", "http://localhost:3000", "http://evil.example"):
    r = c.options("/roles", headers={{"Origin": o, "Access-Control-Request-Method": "GET"}})
    print(o, r.headers.get("access-control-allow-origin"), r.headers.get("access-control-allow-credentials"))
"""


def probe(env_value):
    env = {k: v for k, v in os.environ.items() if k != "CORS_ORIGINS"}
    if env_value is not None:
        env["CORS_ORIGINS"] = env_value
    code = CORS_PROBE.format(root=str(ROOT), src=str(ROOT / "src"))
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    return dict((l.split()[0], l.split()[1:]) for l in out.stdout.strip().splitlines())


def test_cors_origins_from_env_only():
    on = probe("http://localhost:5173, http://localhost:3000")
    assert on["http://localhost:5173"] == ["http://localhost:5173", "true"]
    assert on["http://localhost:3000"] == ["http://localhost:3000", "true"]
    assert on["http://evil.example"][0] == "None"
    off = probe(None)
    assert all(v[0] == "None" for v in off.values())
    src = (ROOT / "app/main.py").read_text(encoding="utf-8")
    assert 'os.getenv("CORS_ORIGINS", "")' in src                   # no hard-coded default origins


def test_every_endpoint_in_the_frontend_guide_exists_in_the_spec():
    import re
    spec = json.loads(COMMITTED.read_text(encoding="utf-8"))["paths"]
    guide = (ROOT / "docs/frontend_api_guide.md").read_text(encoding="utf-8")

    def matches(path, template):
        a, b = path.strip("/").split("/"), template.strip("/").split("/")
        return len(a) == len(b) and all(y.startswith("{") or x == y or x.startswith("{") for x, y in zip(a, b))

    found = re.findall(r"`(GET|POST|PUT|PATCH|DELETE) (/[^\s`?]*)", guide)
    assert len(found) > 20
    missing = [(m, p) for m, p in found
               if not any(matches(p.rstrip(".,"), t) and m.lower() in ops for t, ops in spec.items())]
    assert not missing, missing
