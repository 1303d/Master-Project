"""Demo rehearsal, one command (freeze decision Dec 10, 12:00; docs/demo_runbook.md "Freeze checklist").
Free, no paid calls. Same file on the three demo branches; the option must match the checkout:

  option     branch               sign-in                    store (DB_BACKEND=supabase)
  v2         ui-integration-v2    personas (her demo form)   app_state_v2
  v2-auth    auth-approval        AUTH_MODE=supabase         app_state_auth (+ the example.com demo accounts)
  v1         ui-integration       personas                   app_state (the shared one: the freeze fallback)

Steps: 1 reset the demo store; 2 start the API (Python, uvicorn) and check the warm-up (first title match < 1 s);
3 the click path (scripts/ui_e2e.py: 3 browser windows on v2 and v2-auth, which signs in with the demo
accounts; 1 window on v1); 4 final reset, so the store
is clean for the demo (v2-auth: demo accounts approved again).

  python scripts/rehearse.py --option v2                       # SQLite (default): local, no network
  python scripts/rehearse.py --option v2 --backend supabase --allow-supabase-egress    # Supabase: team's OK only
Needs the UI served on --ui (docker compose up -d ui, or python -m http.server 3000 --directory ui) and port
--api-port free. v2-auth on SQLite uses the local fake Auth server (no e-mail); on Supabase the real Supabase Auth,
SUPABASE_SERVICE_ROLE_KEY (this script only, never the API) and DEMO_ACCOUNT_PASSWORD (never printed).
Writes reports/integration/rehearsal_<option>_<backend>.json (numbers and step names only; no e-mail addresses).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
BRANCH = {"v2": "ui-integration-v2", "v2-auth": "auth-approval", "v1": "ui-integration"}
SCHEMA = {"v2": "app_state_v2", "v2-auth": "app_state_auth", "v1": "app_state"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PY = sys.executable


def say(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def branch_ok(option: str) -> str:
    """The option needs its branch's code (checked by files, so a detached checkout of the branch also works)."""
    has = lambda p: (ROOT / p).exists()
    found = "v2-auth" if has("app/auth.py") else "v2" if has("sql/migrations/0007_employee_persona.sql") else "v1"
    if found != option:
        raise SystemExit(f"STOP: --option {option} needs branch {BRANCH[option]}; this checkout is {BRANCH[found]} "
                         f"(git checkout {BRANCH[option]}).")
    return found


def run(cmd, env, what):
    out = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        raise SystemExit(f"STOP: {what} failed:\n{EMAIL.sub('<email>', out.stderr[-1500:])}")
    return out.stdout


def reset(env, backend):
    cmd = [PY, "scripts/reset_demo.py"] + (["--confirm-shared"] if backend == "supabase" else [])
    return run(cmd, env, "reset").strip().splitlines()[-1][:200]


def demo_accounts(env, backend, fake_url, password):
    """v2-auth: the five example.com accounts, confirmed and approved (a reset empties user_access)."""
    code = ("import os, sys; sys.path[:0] = ['.', 'src', 'scripts']; os.environ['DEMO_ACCOUNT_PASSWORD']\n"
            "import create_demo_accounts as d\nfrom app import state\n")
    if backend == "sqlite":
        code += (f"c = state.connect()\nprint(len(d.run(c, d.AuthAdmin({fake_url!r}, 'fake-service'), "
                 "os.environ['DEMO_ACCOUNT_PASSWORD'])), 'accounts ready'); c.close()\n")
        run([PY, "-c", code], env, "demo accounts")
    else:
        run([PY, "scripts/create_demo_accounts.py"], env, "demo accounts")


def wait_api(api, proc, seconds=600):
    t = time.time()
    while time.time() - t < seconds:
        if proc.poll() is not None:
            raise SystemExit("STOP: the API stopped at startup (see the API log in the temp folder named above)")
        try:
            urllib.request.urlopen(api + "/openapi.json", timeout=2)
            return time.time() - t
        except Exception:
            time.sleep(1)
    raise SystemExit("STOP: the API did not start")


