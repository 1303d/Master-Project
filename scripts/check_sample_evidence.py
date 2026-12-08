"""Checks the synthetic recognition data of the UI (ui/js/evidence-data.js, re-keyed by ui/js/evidence-keymap.js)
against the real Data Engineer page of the API. Priyanka's README section 6.8 checks, as a script (docs/ui_v2_plan.md
part C). Free and local: reads the serving DB in-process (no server, no network, no LLM).

The demo requisition ticks the 3 task groups of her story (DEMO_GROUPS: pipelines, data models = the built-in task
gap, pipeline health), all displayed on the data-engineer page (seniority "all"); its Core requirements are
the API's default tags (the ticked task groups and the "Needed for your tasks" skills) plus DEMO_CORE: Python and SQL
are "Also common for this role" (Optional by default), and the demo HM marks them Core (her Core / Optional tag).

Checks:
  1. every id in PEOPLE[].ev is a displayed task group, a skill on the page, or a catalogue skill ("Added by you");
  2. opted-in people: ev[id][1] equals the number of messages in CAND_MSGS[person][id], and ev[id][0] is the highest
     message level; opted-out people have ev but no messages;
  3. at least one Core requirement has no evidence (the built-in gaps);
  4. at least 3 people pass the candidate rule (opted in, >= MIN_CORE_FOR_CANDIDATE core, >= 1 task and >= 1 skill);
  5. at least one opted-out person is counted.
Run:  python scripts/check_sample_evidence.py      (exit 1 if a check fails; needs playwright's chromium)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
ROLE = "data-engineer"
DEMO_GROUPS = ["4.A.3.b.2.f", "4.A.2.b.2.f", "4.A.3.b.6.h"]   # ticked by the demo HM (ui_e2e.py)
DEMO_CORE = {"SK4235227b51", "SKdb1dfd45b1"}      # Python, SQL: marked Core by the HM in the demo (ui_e2e.py)
LEVELS = {"With support": 1, "Independently": 2, "Basic": 1, "Intermediate": 2, "Advanced": 3}


def load_ui_data() -> dict:
    """PEOPLE, CAND_MSGS and MIN_CORE_FOR_CANDIDATE after the key map, read by running the UI's own files."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        try:
            p = b.new_page()
            p.set_content("<html><body></body></html>")
            for f in ("evidence-data.js", "evidence-keymap.js"):
                p.add_script_tag(path=str(ROOT / "ui/js" / f))
            return p.evaluate("() => ({people: PEOPLE, msgs: CAND_MSGS, minCore: MIN_CORE_FOR_CANDIDATE})")
        finally:
            b.close()


def load_page() -> dict:
    """The real page: displayed groups, the four sections for all of them ticked, and a catalogue lookup."""
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    d = c.get(f"/roles/{ROLE}/tasks", params={"seniority": "all"}).json()["data"]
    groups = [g["iwa_id"] for g in d["groups"]
              if g["common"] is True or (g["common"] == "Pending" and g["share"] >= d["common_share"])]
    missing = [g for g in DEMO_GROUPS if g not in groups]
    if missing:
        raise SystemExit(f"demo task groups not displayed on the page: {missing}")
    s = c.post("/requirements/suggest", json={"role_id": ROLE, "seniority": "all", "iwa_ids": DEMO_GROUPS}).json()["data"]
    return {"groups": DEMO_GROUPS, "needed": {x["skill_id"] for x in s["needed_for_tasks"]},
            "on_page": {x["skill_id"] for k in ("needed_for_tasks", "common_for_role", "company_standard")
                        for x in s[k]},
            "known": lambda sid: c.get(f"/skills/{sid}/why").status_code == 200}


def check(ui: dict, page: dict) -> list[str]:
    fails = []
    people, msgs = ui["people"], ui["msgs"]
    core = set(page["groups"]) | page["needed"] | DEMO_CORE
    tasks = set(page["groups"])
    for p in people:                                                           # 1 and 2
        for rid, (level, moments) in p["ev"].items():
            if rid not in tasks and rid not in page["on_page"] and not page["known"](rid):
                fails.append(f"{p['id']}: {rid} is not a displayed group, a page skill or a catalogue skill")
            m = msgs.get(p["id"], {}).get(rid, [])
            if not p["optIn"]:
                if m:
                    fails.append(f"{p['id']} is opted out but has messages for {rid}")
                continue
            if len(m) != moments:
                fails.append(f"{p['id']} {rid}: {moments} moments but {len(m)} messages")
            if m and max(LEVELS[x["level"]] for x in m) != LEVELS[level]:
                fails.append(f"{p['id']} {rid}: level {level} is not the highest message level")
        for rid in msgs.get(p["id"], {}):
            if rid not in p["ev"]:
                fails.append(f"{p['id']}: messages for {rid} but no ev entry")
    shown = {rid for p in people for rid in p["ev"]}
    gaps = sorted(core - shown)                                                # 3
    if not gaps:
        fails.append("no Core requirement without evidence (no built-in gap)")
    cands = []                                                                 # 4
    for p in people:
        c = [rid for rid in p["ev"] if rid in core]
        t = sum(rid in tasks for rid in c)
        if p["optIn"] and len(c) >= ui["minCore"] and t >= 1 and len(c) - t >= 1:
            cands.append((p["id"], len(c), sum(p["ev"][r][1] for r in c)))
    cands.sort(key=lambda x: (-x[1], -x[2]))
    if len(cands) < 3:
        fails.append(f"only {len(cands)} candidates pass the rule (need 3)")
    if not any(not p["optIn"] for p in people):                               # 5
        fails.append("no opted-out person")
    print(f"core requirements: {len(core)} ({len(tasks)} task groups, {len(page['needed'])} needed skills, {len(DEMO_CORE)} marked Core by the HM)")
    print(f"built-in gaps (core, no evidence): {len(gaps)}; task groups: {[g for g in gaps if g in tasks]}")
    print("candidates (person, core shown, moments): " + ", ".join(f"{a} {b} {c}" for a, b, c in cands))
    print("opted out: " + ", ".join(p["id"] for p in people if not p["optIn"]))
    return fails


def main() -> int:
    fails = check(load_ui_data(), load_page())
    for f in fails:
        print("FAIL", f)
    print("all checks pass" if not fails else f"{len(fails)} check(s) failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    import egress_guard
    allow_egress = egress_guard.take_flag()
    egress_guard.check_local(allow_egress, "sample-evidence check (in-process API)")
    sys.exit(main())
