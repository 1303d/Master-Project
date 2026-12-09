"""Sessions survive an API restart (v1.1.0): scripts/session_secret.py creates the secret once and reuses it;
scripts/run_demo.ps1 puts it in env APP_SESSION_SECRET. Starts the real API (uvicorn) twice on a free local port.
Free, local, fictional sample data. Needs the read-side DB; skipped without it.
"""
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
pytestmark = pytest.mark.skipif(not (ROOT / "data/serving/serving_v1.sqlite").exists(), reason="serving DB not built")


def test_secret_is_created_once_then_reused(tmp_path):
    import session_secret as S
    f = tmp_path / "s" / "session_secret.txt"
    a = S.ensure(f)
    assert len(a) == 64 and f.exists()
    assert S.ensure(f) == a
    f.write_text("short\n", encoding="ascii")
    with pytest.raises(SystemExit):
        S.ensure(f)


def test_run_demo_uses_the_helper_only_when_env_is_unset():
    ps = (ROOT / "scripts/run_demo.ps1").read_text(encoding="utf-8")
    assert "if (-not $env:APP_SESSION_SECRET)" in ps and "scripts\\session_secret.py" in ps
    assert "data/app_state/" in (ROOT / ".gitignore").read_text(encoding="utf-8")    # the secret file is untracked


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start(env, port):
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                         cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(240):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/personas", timeout=2)
            return p
        except Exception:
            if p.poll() is not None:
                raise RuntimeError("API did not start")
            time.sleep(0.25)
    p.kill()
    raise RuntimeError("API did not answer")


def stop(p):
    p.terminate()
    try:
        p.wait(timeout=20)
    except subprocess.TimeoutExpired:
        p.kill()


def call(port, path, cookie=None, body=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method="POST" if body else "GET",
                                 data=body, headers={"Content-Type": "application/json", **(
                                     {"Cookie": cookie} if cookie else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.headers.get("set-cookie")
    except urllib.error.HTTPError as e:
        return e.code, None


def test_restart_in_the_middle_of_a_session(tmp_path):
    import seed_sample_app
    import session_secret as S
    store = tmp_path / "app_state.sqlite"
    assert seed_sample_app.seed(store)["seeded"]
    env = {k: v for k, v in os.environ.items() if k not in ("APP_SESSION_SECRET", "ANTHROPIC_API_KEY")}
    env.update(APP_STATE_DB=str(store), HF_HUB_OFFLINE="1", APP_SESSION_SECRET=S.ensure(tmp_path / "secret.txt"))
    port = free_port()
    p = start(env, port)
    try:
        code, set_cookie = call(port, "/session", body=b'{"user_id": "u-hm"}')
        assert code == 200 and set_cookie
        cookie = set_cookie.split(";")[0]
        assert call(port, "/users/me", cookie)[0] == 200
    finally:
        stop(p)
    # restart with the same secret (what run_demo.ps1 does): the HM is still signed in
    env["APP_SESSION_SECRET"] = S.ensure(tmp_path / "secret.txt")
    p = start(env, port)
    try:
        assert call(port, "/users/me", cookie)[0] == 200
    finally:
        stop(p)
    # control: a new secret (the 1.0.0 behaviour without the file) signs everyone out
    env["APP_SESSION_SECRET"] = "0" * 64
    p = start(env, port)
    try:
        assert call(port, "/users/me", cookie)[0] == 401
    finally:
        stop(p)