def main() -> int:
    import egress_guard
    allow = egress_guard.take_flag()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--option", choices=sorted(BRANCH), required=True)
    ap.add_argument("--backend", choices=("sqlite", "supabase"), default="sqlite")
    ap.add_argument("--ui", default="http://localhost:3000")
    ap.add_argument("--api-port", type=int, default=8000)
    a = ap.parse_args()
    branch_ok(a.option)
    if a.backend == "supabase" and not allow:
        raise SystemExit(f"STOP: a rehearsal on Supabase costs egress (~15-20 MB). {egress_guard.WHY}")
    tmp = Path(tempfile.mkdtemp(prefix=f"rehearsal_{a.option}_"))
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY",)}
    env.update(HF_HUB_OFFLINE="1", DB_BACKEND=a.backend, CORS_ORIGINS=a.ui, PYTHONIOENCODING="utf-8")
    env.pop("SERVING_FULL_LOAD", None)
    if a.backend == "sqlite":
        env["APP_STATE_DB"] = str(tmp / "app_state.sqlite")
        env.pop("SUPABASE_DB_URL", None)
    else:
        env["APP_STATE_SCHEMA"] = SCHEMA[a.option]
    res = {"option": a.option, "branch": BRANCH[a.option], "backend": a.backend, "steps": []}
    fake = None
    password = None
    if a.option == "v2-auth":
        env["AUTH_MODE"] = "supabase"
        if a.backend == "sqlite":                 # local fake Supabase Auth: no account is made, no e-mail is sent
            import fake_supabase_auth
            fake = fake_supabase_auth.start(9999)
            password = "Demo-" + os.urandom(6).hex()
            env.update(SUPABASE_URL="http://localhost:9999", SUPABASE_ANON_KEY=fake_supabase_auth.ANON,
                       DEMO_ACCOUNT_PASSWORD=password)
        else:
            import env_file
            env_file.load("SUPABASE_URL", "SUPABASE_ANON_KEY", "DEMO_ACCOUNT_PASSWORD",
                          only=("SUPABASE_URL", "SUPABASE_ANON_KEY", "DEMO_ACCOUNT_PASSWORD"))
            password = os.environ["DEMO_ACCOUNT_PASSWORD"]
            env.update(SUPABASE_URL=os.environ["SUPABASE_URL"], SUPABASE_ANON_KEY=os.environ["SUPABASE_ANON_KEY"])
    else:
        env["AUTH_MODE"] = "personas"
    api = f"http://localhost:{a.api_port}"                # the browsers use localhost (CORS)
    api_py = f"http://127.0.0.1:{a.api_port}"             # this script: Python on Windows waits ~2 s on "localhost"
    say(f"rehearsal {a.option} on {a.backend} (branch {BRANCH[a.option]}); temp folder {tmp}")

    def step(name, fn):
        t = time.time()
        try:
            detail = fn()
            ok = True
        except SystemExit as e:
            detail, ok = str(e)[:300], False
        res["steps"].append({"step": name, "ok": ok, "seconds": round(time.time() - t, 1), "detail": detail})
        say(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail else ""))
        return ok

    def do_reset():
        out = reset(env, a.backend)
        if a.option == "v2-auth":
            demo_accounts(env, a.backend, "http://localhost:9999", password)
        return "store reset" + (", demo accounts approved" if a.option == "v2-auth" else "")

    proc = None
    try:
        if not step("1 reset the demo store", do_reset):
            return 1
        log = open(tmp / "api.log", "w", encoding="utf-8")
        proc = subprocess.Popen([PY, "-m", "uvicorn", "app.main:app", "--port", str(a.api_port)], cwd=ROOT, env=env,
                                stdout=log, stderr=subprocess.STDOUT)

        def warm():
            started = wait_api(api_py, proc)
            text = (tmp / "api.log").read_text(encoding="utf-8", errors="replace")
            if a.option == "v1":                      # no startup warm-up on v1: the first match warms the model
                t = time.time()
                req = urllib.request.Request(api_py + "/roles/match", data=b'{"title": "data engineer"}',
                                             headers={"Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=300).read()
                return f"API up in {started:.0f} s; warm-up match (v1, by this script) {time.time() - t:.1f} s"
            m = re.search(r"warm-up title match done in ([\d.]+) s", text)
            if not m:
                raise SystemExit("no warm-up line in the API log")
            src = re.search(r"serving data loaded from (.+?) in", text)
            detail = f"API up in {started:.0f} s; warm-up {m.group(1)} s; serving: {src.group(1) if src else '?'}"
            if a.option == "v2":                      # first title match after startup (open in personas mode)
                t = time.time()
                req = urllib.request.Request(api_py + "/roles/match", data=b'{"title": "Pastry Chef"}',
                                             headers={"Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=60).read()
                first = time.time() - t
                if first >= 1.0:
                    raise SystemExit(f"first title match took {first:.2f} s (bar: under 1 s)")
                detail += f"; first match {first:.2f} s"
            return detail
        if not step("2 start the API and warm up", warm):
            return 1

        def click_path():
            import ui_e2e
            out = ui_e2e.run(a.ui, api, password) if a.option == "v2-auth" else ui_e2e.run(a.ui, api)
            steps = [r for r in out if "step" in r]
            errs = out[-1].get("page_errors", [])
            res["click_path"] = [{"step": r["step"], "name": r["name"], "ok": r["ok"]} for r in steps]
            if not all(r["ok"] for r in steps) or errs:
                raise SystemExit(f"{sum(r['ok'] for r in steps)} of {len(steps)} steps; page errors {len(errs)}")
            where = ("1 browser window (v1 keeps route and offer in the browser: one window, as its runbook says)"
                     if a.option == "v1" else "3 browser windows")
            return f"{len(steps)} of {len(steps)} steps, {where}, 0 page errors"
        step("3 the demo click path", click_path)
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=30)
    step("4 final reset (clean store for the demo)", do_reset)
    if fake:
        fake[0].shutdown()
    leaks = len(EMAIL.findall((tmp / "api.log").read_text(encoding="utf-8", errors="replace")))
    res["emails_in_api_log"] = leaks
    out = ROOT / f"reports/integration/rehearsal_{a.option}_{a.backend}.json"
    text = json.dumps(res, indent=1, ensure_ascii=False)
    assert not EMAIL.search(text), "an e-mail address in the results"
    out.write_text(text + "\n", encoding="utf-8")
    ok = all(s["ok"] for s in res["steps"]) and not leaks
    say(f"{'REHEARSAL GREEN' if ok else 'REHEARSAL NOT GREEN'}: {sum(s['ok'] for s in res['steps'])} of "
        f"{len(res['steps'])} steps; e-mail addresses in the API log: {leaks}; results in {out.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
