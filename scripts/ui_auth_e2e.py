"""Browser check of AUTH_MODE=supabase (branch auth-approval), fully local: a fake Supabase Auth server
(scripts/fake_supabase_auth.py), a fresh app-state store with the demo accounts, and the API on --api-port in
AUTH_MODE=supabase. Nothing goes to Supabase Auth and no e-mail is sent (links come from the fake server's outbox).

Part 3: the hard-case UI part (scripts/hard_cases.py run_ui) signed in as the Maya demo account.
Part 1, access (12 steps): sign-up with the privacy notice, confirm, the waiting page (no data, no menus), a pending
user calling the API directly, admin-only rules, approve / revoke / delete, forgot and reset password, employees see
posted roles only. Part 2: the 3-browser demo story (scripts/ui_e2e.py, 16 steps) with the demo accounts.

  python scripts/ui_auth_e2e.py [--backend sqlite|supabase --allow-supabase-egress] [--ui http://localhost:3000] [--api-port 8000]
--backend supabase uses APP_STATE_SCHEMA (default app_state_auth, never app_state or app_state_v2): it is reset with
scripts/reset_demo.py's reset (drop, the migration runner, the seed). Back up first (scripts/backup_supabase.py). Needs the UI served on --ui. Free; no paid calls.
Writes reports/integration/ui_auth_e2e_results_<backend>.json (no e-mail addresses, no posting text) and screenshots to
reports/integration/ui_auth_e2e/ (local only, gitignored).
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
SHOTS = ROOT / "reports/integration/ui_auth_e2e"
RESULTS = ROOT / "reports/integration"                # ui_auth_e2e_results_<backend>.json
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
NEWBIE = "newcomer@example.com"
PASSWORD = "Demo-" + os.urandom(6).hex()          # this run only: never printed, never stored


def store_env(backend: str, tmp: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "SUPABASE_SERVICE_ROLE_KEY")}
    env.update(HF_HUB_OFFLINE="1", DB_BACKEND=backend)
    if backend == "sqlite":
        env["APP_STATE_DB"] = str(tmp / "app_state.sqlite")
    else:
        env["APP_STATE_SCHEMA"] = os.getenv("APP_STATE_SCHEMA") or "app_state_auth"
    return env


def setup_store(env: dict, fake_url: str):
    """A fresh seeded store plus the demo accounts (made in the fake Auth through the real admin-API client)."""
    import seed_sample_app
    from app import state
    import create_demo_accounts as d
    os.environ.update(env)
    if env["DB_BACKEND"] == "sqlite":
        assert seed_sample_app.seed(Path(env["APP_STATE_DB"]))["seeded"]
    else:                                      # this branch's own schema: drop, migration runner, seed
        import reset_demo
        assert state.pg_schema() not in ("app_state", "app_state_v2"), "never the shared or v2 schema"
        reset_demo.reset(confirm_shared=True)
    c = state.connect()
    try:
        d.run(c, d.AuthAdmin(fake_url, "fake-service"), PASSWORD)
    finally:
        c.close()


def wait_up(url, seconds=300):
    t = time.time()
    while time.time() - t < seconds:
        try:
            urllib.request.urlopen(url + "/health", timeout=2)
            return
        except Exception:
            time.sleep(1)
    raise SystemExit("API did not start")


def access_story(browser, ui, api, fa):
    from playwright.sync_api import expect
    results, errors, n = [], [], [0]
    ctxs = {}

    def page(k):
        if k not in ctxs:
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            ctx.add_init_script(f"localStorage.setItem('rs_api', {json.dumps(api)})")
            p = ctx.new_page()
            p.on("pageerror", lambda e, k=k: errors.append(f"{k}: {e}"))
            ctxs[k] = p
        return ctxs[k]

    def step(name, k, fn):
        n[0] += 1
        shot = SHOTS / f"{n[0]:02d}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:60]}.png"
        try:
            fn(page(k))
            ok, err = True, None
        except Exception as e:
            ok, err = False, f"{type(e).__name__}: {EMAIL.sub('<email>', (str(e) or repr(e)).splitlines()[0][:300])}"
        try:
            page(k).screenshot(path=str(shot), full_page=True)
        except Exception:
            pass
        results.append({"step": n[0], "window": k, "name": name, "ok": ok, "error": err, "screenshot": shot.name})
        print(("PASS " if ok else "FAIL ") + f"{n[0]:02d} [{k}] {name}" + ("" if ok else f"  <- {err}"))

    def go(p, path):
        p.goto(ui + "/" + path)
        p.wait_for_load_state("networkidle")

    def sign_in(p, email, password=PASSWORD, wait=None):
        go(p, "signin.html")
        p.fill("#email", email)
        p.fill("#password", password)
        p.click("#signin-form button[type=submit]")
        if wait:
            p.wait_for_url(re.compile(wait))
            p.wait_for_load_state("networkidle")

    def mail(to, kind):
        m = [x for x in fa.outbox if x["to"] == to and x["type"] == kind]
        assert m, f"no {kind} link in the outbox"
        return m[-1]["link"]

    def call(p, method, path):
        return p.evaluate("([m, u]) => authToken().then(t => fetch(API_BASE + u, {method: m, headers: "
                          "{Authorization: 'Bearer ' + t}})).then(async r => [r.status, await r.json()])", [method, path])

    def s1(p):
        go(p, "signin.html")
        expect(p.locator("#account-links")).to_be_visible()
        expect(p.locator("#demo-note")).to_be_hidden()
        go(p, "signup.html")
        note = p.locator("#privacy-note").inner_text()
        for words in ("email address", "access status", "14", "deleted", "ask your Rolesmith admin", "Why"):
            assert words in note, words
    step("Sign-in shows 'Create an account' and 'Forgot password'; sign-up shows the privacy notice", "new", s1)

    def s2(p):
        p.fill("#email", NEWBIE)
        p.fill("#password", PASSWORD)
        p.fill("#password2", PASSWORD + "x")
        p.click("#signup-form button[type=submit]")
        expect(p.locator("#account-msg")).to_contain_text("not the same")
        p.fill("#password2", PASSWORD)
        p.click("#signup-form button[type=submit]")
        expect(p.locator("#account-ok")).to_contain_text("Check your email")
        sign_in(p, NEWBIE)
        expect(p.locator("#signin-msg")).to_contain_text("Confirm your email first")
    step("Sign-up sends a confirmation link (fake outbox); unconfirmed sign-in is refused", "new", s2)

    def s3(p):
        p.goto(mail(NEWBIE, "signup").replace("&type", "&type"))
        p.wait_for_url(re.compile(r"auth-confirmed\.html"))
        expect(p.locator("#confirmed-text")).to_contain_text("confirmed")
        assert "access_token" not in p.url, "token left in the address bar"
    step("The confirmation link lands on auth-confirmed.html; the token is removed from the URL", "new", s3)

    seen = []

    def s4(p):
        p.on("request", lambda r: seen.append(r.url) if r.url.startswith(api) else None)
        sign_in(p, NEWBIE, wait=r"pending\.html")
        expect(p.locator("#pending-text")).to_have_text(
            "Your account is waiting for access. Contact your admin to use Rolesmith.")
        assert p.locator("main a, nav, aside, #who *, header a").count() == 0, "menus or links on the waiting page"
        paths = {re.sub(r"^https?://[^/]+", "", u).split("?")[0] for u in seen}
        assert paths <= {"/auth/config", "/auth/me"}, paths
        go(p, "hm.html")
        p.wait_for_url(re.compile(r"pending\.html"))
        go(p, "employee.html")
        p.wait_for_url(re.compile(r"pending\.html"))
    step("Pending: one waiting page, no data, menus or links; role pages send it back there", "new", s4)

    def s5(p):
        for m, path in (("GET", "/roles"), ("GET", "/requisitions"), ("GET", "/roles/data-engineer/tasks"),
                        ("GET", "/users/me"), ("GET", "/admin/users"), ("GET", "/personas")):
            status, body = call(p, m, path)
            assert status == 403 and body["detail"]["code"] == "access_pending" and "data" not in body, (path, status)
    step("A pending user calling the API directly gets 403 access_pending and no data", "new", s5)

    def s6(p):
        sign_in(p, "maya@example.com", wait=r"hm\.html")
        status, _ = call(p, "GET", "/admin/users")
        assert status == 403
        go(p, "admin.html")
        p.wait_for_url(re.compile(r"hm\.html"))
    step("Maya (hiring manager) cannot open the admin page or list accounts (403)", "hm", s6)

    def s7(p):
        sign_in(p, "admin@example.com", wait=r"admin\.html")
        row = p.locator("#pending-body tr", has=p.locator("[data-act=approve]"))
        expect(row).to_have_count(1)
        row.locator("select[data-role-for]").select_option("employee")
        row.locator("[data-act=approve]").click()
        expect(p.locator("#api-error, #done-msg")).to_contain_text("needs their sample person")
        row.locator("select[data-person-for]").select_option("p7")
        row.locator("[data-act=approve]").click()
        expect(p.locator("#done-msg")).to_have_text("Approved.")
        expect(p.locator("#users-body tr", has_text="approved")).to_have_count(5)
    step("Admin approves the newcomer as an employee (a person is required)", "admin", s7)

    def s8(p):
        go(p, "pending.html")
        p.wait_for_url(re.compile(r"employee\.html"))
        lst = p.evaluate("CACHE.list")
        assert lst and {x["status"] for x in lst} <= {"Posted", "Posted internally"}, "employee sees non-posted roles"
        status, _ = call(p, "GET", f"/requisitions/{lst[0]['req_id']}/history")
        assert status == 403
    step("Approved: the newcomer reaches the employee feed with posted roles only", "new", s8)

    def s9(p):
        row = p.locator("#users-body tr", has=p.locator("select[data-person-for] option[value=p7]:checked"))
        row = row.filter(has=p.locator("[data-act=revoke]")).last
        row.locator("[data-act=revoke]").click()
        expect(p.locator("#done-msg")).to_have_text("Access revoked.")
    step("Admin revokes the newcomer", "admin", s9)

    def s10(p):
        go(p, "employee.html")
        p.wait_for_url(re.compile(r"pending\.html"))
        status, body = call(p, "GET", "/requisitions")
        assert status == 403 and body["detail"]["code"] == "access_revoked"
    step("Revoked: the waiting page again; the API says access_revoked", "new", s10)

    def s11(p):
        p.once("dialog", lambda d: d.accept())
        row = p.locator("#users-body tr", has_text="revoked")
        row.locator("[data-act=delete]").click()
        expect(p.locator("#done-msg")).to_have_text("Account deleted.")
        expect(p.locator("#users-body tr", has_text="revoked")).to_have_count(0)
    step("Admin deletes the newcomer completely", "admin", s11)

    def s12(p):
        go(p, "forgot.html")
        p.fill("#email", "ana@example.com")
        p.click("#forgot-form button[type=submit]")
        expect(p.locator("#account-ok")).to_contain_text("If an account exists")
        p.goto(mail("ana@example.com", "recovery"))
        p.wait_for_url(re.compile(r"reset-password\.html"))
        assert "access_token" not in p.url, "token left in the address bar"
        new = PASSWORD + "-new"
        p.fill("#password", new)
        p.fill("#password2", new)
        p.click("#reset-form button[type=submit]")
        expect(p.locator("#account-ok")).to_contain_text("Password saved")
        sign_in(p, "ana@example.com")                        # the old password no longer works
        expect(p.locator("#signin-msg")).to_contain_text("not recognised")
        sign_in(p, "ana@example.com", new, wait=r"hr\.html")
        fa.users["ana@example.com"]["password"] = PASSWORD   # back for part 2
    step("Forgot password: the reset link (fake outbox, no e-mail sent) sets a new password", "hr", s12)

    for p in ctxs.values():
        p.context.close()
    results.append({"page_errors": [EMAIL.sub("<email>", e) for e in errors]})
    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=("sqlite", "supabase"), default="sqlite")
    ap.add_argument("--ui", default="http://localhost:3000")
    ap.add_argument("--api-port", type=int, default=8000)
    ap.add_argument("--fake-port", type=int, default=9999)
    import egress_guard
    allow_egress = egress_guard.take_flag()
    a = ap.parse_args()
    if a.backend == "supabase" and not allow_egress:
        raise SystemExit(f"STOP: --backend supabase resets app_state_auth and runs the API on Supabase. "
                         f"{egress_guard.WHY}")
    import fake_supabase_auth
    import ui_e2e
    from playwright.sync_api import sync_playwright
    SHOTS.mkdir(parents=True, exist_ok=True)
    for f in list(SHOTS.glob("*.png")) + list(ui_e2e.SHOTS.glob("*.png")):
        f.unlink()
    srv, fa = fake_supabase_auth.start(a.fake_port)
    fake_url = f"http://localhost:{a.fake_port}"
    tmp = Path(tempfile.mkdtemp(prefix="auth_e2e_"))
    env = store_env(a.backend, tmp)
    setup_store(env, fake_url)
    env.update(AUTH_MODE="supabase", SUPABASE_URL=fake_url, SUPABASE_ANON_KEY=fake_supabase_auth.ANON,
               CORS_ORIGINS=a.ui)
    api = f"http://localhost:{a.api_port}"
    log = open(tmp / "api.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(a.api_port)], cwd=ROOT,
                            env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        wait_up(api)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            part1 = access_story(browser, a.ui, api, fa)
            browser.close()
        print("-- part 2: the 3-browser demo story with the demo accounts")
        part2 = ui_e2e.run(a.ui, api, PASSWORD)
        print("-- part 3: hard-case UI part (scripts/hard_cases.py) as maya@example.com")
        import hard_cases
        import yaml
        part3 = hard_cases.run_ui(yaml.safe_load(hard_cases.CASES.read_text(encoding="utf-8")), a.ui, api,
                                  ("maya@example.com", PASSWORD))
        hard = hard_cases.summary(part3)
        print("hard cases UI:", hard)
    finally:
        proc.terminate()
        proc.wait(timeout=30)
        log.close()
        srv.shutdown()
    leaks = len(EMAIL.findall((tmp / "api.log").read_text(encoding="utf-8")))
    out = {"backend": a.backend, "access": part1, "demo_story": part2, "hard_cases_ui": hard,
           "hard_cases_ui_page_errors": len(part3[-1]["errors"]), "emails_in_api_log": leaks}
    text = json.dumps(out, indent=1, ensure_ascii=False)
    assert not EMAIL.search(text.replace("@example.com", "")), "an e-mail address in the results"
    (RESULTS / f"ui_auth_e2e_results_{a.backend}.json").write_text(text + "\n", encoding="utf-8")
    steps = [r for r in part1 + part2 if "step" in r]
    errs = part1[-1]["page_errors"] + part2[-1]["page_errors"]
    print(f"{sum(r['ok'] for r in steps)} of {len(steps)} steps passed; page errors: {len(errs)}; "
          f"e-mail addresses in the API log: {leaks}")
    return 0 if all(r["ok"] for r in steps) and not errs and not leaks else 1


if __name__ == "__main__":
    sys.exit(main())
