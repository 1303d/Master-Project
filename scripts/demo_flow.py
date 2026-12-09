"""The Workhuman demo story, end to end through the API (in-process TestClient). Free, local, sample data only.

  python scripts/demo_flow.py     # fresh seed in a temp file -> docs/api/demo_transcript.json (examples for the guide)
  python scripts/demo_flow.py --url http://localhost:8000   # the same story over HTTP against a running API (for
      example the Docker demo) right after a reset; compares with the committed transcript, writes nothing

Used by tests/test_demo_flow.py (run twice on fresh seeds; same normalised transcript both times) and as the source of
the examples in docs/frontend_api_guide.md. UUIDs and times are normalised to <uuid> and <time> in the transcript.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
PERSONAS = {"hm": "u-hm", "hr": "u-hr", "ta": "u-ta", "admin": "u-admin"}
# ticked task groups per demo role: 0-based positions on the role page (API order); all have linked skills (v1.1.2)
TICK = {"systems-network-admin": [0, 2, 3], "paralegal-legal-assistant": [0, 1], "data-scientist": [0, 2]}
EMPTY_PREVIEW = 1          # sysadmin group 2: no linked skill; shown once, never ticked


def redact(x):
    """Task wordings are model-written from posting text: never committed (repo privacy rule)."""
    if isinstance(x, dict):
        return {k: ("<task wording>" if k == "wording" else redact(v)) for k, v in x.items()}
    if isinstance(x, list):
        return [redact(v) for v in x]
    return x


def normalise(x):
    return redact(json.loads(TIME.sub("<time>", UUID.sub("<uuid>", json.dumps(x)))))


class Flow:
    def __init__(self, base_url=None):
        if base_url:                                     # a running API; one cookie jar per persona
            import httpx
            self.c = {k: httpx.Client(base_url=base_url, timeout=60) for k in [*PERSONAS, "anon"]}
        else:
            from fastapi.testclient import TestClient
            from app.main import app
            self.c = {k: TestClient(app) for k in [*PERSONAS, "anon"]}
        self.steps = []

    def call(self, step, persona, method, path, params=None, body=None, expect=200):
        res = self.c[persona].request(method, path, params=params, json=body)
        assert res.status_code == expect, (step, res.status_code, res.text)
        j = res.json()
        self.steps.append({"step": step, "persona": persona, "method": method, "path": path, "params": params,
                           "body": body, "status": res.status_code, "response": j})
        return j


def run(base_url=None) -> list[dict]:
    """The demo story. APP_STATE_DB (or the API at base_url) must hold a freshly seeded store."""
    f = Flow(base_url)
    # 1. HM picks a persona
    f.call("1a list personas (no session needed)", "hm", "GET", "/personas")
    for k, uid in PERSONAS.items():
        f.call(f"1b sign in as {k}", k, "POST", "/session", body={"user_id": uid})
    f.call("1c who am I", "hm", "GET", "/users/me")
    f.call("1d company standard list (any persona reads it; only admin changes it)", "hm", "GET", "/org/standards")
    # 2. role page: task groups and skills in their sections
    f.call("2a roles", "hm", "GET", "/roles")
    # v1.2.0: the HM types the job title and picks a role family from the top 3 (the UI never auto-picks);
    # a title below the scope cut-off gets covered = false and the full role list
    f.call("2a-match title search: top 3 to pick from", "hm", "POST", "/roles/match",
           body={"title": "Senior Systems Administrator"})
    f.call("2a-not-covered title search: not covered, choose from the full list", "hm", "POST", "/roles/match",
           body={"title": "Pastry Chef"})
    tasks = f.call("2b role page: task groups", "hm", "GET", "/roles/systems-network-admin/tasks",
                   params={"seniority": "all"})["data"]["groups"]
    # v1.1.2 click path: tick only task groups with linked skills (TICK, positions on the role page in the API's
    # order); group 2 of the sysadmin page has none: it stays unticked and is previewed once (empty-state sentence)
    iwa_ids = [tasks[i]["iwa_id"] for i in TICK["systems-network-admin"]]
    f.call("2c-empty preview an unticked task group with no linked skill (empty-state sentence)", "hm", "POST",
           "/requirements/suggest", body={"role_id": "systems-network-admin", "seniority": "all",
                                          "iwa_ids": [tasks[EMPTY_PREVIEW]["iwa_id"]]})
    sec = f.call("2c skills in sections for the chosen task groups", "hm", "POST", "/requirements/suggest",
                 body={"role_id": "systems-network-admin", "seniority": "all", "iwa_ids": iwa_ids})["data"]
    # the other two demo roles (their ticked groups: see TICK)
    for k, other in (("2d", "paralegal-legal-assistant"), ("2e", "data-scientist")):
        g = f.call(f"{k} role page: {other}", "hm", "GET", f"/roles/{other}/tasks",
                   params={"seniority": "all"})["data"]["groups"]
        f.call(f"{k} skills in sections: {other}", "hm", "POST", "/requirements/suggest",
               body={"role_id": other, "seniority": "all", "iwa_ids": [g[i]["iwa_id"] for i in TICK[other]]})
    # 3. create the draft and save its items
    q = f.call("3a create draft", "hm", "POST", "/requisitions",
               body={"title": "Senior Systems Administrator", "role_id": "systems-network-admin", "seniority": "all"}, expect=201)["data"]
    rid = q["req_id"]
    names = {t["iwa_id"]: t["iwa"] for t in tasks}
    items = [{"kind": "task", "ref_id": t, "source": "posting_data", "user_note": "common task group for the role"}
             for t in iwa_ids]
    items += [{"kind": "skill", "ref_id": s["skill_id"], "source": "posting_data",
               "user_note": f"linked to: {names.get(s['iwa_id'], s['iwa_id'])}"} for s in sec["needed_for_tasks"][:4]]
    items += [{"kind": "skill", "ref_id": s["skill_id"], "source": "posting_data", "user_note": "common for the role"}
              for s in sec["common_for_role"][:2]]
    q = f.call("3b save items", "hm", "PUT", f"/requisitions/{rid}/items",
               body={"row_version": q["row_version"], "items": items})["data"]
    # 4. HM edits the items: drop one skill, add one of their own
    found = f.call("4a search a skill to add", "hm", "GET", "/skills", params={"q": "ansible", "limit": 3})["data"]
    have = {i["ref_id"] for i in items}
    add = next(s["skill_id"] for s in found if s["skill_id"] not in have)
    items2 = items[:-1] + [{"kind": "skill", "ref_id": add, "source": "added_by_user", "user_note": "team uses it"}]
    q = f.call("4b edit items", "hm", "PUT", f"/requisitions/{rid}/items",
               body={"row_version": q["row_version"], "items": items2})["data"]
    # 5. submit; HR sends it back with a note; HM resubmits; HR approves and sends to TA
    q = f.call("5a submit to HR", "hm", "POST", f"/requisitions/{rid}/transitions",
               body={"to": "With HR", "row_version": q["row_version"]})["data"]
    f.call("5b HR opens it", "hr", "GET", f"/requisitions/{rid}")
    q = f.call("5c HR sends it back with a note", "hr", "POST", f"/requisitions/{rid}/transitions",
               body={"to": "Draft", "row_version": q["row_version"], "note": "Please confirm the network skills."})["data"]
    q = f.call("5d HM resubmits", "hm", "POST", f"/requisitions/{rid}/transitions",
               body={"to": "With HR", "row_version": q["row_version"]})["data"]
    q = f.call("5e HR approves", "hr", "POST", f"/requisitions/{rid}/transitions",
               body={"to": "Approved", "row_version": q["row_version"]})["data"]
    q = f.call("5f HR sends it to TA", "hr", "POST", f"/requisitions/{rid}/transitions",
               body={"to": "Sent to TA", "row_version": q["row_version"]})["data"]
    f.call("5g HR sees the full history", "hr", "GET", f"/requisitions/{rid}/history")
    # 6. TA sees the status history
    f.call("6a TA list", "ta", "GET", "/requisitions")
    f.call("6b TA status history", "ta", "GET", f"/requisitions/{rid}/history")
    # 7. HM views internal candidates
    f.call("7a recognition summary (sample)", "hm", "GET", "/recognition/summary", params={"req": rid})
    f.call("7b internal candidates (sample)", "hm", "GET", "/candidates", params={"req": rid})
    # 8. intro request; simulated employee consent; name shown
    intro = f.call("8a HM sends an intro request", "hm", "POST", "/intro-requests",
                   body={"req_id": rid, "candidate_label": "Candidate A"}, expect=201)["data"]
    f.call("8b simulated employee: pending requests", "admin", "GET", "/intro-requests/pending")
    f.call("8c simulated employee consents", "admin", "POST", f"/intro-requests/{intro['intro_id']}/respond",
           body={"decision": "consent"})
    f.call("8d HM sees the name on the candidate", "hm", "GET", "/candidates", params={"req": rid})
    f.call("8e HM sees the intro request with the name", "hm", "GET", "/intro-requests", params={"req": rid})
    # error shapes (examples for the guide)
    f.call("E0 not signed in", "anon", "GET", "/requisitions", expect=401)
    f.call("E1 unknown or not visible requisition", "hm", "GET", "/requisitions/does-not-exist", expect=404)
    f.call("E2 TA asks for candidates", "ta", "GET", "/candidates", params={"req": rid}, expect=403)
    f.call("E3 move not allowed", "hm", "POST", f"/requisitions/{rid}/transitions",
           body={"to": "Approved", "row_version": 1}, expect=409)
    f.call("E3b move for another persona", "hm", "POST", f"/requisitions/{rid}/transitions",
           body={"to": "Posted", "row_version": 1}, expect=403)
    f.call("E4 validation error", "hm", "POST", "/requisitions", body={"title": "", "role_id": "systems-network-admin"},
           expect=422)
    f.call("E5 business validation", "hm", "POST", "/requisitions", body={"title": "X", "role_id": "nope"}, expect=422)
    f.call("E6 engagement for the seeded Posted requisition (sample)", "hm", "GET", "/engagement",
           params={"req": "S-REQ-1"})
    return f.steps


def fresh_run(folder: Path) -> list[dict]:
    """Seed a new store in folder, run the story against it, restore APP_STATE_DB."""
    import seed_sample_app
    p = folder / "app_state.sqlite"
    old = os.environ.get("APP_STATE_DB")
    os.environ["APP_STATE_DB"] = str(p)
    try:
        assert seed_sample_app.seed(p)["seeded"]
        return normalise(run())
    finally:
        if old is None:
            os.environ.pop("APP_STATE_DB", None)
        else:
            os.environ["APP_STATE_DB"] = old


def numeric_fields(steps) -> dict:
    """Every numeric field per endpoint (for the guide's 'do not display' list)."""
    out = {}

    def walk(x, path, acc):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(v, f"{path}.{k}" if path else k, acc)
        elif isinstance(x, list):
            for v in x:
                walk(v, f"{path}[]", acc)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            acc.add(path)

    for s in steps:
        acc = out.setdefault(f"{s['method']} {s['path']}", set())
        walk(s["response"], "", acc)
    return {k: sorted(v) for k, v in out.items() if v}


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    import egress_guard
    allow_egress = egress_guard.take_flag()
    if len(sys.argv) == 3 and sys.argv[1] == "--url":
        egress_guard.check_api(sys.argv[2], allow_egress, "demo flow")
        live = normalise(run(sys.argv[2]))
        saved = json.loads((ROOT / "docs/api/demo_transcript.json").read_text(encoding="utf-8"))
        same = live == saved
        print(len(live), "calls; equal to docs/api/demo_transcript.json:", same)
        if not same:
            diff = [a["step"] for a, b in zip(live, saved) if a != b]
            print("first differing steps:", diff[:5])
        sys.exit(0 if same else 1)
    egress_guard.check_local(allow_egress, "demo flow (in-process API)")
    with tempfile.TemporaryDirectory() as d:
        steps = fresh_run(Path(d))
    out = ROOT / "docs/api/demo_transcript.json"
    out.write_text(json.dumps(steps, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(out, len(steps), "calls")
    print(json.dumps(numeric_fields(steps), indent=1))
