"""Browser end-to-end check of the demo story through the UI (docs/demo_runbook.md click path, API v1.2.0).

Needs the API and the UI running (docker compose up -d) and a freshly reset demo store
(docker compose exec api python scripts/reset_demo.py). Free and local; no paid calls.

  python scripts/ui_e2e.py [--ui http://localhost:3000] [--api http://localhost:8000]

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
EMPTY = ("No skill stands out for this task group specifically. "
         "The skills under “Also common for this role” cover it.")
# click path (docs/demo_runbook.md): 1-based positions on the role page, API order
TICK = {"systems-network-admin": [1, 3, 4], "paralegal-legal-assistant": [1, 2], "data-scientist": [1, 3]}
EMPTY_PREVIEW = 2   # sysadmin group 2: no linked skill; ticked alone once, then unticked
PERCENT = re.compile(r"\d\s?%")


class Story:
    def __init__(self, page, ui, api):
        self.p, self.ui, self.api, self.results, self.n = page, ui, api, [], 0

    def step(self, name, fn):
        self.n += 1
        shot = SHOTS / f"{self.n:02d}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:60]}.png"
        try:
            fn()
            ok, err = True, None
        except Exception as e:   # report the step, keep going
            ok, err = False, f"{type(e).__name__}: {str(e).splitlines()[0][:300]}"
        try:
            self.p.screenshot(path=str(shot), full_page=True)
        except Exception:
            pass
        self.results.append({"step": self.n, "name": name, "ok": ok, "error": err, "screenshot": shot.name})
        print(("PASS " if ok else "FAIL ") + f"{self.n:02d} {name}" + ("" if ok else f"  <- {err}"))

    # helpers
    def go(self, path):
        self.p.goto(self.ui + "/" + path)
        self.p.wait_for_load_state("networkidle")

    def sign_in(self, display_name):
        self.go("signin.html")
        self.p.get_by_role("button", name=re.compile(re.escape(display_name))).click()
        self.p.wait_for_url(re.compile(r"/(hm|hr|ta|admin)\.html"))
        self.p.wait_for_load_state("networkidle")

    def no_percent(self):
        text = self.p.locator("main").inner_text()
        assert not PERCENT.search(text), f"percentage on screen: {PERCENT.search(text).group(0)!r}"

    def role_page(self, role_id):
        with urllib.request.urlopen(f"{self.api}/roles/{role_id}/tasks?seniority=all") as r:
            d = json.load(r)["data"]
        return [g for g in d["groups"]
                if g["common"] is True or (g["common"] == "Pending" and g["share"] >= d["common_share"])]

    def tick(self, iwa_id, on=True):
        box = self.p.locator(f'input[data-group="{iwa_id}"]')
        with self.p.expect_response(lambda r: "/items" in r.url and r.request.method == "PUT"):
            box.check() if on else box.uncheck()
        self.p.wait_for_load_state("networkidle")

    def search(self, title):
        self.go("hm.html")
        self.p.wait_for_load_state("networkidle")
        self.p.fill("#new-title", title)
        self.p.click("#new-role button[type=submit]")
        self.p.wait_for_selector("#pick:not([hidden]) .pick-role")
        self.no_percent()

    def create(self, title, role_id):
        """API 1.2.0 picker: the title search shows the candidates and "None of these"; the HM clicks the role."""
        self.search(title)
        assert "None of these" in self.p.locator("#pick-none").inner_text(), "no 'None of these' choice"
        assert 1 <= self.p.locator("[data-candidate-role]").count() <= 3
        self.p.click(f"[data-candidate-role][data-role='{role_id}']")
        self.p.wait_for_url(re.compile(r"hm-requirements\.html\?id="))
        self.p.wait_for_load_state("networkidle")
        self.p.wait_for_selector("input[data-group]")
        return self.p.url.split("id=")[1]

    def check_sections(self, groups):
        """Display rules on step 1: groups in API order, reasons under every skill, no percentages."""
        shown = self.p.locator("input[data-group]").evaluate_all("els => els.map(e => e.dataset.group)")
        assert shown == [g["iwa_id"] for g in groups], "task groups re-sorted or cut"
        items = self.p.locator("#board .req-item")
        for i in range(items.count()):
            assert items.nth(i).locator(".reason").inner_text().strip(), "a skill without its reason"
        self.no_percent()


def run(ui, api):
    SHOTS.mkdir(parents=True, exist_ok=True)
    for f in SHOTS.glob("*.png"):
        f.unlink()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        s = Story(page, ui, api)
        st = {}

        # --- A. systems / network admin, the main story (HM) ---
        def a1():
            s.sign_in("Hiring Manager (sample)")
            expect(page).to_have_url(re.compile(r"hm\.html"))
            s.search("Pastry Chef")                                    # API 1.2.0: not covered -> sentence + all roles
            expect(page.locator("#pick .pick-head")).to_contain_text("isn't covered yet")
            assert page.locator("[data-any-role]").count() == 13 and page.locator("[data-candidate-role]").count() == 0
            expect(page).to_have_url(re.compile(r"hm\.html"))         # no draft made
        s.step("HM signs in (persona picker); a title not covered shows the API sentence and all 13 roles", a1)

        def a2():
            st["sys"] = s.create("Senior Systems Administrator", "systems-network-admin")
            st["groups"] = s.role_page("systems-network-admin")
            expect(page.locator("#match")).to_contain_text("systems / network admin")
            assert page.locator("input[data-group]").count() == len(st["groups"]) == 9
            cs = page.locator("#sec-company_standard .req-item")
            assert cs.count() == 5 and page.locator("#sec-company_standard [data-remove]").count() == 0
            s.check_sections(st["groups"])
        s.step("HM searches the title, picks the role family from the candidates; role page lists all 9 displayed task groups in API order", a2)

        def a3():
            g2 = st["groups"][EMPTY_PREVIEW - 1]["iwa_id"]
            s.tick(g2)
            note = page.locator(f'#sec-needed_for_tasks .empty-note[data-empty="{g2}"]')
            expect(note).to_contain_text(EMPTY)
            assert page.locator("#sec-needed_for_tasks .req-item").count() == 0
            assert not re.search(r"\b0 skills?\b", page.locator("#sec-needed_for_tasks").inner_text())
            s.no_percent()
        s.step("Empty-state preview: tick only group 2, the API sentence replaces the skill list", a3)

        def a4():
            s.tick(st["groups"][EMPTY_PREVIEW - 1]["iwa_id"], on=False)
            for i in TICK["systems-network-admin"]:
                s.tick(st["groups"][i - 1]["iwa_id"])
            needed = page.locator("#sec-needed_for_tasks .req-name").all_inner_texts()
            assert page.locator("#sec-needed_for_tasks .empty-note").count() == 0, "a ticked group is empty"
            for k in ("network design", "VPN", "LAN", "VMware"):
                assert any(x.startswith(k) for x in needed), k
            common = page.locator("#sec-common_for_role .req-name").all_inner_texts()
            assert any(x.startswith("collaboration") for x in common) and any(x.startswith("firewalls") for x in common)
            assert page.locator("#sec-needed_for_tasks .reason").first.inner_text().startswith("Linked to your task group")
            s.check_sections(st["groups"])
        s.step("Tick groups 1, 3, 4: four sections with reasons (needed, common, company standard)", a4)

        def a5():
            page.fill("#skill-q", "ansible")
            page.click("#skill-search button")
            page.locator('[data-add][data-name="Ansible"]').wait_for()
            with page.expect_response(lambda r: "/items" in r.url and r.request.method == "PUT"):
                page.click('[data-add][data-name="Ansible"]')
            page.wait_for_load_state("networkidle")
            expect(page.locator("#sec-added_by_user")).to_contain_text("Ansible")
            expect(page.locator("#sec-added_by_user .reason")).to_have_text("Added by you.")
            fw = page.locator('#sec-common_for_role [data-remove]').last
            with page.expect_response(lambda r: "/items" in r.url and r.request.method == "PUT"):
                fw.click()
            page.wait_for_load_state("networkidle")
            assert page.locator("#sec-company_standard [data-remove]").count() == 0
        s.step("Add Ansible (Added by you), drop one skill; company standard cannot be removed", a5)

        def a6():
            page.click("#next")
            page.wait_for_url(re.compile(r"hm-evidence"))
            page.wait_for_load_state("networkidle")
            expect(page.locator(".sample-line")).to_contain_text("sample data")
            page.click('[data-tab="people"]')
            expect(page.locator(".cand").first).to_be_visible()
            labels = page.locator(".cand-name").all_inner_texts()
            assert all(re.fullmatch(r"Candidate [A-Z]", x) for x in labels), labels   # no names before consent
            assert labels[0] == "Candidate A", labels   # after a reset, labels start at A (runbook section 1.3)
            st["cand"] = labels[0]                                                    # the API's first candidate
            with page.expect_response(lambda r: "/intro-requests" in r.url and r.request.method == "POST"):
                page.click(f'[data-intro="{st["cand"]}"]')
            page.wait_for_load_state("networkidle")
            expect(page.locator(f'.cand[data-cand="{st["cand"]}"] .status')).to_contain_text("Intro requested")
        s.step("Step 2: recognition and candidates (sample label, no names); intro request for the first candidate", a6)

        def a7():
            s.go(f"hm-route.html?id={st['sys']}")
            page.click('[data-route="Both"]')
            page.click("#next")
            page.wait_for_url(re.compile(r"hm-send"))
            page.wait_for_load_state("networkidle")
            s.no_percent()
            with page.expect_response(lambda r: "/transitions" in r.url):
                page.click("#send")
            page.wait_for_load_state("networkidle")
            expect(page.locator("#state")).to_contain_text("Sent to HR")
        s.step("Steps 3-4: hiring route, then Send to HR", a7)

        def a8():
            s.sign_in("HR Partner (sample)")
            expect(page).to_have_url(re.compile(r"hr\.html"))
            s.go(f"hr-review.html?id={st['sys']}")
            s.no_percent()
            page.fill("#hr-note", "Please confirm the network skills.")
            with page.expect_response(lambda r: "/transitions" in r.url):
                page.click("#changes")
            page.wait_for_load_state("networkidle")
            expect(page.locator("#state")).to_contain_text("Please confirm the network skills.")
        s.step("HR reviews and sends it back with a note", a8)

        def a9():
            s.sign_in("Hiring Manager (sample)")
            expect(page.locator("#roles-body")).to_contain_text("Changes requested")
            s.go(f"hm-send.html?id={st['sys']}")
            expect(page.locator("#state")).to_contain_text("Please confirm the network skills.")
            with page.expect_response(lambda r: "/transitions" in r.url):
                page.click("#send")
            page.wait_for_load_state("networkidle")
            expect(page.locator("#state")).to_contain_text("Sent to HR")
        s.step("HM sees the note (Changes requested) and sends again", a9)

        def a10():
            s.sign_in("HR Partner (sample)")
            s.go(f"hr-review.html?id={st['sys']}")
            page.click('[data-tab="people"]')
            expect(page.locator(".sample-line")).to_be_visible()
            page.click('[data-tab="asked"]')
            page.fill("#o-loc", "Boston, MA")
            with page.expect_response(lambda r: "/transitions" in r.url):
                page.click("#approve")
            page.wait_for_load_state("networkidle")
            s.go(f"hr-send.html?id={st['sys']}")
            with page.expect_response(lambda r: "/transitions" in r.url):
                page.click("#send-out")
            page.wait_for_load_state("networkidle")
            expect(page.locator("#body")).to_contain_text("Sent to talent acquisition")
        s.step("HR approves, then sends it to TA", a10)

        def a11():
            s.sign_in("Talent Acquisition (sample)")
            expect(page).to_have_url(re.compile(r"ta\.html"))
            expect(page.locator("#posting")).to_contain_text("Senior Systems Administrator")
            s.go(f"ta.html?id={st['sys']}")
            hist = page.locator("#posting .sum-list").last.inner_text()
            assert "Approved → Sent to TA" in hist and "HR Partner" not in hist and "Please confirm" not in hist, hist
        s.step("TA sees the role and the short status history (no names, no notes)", a11)

        def a12():
            s.sign_in("Demo Admin (sample)")
            expect(page).to_have_url(re.compile(r"admin\.html"))
            expect(page.locator("main")).to_contain_text("simulates the employee")
            with page.expect_response(lambda r: "/respond" in r.url):
                page.locator('[data-decision="consent"]').first.click()
            expect(page.locator("#done-msg")).to_contain_text("simulated")
        s.step("Demo Admin consents for the employee (screen says simulated)", a12)

        def a13():
            s.sign_in("Hiring Manager (sample)")
            s.go(f"hm-evidence.html?id={st['sys']}&tab=people")
            a = page.locator(f'.cand[data-cand="{st["cand"]}"]')
            expect(a.locator(".cand-name")).to_contain_text("(sample)")
            expect(a.locator(".status")).to_contain_text("Agreed to talk")
            assert page.locator(".cand-name").filter(has_text="(sample)").count() == 1
        s.step("HM sees that candidate's name (sample), the others stay labelled", a13)

        def a14():
            s.sign_in("Talent Acquisition (sample)")
            with page.expect_response(lambda r: "/transitions" in r.url):
                page.click(f'[data-post="{st["sys"]}"]')
            page.wait_for_load_state("networkidle")
            expect(page.locator("#posting")).to_contain_text("Posted")
        s.step("TA marks it Posted", a14)

        def a15():
            s.sign_in("HR Partner (sample)")
            s.go("hr-engage.html?id=S-REQ-1")
            expect(page.locator("main")).to_contain_text("Sample data")
        s.step("Optional: engagement panel (sample data label)", a15)

        # --- B and C: the other two demo roles ---
        for key, title, role_id in (("B", "Litigation Paralegal", "paralegal-legal-assistant"),
                                    ("C", "Data Scientist", "data-scientist")):
            def other(title=title, role_id=role_id):
                s.sign_in("Hiring Manager (sample)")
                s.create(title, role_id)
                groups = s.role_page(role_id)
                for i in TICK[role_id]:
                    s.tick(groups[i - 1]["iwa_id"])
                assert page.locator("#sec-needed_for_tasks .req-item").count() > 0
                assert page.locator("#sec-needed_for_tasks .empty-note").count() == 0, "a ticked group is empty"
                s.check_sections(groups)
            s.step(f"{key}. {role_id}: tick groups {TICK[role_id]}, all have linked skills", other)

        s.results.append({"page_errors": errors})
        browser.close()
    return s.results


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    import egress_guard
    allow_egress = egress_guard.take_flag()
    ap = argparse.ArgumentParser()
    ap.add_argument("--ui", default="http://localhost:3000")
    ap.add_argument("--api", default="http://localhost:8000")
    a = ap.parse_args()
    egress_guard.check_api(a.api, allow_egress, "UI e2e")
    res = run(a.ui, a.api)
    RESULTS.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    steps = [r for r in res if "step" in r]
    print(f"{sum(r['ok'] for r in steps)} of {len(steps)} steps passed; page errors: {len(res[-1]['page_errors'])}")
    sys.exit(0 if all(r["ok"] for r in steps) and not res[-1]["page_errors"] else 1)
