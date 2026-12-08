"""Browser end-to-end check of the UI v2 demo story (docs/demo_runbook.md section 2, API v1.3.0), in three browser
windows: hiring manager (Maya), HR (Ana) and employee (Amara). Follows Priyanka's internal flow (ui/TEST-CASES.md
I1-I30) on the real Data Engineer page. Applications, mail and the opt-in switch live in each browser (her sample
layer, decision D2), so those steps run in one window, as in the demo.

Needs the API and the UI running (docker compose up -d) and a freshly reset demo store
(docker compose exec api python scripts/reset_demo.py). Free and local; no paid calls.

  python scripts/ui_e2e.py [--ui http://localhost:3000] [--api http://localhost:8000]
  python scripts/ui_e2e.py --accounts    # AUTH_MODE=supabase: the same story with the example.com demo accounts
                                         # (scripts/create_demo_accounts.py; password from DEMO_ACCOUNT_PASSWORD,
                                         # never printed). scripts/ui_auth_e2e.py runs it against a fake Auth server.

Writes one screenshot per step to reports/integration/ui_e2e/ (local only, gitignored: the role pages show real
task wordings) and the per-step result to reports/integration/ui_e2e_results.json (committed; no text from postings).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "reports/integration/ui_e2e"
RESULTS = ROOT / "reports/integration/ui_e2e_results.json"
ROLE = "data-engineer"
DEMO_GROUPS = ["4.A.3.b.2.f", "4.A.2.b.2.f", "4.A.3.b.6.h"]     # same as scripts/check_sample_evidence.py
EMPTY_GROUP = "4.A.3.b.6.h"                                     # no linked skill: the API's sentence instead
DEMO_CORE = {"SK4235227b51": "Python", "SKdb1dfd45b1": "SQL"}   # "Also common"; the HM marks them Core
CANDIDATES = ["Marcus Owens", "Amara Okafor", "Sofia Ramos"]    # her candidate rule, this order
PERCENT = re.compile(r"\d\s?%")
USERS = {"hm": ("maya@northbeam.io", "hm.html"), "hr": ("ana@northbeam.io", "hr.html"),
         "amara": ("amara.okafor@northbeam.io", "employee.html"), "hannah": ("hannah.brooks@northbeam.io", "employee.html")}
ACCOUNTS = {"hm": "maya@example.com", "hr": "ana@example.com", "amara": "amara@example.com",   # demo accounts
            "hannah": "hannah@example.com"}


class Story:
    def __init__(self, browser, ui, api, password=None):
        self.ui, self.api, self.results, self.n, self.errors = ui, api, [], 0, []
        self.password = password                   # None: persona sign-in (password "demo"); else demo accounts
        self.w = {}
        for k in ("hm", "hr", "emp"):                  # three windows: separate cookies and browser storage
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            ctx.add_init_script(f"localStorage.setItem('rs_api', {json.dumps(api)})")
            p = ctx.new_page()
            p.on("pageerror", lambda e, k=k: self.errors.append(f"{k}: {e}"))
            self.w[k] = p
        self.rid = None

    def step(self, name, window, fn):
        self.n += 1
        shot = SHOTS / f"{self.n:02d}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:60]}.png"
        try:
            fn(self.w[window])
            ok, err = True, None
        except Exception as e:   # report the step, keep going
            ok, err = False, f"{type(e).__name__}: {(str(e) or repr(e)).splitlines()[0][:300]}"
        try:
            self.w[window].screenshot(path=str(shot), full_page=True)
        except Exception:
            pass
        self.results.append({"step": self.n, "window": window, "name": name, "ok": ok, "error": err,
                             "screenshot": shot.name})
        print(("PASS " if ok else "FAIL ") + f"{self.n:02d} [{window}] {name}" + ("" if ok else f"  <- {err}"))

    # helpers
    def go(self, p, path):
        p.goto(self.ui + "/" + path)
        p.wait_for_load_state("networkidle")

    def sign_in(self, p, who, password=None):
        email, home = USERS[who]
        if self.password:
            email = ACCOUNTS[who]
        right = password is None
        password = password or self.password or "demo"
        self.go(p, "signin.html")
        p.fill("#email", email)
        p.fill("#password", password)
        p.click("#signin-form button[type=submit]")
        if right:
            p.wait_for_url(re.compile(re.escape(home)))
            p.wait_for_load_state("networkidle")

    def sign_out(self, p):
        p.click("#avatar")
        p.click("#signout")
        p.wait_for_url(re.compile(r"signin\.html"))

    def status(self, p):
        return p.evaluate("(id) => api('GET', '/requisitions/' + id).then(r => r.data.status)", self.rid)

    def api_status_code(self, p, path):
        return p.evaluate("(u) => api('GET', u).then(() => 200).catch(e => e.status)", path)

    def no_percent(self, p):
        text = p.locator("main").inner_text()
        assert not PERCENT.search(text), f"percentage on screen: {PERCENT.search(text).group(0)!r}"

    def saved(self, p, action):
        """Run an action on step 1 and wait for the items save (PUT /items) or details save (PATCH)."""
        with p.expect_response(lambda r: r.request.method in ("PUT", "PATCH") and "/requisitions/" in r.url):
            action()
        p.wait_for_load_state("networkidle")

    def role_page(self):
        req = urllib.request.Request(f"{self.api}/roles/{ROLE}/tasks?seniority=all")
        if self.password:                      # AUTH_MODE=supabase: market endpoints need an approved sign-in too
            req.add_header("Authorization", "Bearer " + self.w["hm"].evaluate("authToken()"))
        with urllib.request.urlopen(req) as r:
            d = json.load(r)["data"]
        return [g["iwa_id"] for g in d["groups"]
                if g["common"] is True or (g["common"] == "Pending" and g["share"] >= d["common_share"])]


def run(ui, api, password=None):
    SHOTS.mkdir(parents=True, exist_ok=True)
    for f in SHOTS.glob("*.png"):
        f.unlink()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        s = Story(browser, ui, api, password)

        def s1(p):                                                          # sign-in, scope check (I1)
            s.sign_in(p, "hm", password="wrong")
            expect(p.locator("#signin-msg")).to_contain_text("not recognised")
            s.sign_in(p, "hm")
            p.fill("#new-title", "Pastry Chef")
            p.click("#new-role button[type=submit]")
            expect(p.locator("#pick .pick-head")).to_contain_text("isn't covered yet")
            assert p.locator("[data-any-role]").count() == 13 and p.locator("[data-candidate-role]").count() == 0
            expect(p).to_have_url(re.compile(r"hm\.html"))
        s.step("Maya signs in (a wrong password is refused); 'Pastry Chef' is not covered, no draft", "hm", s1)

        def s2(p):                                                          # create via the picker (I1, I2)
            p.fill("#new-title", "Data Engineer")
            p.click("#new-role button[type=submit]")
            p.wait_for_selector("#pick:not([hidden]) [data-candidate-role]")
            assert "None of these" in p.locator("#pick").inner_text()
            p.click(f"[data-candidate-role][data-role='{ROLE}']")
            p.wait_for_url(re.compile(r"hm-requirements\.html\?id="))
            p.wait_for_selector("input[data-group]")
            s.rid = p.url.split("id=")[1]
            shown = p.locator("input[data-group]").evaluate_all("els => els.map(e => e.dataset.group)")
            assert shown == s.role_page(), "task groups re-sorted or cut"
            assert s.status(p) == "Draft"
        s.step("Create 'Data Engineer', pick the role family; 6 task groups in the API's order", "hm", s2)

        def s3(p):                                                          # four sections with reasons
            for g in DEMO_GROUPS:
                s.saved(p, lambda g=g: p.check(f"input[data-group='{g}']"))
            for sec in ("needed_for_tasks", "common_for_role", "company_standard", "added_by_user"):
                assert p.locator(f"#sec-{sec} h2").count() == 1, sec
            items = p.locator("#board .req-item")
            assert items.count() > 0
            for i in range(items.count()):
                assert items.nth(i).locator(".reason").inner_text().strip(), "a skill without its reason"
            assert p.locator(f"#sec-needed_for_tasks .empty-note[data-empty='{EMPTY_GROUP}']").count() == 1
            s.no_percent(p)
        s.step("Tick 3 task groups: four sections, a reason under every skill, the empty-group sentence", "hm", s3)

        def s4(p):                                                          # Core/Optional, experience, kept
            for sk in DEMO_CORE:
                sel = p.locator(f"select[data-tag='skill:{sk}']")
                assert sel.input_value() == "Optional", "common skills start Optional"
                s.saved(p, lambda sel=sel: sel.select_option("Core"))
            s.saved(p, lambda: p.select_option("#experience", "3–5 years"))
            p.reload()
            p.wait_for_selector("#sec-needed_for_tasks .req-item")
            for sk in DEMO_CORE:
                assert p.locator(f"select[data-tag='skill:{sk}']").input_value() == "Core"
            assert p.locator("#experience").input_value() == "3–5 years"
            assert p.locator("input[data-group]:checked").count() == len(DEMO_GROUPS)
        s.step("Mark Python and SQL Core, pick experience; all kept after a reload (API)", "hm", s4)

        def s5(p):                                                          # Look inside (I3, I4)
            s.go(p, f"hm-evidence.html?id={s.rid}")
            tabs = p.locator(".cand-tabs button").all_inner_texts()
            assert tabs == CANDIDATES, tabs
            text = p.locator("main").inner_text()
            assert "Hannah" not in text, "an opted-out person is named"
            assert "6 of 23" in text and "core requirements recognised inside" in text
            assert p.locator("details.gap-list").count() == 1 and p.locator("details.gap-list[open]").count() == 0
            s.no_percent(p)
        s.step("Look inside: Marcus, Amara, Sofia named; Hannah never; '6 of 23 core'; gaps collapsed", "hm", s5)

        def s6(p):                                                          # route, send, recall (I5-I8)
            s.go(p, f"hm-send.html?id={s.rid}")
            expect(p.locator("#send-actions")).to_contain_text("Still needed")
            s.go(p, f"hm-evidence.html?id={s.rid}")
            p.click("[data-route='Internal']")
            p.wait_for_url(re.compile(r"hm-send\.html"))
            p.wait_for_selector("#send")
            p.click("#send")
            p.wait_for_selector("#recall")
            assert s.status(p) == "With HR"
            p.click("#recall")
            p.wait_for_selector("#send")
            assert s.status(p) == "Draft"
            p.click("#send")
            p.wait_for_selector("#recall")
            assert s.status(p) == "With HR"
        s.step("Send blocked before a route; Post internally; Send; Recall; Send again", "hm", s6)

        def s7(p):                                                          # employee cannot see drafts
            s.sign_in(p, "amara")
            assert p.evaluate("JSON.parse(localStorage.rs_user).personId") == "p1"
            ids = [r["req_id"] for r in p.evaluate("CACHE.list")]
            assert s.rid not in ids and ids, "the employee sees a role that is With HR"
            assert s.api_status_code(p, f"/requisitions/{s.rid}") == 404
        s.step("Amara (employee window) signs in; the role With HR is not visible to her", "emp", s7)

        def s8(p):                                                          # request changes (I9-I12)
            s.sign_in(p, "hr")
            s.go(p, f"hr-review.html?id={s.rid}")
            p.click("#changes")
            expect(p.locator("#decide-msg")).to_contain_text("note")
            p.fill("#hr-note", "Please add the cloud tasks.")
            with p.expect_response(lambda r: "/transitions" in r.url):
                p.click("#changes")
            p.wait_for_load_state("networkidle")
            assert s.status(p) == "Changes requested"
        s.step("Ana: Request changes needs a note; with the note the role is 'Changes requested'", "hr", s8)

        def s9(p):                                                          # HM sees the note (I13-I15)
            s.go(p, "hm.html")
            assert "Changes requested" in p.locator("main").inner_text()
            s.go(p, f"hm-requirements.html?id={s.rid}")
            expect(p.locator("#lock-msg")).to_contain_text("Please add the cloud tasks.")
            s.go(p, f"hm-send.html?id={s.rid}")
            expect(p.locator("#send")).to_have_text("Send again")
            p.click("#send")
            p.wait_for_selector("#recall")
            assert s.status(p) == "With HR"
        s.step("Maya sees 'Changes requested' and HR's note; Send again", "hm", s9)

        def s10(p):                                                         # approve with offer, post (I16-I20)
            s.go(p, f"hr-review.html?id={s.rid}")
            p.fill("#o-loc", "")
            p.click("#approve")
            expect(p.locator("#decide-msg")).to_contain_text("location")
            p.fill("#o-loc", "Boston, MA")
            p.fill("#o-min", "$110,000")
            p.click("#approve")
            expect(p.locator("#decide-msg")).to_contain_text("both salary")
            p.fill("#o-max", "$140,000")
            with p.expect_response(lambda r: "/transitions" in r.url):
                p.click("#approve")
            p.wait_for_load_state("networkidle")
            assert s.status(p) == "Approved"
            offer = p.evaluate("(id) => api('GET', '/requisitions/' + id).then(r => r.data.details.offer)", s.rid)
            assert (offer["loc"], offer["min"], offer["max"]) == ("Boston, MA", 110000, 140000), offer
            s.go(p, f"hr-send.html?id={s.rid}")
            p.click("#post-inside")
            p.wait_for_selector("#filled")
            assert s.status(p) == "Posted internally"
        s.step("Ana: Approve needs a location and both salaries; approved with the offer; Post internally", "hr", s10)

        def s11(p):                                                         # employee sees it (I23)
            s.go(p, "employee.html?view=openings")
            assert s.rid in [r["req_id"] for r in p.evaluate("CACHE.list")]
            assert {r["status"] for r in p.evaluate("CACHE.list")} <= {"Posted internally", "Posted"}
            text = p.locator("main").inner_text()
            assert "Data Engineer" in text and "Employees only" in text
            for path in (f"/requisitions/{s.rid}/history", f"/candidates?req={s.rid}",
                         f"/recognition/summary?req={s.rid}"):
                assert s.api_status_code(p, path) == 403, path
        s.step("Amara sees the opening ('Employees only'); history, candidates, recognition are closed (403)", "emp", s11)

        def s12(p):                                                         # apply, same browser (I24-I27)
            s.sign_out(p)
            s.sign_in(p, "amara")
            s.go(p, f"employee.html?view=openings&role={s.rid}")
            p.click(f"[data-apply='{s.rid}']")
            expect(p.locator("main")).to_contain_text("Applied")
            assert p.locator(f"[data-apply='{s.rid}']").count() == 0
            s.sign_out(p)
            s.sign_in(p, "hm")
            s.go(p, "messages.html")
            assert "Amara" in p.locator("main").inner_text(), "no application mail from Amara"
            s.go(p, f"hm-evidence.html?id={s.rid}")
            p.click("[data-cand='p1']")
            expect(p.locator(".cc-who")).to_contain_text("Applied")
            s.go(p, f"hm-send.html?id={s.rid}")
            expect(p.locator("main")).to_contain_text("1 employee has applied")
        s.step("Same browser (sample layer): Amara applies; Maya gets the mail, sees 'Applied' and '1 employee'", "hm", s12)

        def s13(p):                                                         # opt-in, same browser (P20-P24)
            s.sign_out(p)
            s.sign_in(p, "amara")
            s.go(p, "employee.html?view=profile")
            sw = p.locator("[data-act='optin']")
            assert sw.get_attribute("aria-checked") == "true"
            sw.click()
            expect(p.locator("[data-act='optin']")).to_have_attribute("aria-checked", "false")
            s.sign_out(p)
            s.sign_in(p, "hm")
            s.go(p, f"hm-evidence.html?id={s.rid}")
            tabs = p.locator(".cand-tabs button").all_inner_texts()
            assert "Amara Okafor" not in tabs and tabs == ["Marcus Owens", "Sofia Ramos"], tabs
            expect(p.locator("main")).to_contain_text("more would fit but are not open to internal moves")
            s.sign_out(p)
            s.sign_in(p, "amara")
            s.go(p, "employee.html?view=profile")
            p.click("[data-act='optin']")
            expect(p.locator("[data-act='optin']")).to_have_attribute("aria-checked", "true")
            s.sign_out(p)
            s.sign_in(p, "hm")
        s.step("Same browser (her opt-in, D2): Amara switches off; Maya sees 2 names and 'more would fit'; back on", "hm", s13)

        def s14(p):                                                         # filled (I28)
            s.go(p, f"hr-send.html?id={s.rid}")
            p.click("#filled")
            p.wait_for_load_state("networkidle")
            p.wait_for_timeout(500)
            assert s.status(p) == "Filled internally"
            h = p.evaluate("(id) => api('GET', '/requisitions/' + id + '/history').then(r => r.data.map(x => x.to))", s.rid)
            assert h == ["With HR", "Draft", "With HR", "Changes requested", "With HR", "Approved", "Posted internally",
                         "Filled internally"], h
        s.step("Ana marks it filled; the full status history is in the API", "hr", s14)

        def s15(p):                                                         # role gone for the employee (I29)
            p.reload()
            p.wait_for_load_state("networkidle")
            assert s.rid not in [r["req_id"] for r in p.evaluate("CACHE.list")]
        s.step("Amara's openings no longer list the filled role", "emp", s15)

        def s16(p):                                                         # access between sides (G1, G3, G7)
            s.go(p, "hm.html")
            p.wait_for_url(re.compile(r"employee\.html"))
            s.sign_out(p)
            s.go(p, "employee.html")
            p.wait_for_url(re.compile(r"signin\.html"))
            s.sign_in(p, "amara")
        s.step("Access: Amara opening My roles goes to her feed; signed out, the employee page goes to sign-in", "emp", s16)

        s.results.append({"page_errors": s.errors})
        browser.close()
    return s.results


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    import egress_guard
    allow_egress = egress_guard.take_flag()
    ap = argparse.ArgumentParser()
    ap.add_argument("--ui", default="http://localhost:3000")
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--accounts", action="store_true", help="sign in with the demo accounts (AUTH_MODE=supabase)")
    a = ap.parse_args()
    egress_guard.check_api(a.api, allow_egress, "UI e2e")
    pw = None
    if a.accounts:
        import os
        sys.path.insert(0, str(ROOT / "src"))
        import env_file
        env_file.load("DEMO_ACCOUNT_PASSWORD", only=("DEMO_ACCOUNT_PASSWORD",))
        pw = os.environ["DEMO_ACCOUNT_PASSWORD"]
    res = run(a.ui, a.api, pw)
    RESULTS.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    steps = [r for r in res if "step" in r]
    print(f"{sum(r['ok'] for r in steps)} of {len(steps)} steps passed; page errors: {len(res[-1]['page_errors'])}")
    sys.exit(0 if all(r["ok"] for r in steps) and not res[-1]["page_errors"] else 1)
