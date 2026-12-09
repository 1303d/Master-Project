"""Hard-case E2E suite runner (cases and pass rules: tests/e2e/hard_cases.yaml). Free; no paid calls.

One command, any deployment:
  python scripts/hard_cases.py --api http://localhost:8000 --ui http://localhost:3000
Options:
  --skip-ui                  API only
  --load-users 20 --load-seconds 300   load test (0 users = skip)
  --reuse-connections        load test like browsers: one keep-alive connection pool per simulated user (its
                             personas keep their own cookies but share the connections); default: new connections
  --restart-cmd "docker compose restart api"   session check across an API restart (skipped without it)

The UI part needs `pip install playwright` + `playwright install chromium`. Every run creates drafts: reset the demo
store afterwards (docker compose exec api python scripts/reset_demo.py).
Output: reports/integration/hard_cases_results.json (no API text is stored, only IDs, statuses and timings);
UI screenshots in reports/integration/hard_cases_ui/ (local only, gitignored).
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path

import requests
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import access_code  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "tests/e2e/hard_cases.yaml"
OUT = ROOT / "reports/integration/hard_cases_results.json"
SHOTS = ROOT / "reports/integration/hard_cases_ui"
TIMEOUT = 30
ID_IN_PATH = re.compile(r"/[0-9a-f-]{36}|/S-REQ-\d+|/systems-network-admin|/[a-z-]+(?=/tasks)")


def p95(xs):
    xs = sorted(xs)
    return round(xs[max(0, int(round(0.95 * len(xs))) - 1)], 1) if xs else None


def text_of(case):
    t = case.get("text", case.get("title"))
    return t["repeat"] * t["times"] if isinstance(t, dict) else t


SERVER_MS = re.compile(r"app;dur=([0-9.]+)")
SERVER_LOG: list = []      # (endpoint, server ms) from the Server-Timing header: separates server time from network


class Api:
    """requests.Session per persona; records (endpoint, ms, status) for every call."""
    def __init__(self, base, log, adapter=None):
        self.base, self.log, self.s = base.rstrip("/"), log, requests.Session()
        if adapter is not None:                                # shared keep-alive pool (--reuse-connections)
            self.s.mount("https://", adapter)
            self.s.mount("http://", adapter)
        self.s.headers.update(access_code.headers())          # hosted demo only (env API_ACCESS_CODE)

    def call(self, method, path, key=None, **kw):
        t = time.perf_counter()
        try:
            r = self.s.request(method, self.base + path, timeout=TIMEOUT, **kw)
            status = r.status_code
        except requests.RequestException:
            r, status = None, "error"
        route = ID_IN_PATH.sub("/{id}", path.split("?")[0])
        self.log.append((key or f"{method} {route}", (time.perf_counter() - t) * 1000, status))
        m = SERVER_MS.search(r.headers.get("Server-Timing", "")) if r is not None else None
        if m:                                                 # the API's own time (header Server-Timing)
            SERVER_LOG.append((key or f"{method} {route}", float(m.group(1))))
        return r

    def sign_in(self, user_id):
        self.call("POST", "/session", json={"user_id": user_id})
        return self


# ---------------------------------------------------------------- API cases
def run_api(cases, base, log):
    a = Api(base, log)
    out = []

    def roles(title):
        r = a.call("POST", "/roles/match", json={"title": title})
        return r, (r.json().get("data") if r is not None and r.status_code == 200 else None)

    for c in cases["in_scope"]:
        r, d = roles(c["title"])
        top = [x["role_id"] for x in d or []]
        out.append({"id": c["id"], "category": "in_scope", "status": r.status_code if r is not None else "error",
                    "top3": top, "top1_ok": bool(top) and top[0] in c["expected"],
                    "ok": any(x in c["expected"] for x in top[:3])})
    for c in cases["ambiguous"]:
        r, d = roles(c["title"])
        d = d or []
        out.append({"id": c["id"], "category": "ambiguous", "status": r.status_code if r is not None else "error",
                    "top3": [x["role_id"] for x in d], "top1_score": d[0]["score"] if d else None,
                    "ok": len(d) >= 2 and d[0]["score"] < 0.80})
    for c in cases["out_of_scope"]:
        r, d = roles(c["title"])
        j = r.json() if r is not None and r.status_code == 200 else {}
        not_covered = d == [] or j.get("covered") is False or (isinstance(d, dict) and d.get("covered") is False)
        out.append({"id": c["id"], "category": "out_of_scope", "status": r.status_code if r is not None else "error",
                    "top3": [x["role_id"] for x in d] if isinstance(d, list) else d,
                    "top1_score": d[0]["score"] if isinstance(d, list) and d else None, "ok": bool(not_covered)})
    hm = Api(base, log).sign_in("u-hm")
    n_before = len((hm.call("GET", "/requisitions").json() or {}).get("data", []))
    for c in cases["messy"]:
        t, ep = text_of(c), c["endpoint"]
        if ep == "title":
            r = a.call("POST", "/roles/match", json={"title": t})
        elif ep == "task":
            r = a.call("POST", "/tasks/match", json={"text": t, "role_id": "systems-network-admin"})
        else:
            r = a.call("GET", "/skills", params={"q": t})
        st = r.status_code if r is not None else "error"
        ok = st in c["status"]
        notes = []
        d = r.json().get("data") if r is not None and st == 200 else None
        if ok and c.get("expected_any_top3"):
            top = [x["role_id"] for x in d or []][:3]
            ok = any(x in c["expected_any_top3"] for x in top)
            notes.append(f"top3={top}")
        if ok and c.get("only_role_objects"):
            ok = isinstance(d, list) and all(set(x) == {"role_id", "role_group", "score", "n_postings"} for x in d)
        if c.get("store_intact"):
            intact = a.call("GET", "/roles").status_code == 200 and \
                len(hm.call("GET", "/requisitions").json()["data"]) == n_before
            ok = ok and intact
            notes.append(f"store_intact={intact}")
        out.append({"id": c["id"], "category": "messy", "endpoint": ep, "status": st, "chars": len(t),
                    "ok": ok and st != "error" and not (isinstance(st, int) and st >= 500), "notes": notes})
    for c in cases["duty"]:
        r = a.call("POST", "/tasks/match", json={"text": c["text"], "role_id": c["role_id"], "limit": 3})
        top = [x["iwa_id"] for x in (r.json()["data"] if r is not None and r.status_code == 200 else [])]
        out.append({"id": c["id"], "category": "duty", "status": r.status_code if r is not None else "error",
                    "top3": top, "top1_ok": bool(top) and top[0] in c["expected"],
                    "ok": any(x in c["expected"] for x in top[:3])})
    return out


# ---------------------------------------------------------------- UI cases
NOT_COVERED = re.compile(r"not covered|isn.t covered", re.I)   # "not covered" message (the API 1.2.0 sentence)


def run_ui(cases, ui, api):
    from playwright.sync_api import sync_playwright
    SHOTS.mkdir(parents=True, exist_ok=True)
    for f in SHOTS.glob("*.png"):
        f.unlink()
    roles = {r["role_id"]: r["role_group"] for r in requests.get(api + "/roles", timeout=TIMEOUT, headers=access_code.headers()).json()["data"]}
    out = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        ctx.add_init_script(f"localStorage.setItem('rs_api', {json.dumps(api)});" + access_code.init_script())
        p = ctx.new_page()
        access_code.open_link(p, ui)                        # ACCESS_VIA_LINK=1: enter as a visitor does
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(ui + "/signin.html")                        # UI v2: her sign-in form (Maya = API persona u-hm)
        p.fill("#email", "maya@northbeam.io")
        p.fill("#password", "demo")
        p.click("#signin-form button[type=submit]")
        p.wait_for_url(re.compile(r"hm\.html"))

        def create(case_id, title, pick=()):
            """UI 1.2.0: a title search shows a picker (never a draft by itself). pick = role_ids the case expects:
            when the picker offers one, click it (the HM's choice), then the draft's family is checked as before."""
            n_err = len(errors)
            ctx.clear_cookies(name="rate_id")              # each case = its own visitor for the per-browser rate
            p.goto(ui + "/hm.html")                         # limit (the per-IP ceiling still counts every case)
            p.wait_for_load_state("networkidle")
            p.fill("#new-title", title)
            p.click("#new-role button[type=submit]")
            try:
                p.wait_for_selector("#pick:not([hidden]), #new-msg:not(:empty), #api-error", timeout=15000)
            except Exception:
                pass
            choices = p.locator("[data-candidate-role]").count()
            msg = " ".join(p.locator("#new-msg, #api-error, #pick .pick-head").all_inner_texts()).strip()
            offered = [x for x in pick if p.locator(f"[data-candidate-role][data-role='{x}']").count()]
            if offered:
                p.click(f"[data-candidate-role][data-role='{offered[0]}']")
            try:
                p.wait_for_url(re.compile(r"hm-requirements\.html\?id="), timeout=8000)
                p.wait_for_selector("#match:not(:empty)", timeout=15000)
                made, family = True, p.locator("#match").inner_text()
            except Exception:
                made, family = False, None
            p.screenshot(path=str(SHOTS / f"{case_id}.png"), full_page=True)
            return {"draft_made": made, "family": family, "message": msg[:120], "choices": choices,
                    "page_errors": len(errors) - n_err}

        for c in cases["in_scope"]:
            r = create(c["id"], c["title"], c["expected"])
            ok = r["draft_made"] and any(f"Role family: {roles[e]}." in (r["family"] or "") for e in c["expected"])
            out.append({"id": c["id"], "category": "in_scope", **r, "ok": ok and not r["page_errors"]})
        for c in cases["ambiguous"]:
            r = create(c["id"], c["title"])
            out.append({"id": c["id"], "category": "ambiguous", **r,
                        "ok": not r["draft_made"] and r["choices"] >= 2 and not r["page_errors"]})
        for c in cases["out_of_scope"]:
            r = create(c["id"], c["title"])
            out.append({"id": c["id"], "category": "out_of_scope", **r,
                        "ok": not r["draft_made"] and NOT_COVERED.search(r["message"]) is not None
                        and not r["page_errors"]})
        for c in cases["messy"]:
            if c["endpoint"] != "title":
                continue
            r = create(c["id"], text_of(c))
            out.append({"id": c["id"], "category": "messy", **r,
                        "ok": not r["page_errors"] and (r["draft_made"] or bool(r["message"]))})
        out.append({"category": "page_errors", "errors": errors[:20]})
        b.close()
    return out


# ---------------------------------------------------------------- load
def story(base, log, errs, adapter=None):
    """The demo story through the API, as one simulated user."""
    hm, hr, ta, ad = (Api(base, log, adapter).sign_in(u) for u in ("u-hm", "u-hr", "u-ta", "u-admin"))

    def ok(r, *codes):
        if r is None or r.status_code not in (codes or (200,)):
            errs.append(r.status_code if r is not None else "error")
            raise RuntimeError
        return r.json()

    ok(hm.call("GET", "/users/me"))
    ok(hm.call("GET", "/org/standards"))
    ok(hm.call("GET", "/roles"))
    m = ok(hm.call("POST", "/roles/match", json={"title": "Senior Systems Administrator"}))["data"]
    g = ok(hm.call("GET", f"/roles/{m[0]['role_id']}/tasks", params={"seniority": "all"}))["data"]["groups"]
    iw = [g[i]["iwa_id"] for i in (0, 2, 3)]
    sec = ok(hm.call("POST", "/requirements/suggest",
                     json={"role_id": m[0]["role_id"], "seniority": "all", "iwa_ids": iw}))["data"]
    q = ok(hm.call("POST", "/requisitions", json={"title": "Load test", "role_id": m[0]["role_id"]}), 201)["data"]
    rid = q["req_id"]
    items = [{"kind": "task", "ref_id": x, "source": "posting_data"} for x in iw]
    items += [{"kind": "skill", "ref_id": s["skill_id"], "source": "posting_data"}
              for s in {x["skill_id"]: x for x in sec["needed_for_tasks"][:4] + sec["common_for_role"][:2]}.values()]
    q = ok(hm.call("PUT", f"/requisitions/{rid}/items", json={"row_version": q["row_version"], "items": items}))["data"]
    ok(hm.call("GET", "/skills", params={"q": "ansible", "limit": 3}))
    rv = q["row_version"]

    def move(who, to, note=None):
        nonlocal rv
        body = {"to": to, "row_version": rv, **({"note": note} if note else {})}
        rv = ok(who.call("POST", f"/requisitions/{rid}/transitions", json=body))["data"]["row_version"]

    move(hm, "With HR")
    ok(hr.call("GET", f"/requisitions/{rid}"))
    move(hr, "Draft", "Please confirm the network skills.")
    move(hm, "With HR")
    move(hr, "Approved")
    move(hr, "Sent to TA")
    ok(hr.call("GET", f"/requisitions/{rid}/history"))
    ok(ta.call("GET", "/requisitions"))
    ok(ta.call("GET", f"/requisitions/{rid}/history"))
    ok(hm.call("GET", "/recognition/summary", params={"req": rid}))
    c = ok(hm.call("GET", "/candidates", params={"req": rid}))["data"]["candidates"]
    if c:
        i = ok(hm.call("POST", "/intro-requests", json={"req_id": rid, "candidate_label": c[0]["candidate_label"]}), 201)
        ok(ad.call("POST", f"/intro-requests/{i['data']['intro_id']}/respond", json={"decision": "consent"}))
        ok(hm.call("GET", "/candidates", params={"req": rid}))
    move(ta, "Posted")


def run_load(base, users, seconds, reuse=False):
    log, errs, runs = [], [], [0]
    SERVER_LOG.clear()
    stop = time.time() + seconds
    lock = threading.Lock()

    def user():
        adapter = requests.adapters.HTTPAdapter(pool_connections=1, pool_maxsize=6) if reuse else None
        while time.time() < stop:
            try:
                story(base, log, errs, adapter)
                with lock:
                    runs[0] += 1
            except Exception:
                pass

    th = [threading.Thread(target=user) for _ in range(users)]
    [t.start() for t in th]
    [t.join() for t in th]
    ms = [x[1] for x in log]
    bad = [x for x in log if x[2] == "error" or (isinstance(x[2], int) and x[2] >= 500)]
    by = defaultdict(list)
    for k, t, _ in log:
        by[k].append(t)
    return {"users": users, "seconds": seconds, "connection_reuse": reuse, "stories_completed": runs[0],
            "requests": len(log),
            "errors": len(errs), "error_rate": round(len(errs) / max(1, len(log)), 5),
            "server_errors_or_timeouts": len(bad), "error_statuses": sorted({str(e) for e in errs}),
            "p50_ms": round(statistics.median(ms), 1) if ms else None, "p95_ms": p95(ms),
            "p95_by_endpoint": {k: p95(v) for k, v in sorted(by.items())},
            "server_p95_ms": p95([x[1] for x in SERVER_LOG]),
            "server_p95_by_endpoint": {k: p95([x[1] for x in SERVER_LOG if x[0] == k]) for k in sorted(by)},
            "ok": not errs and (p95(ms) or 0) < 1000}


# ---------------------------------------------------------------- session across a restart
def run_session(base, restart_cmd):
    log = []
    a = Api(base, log).sign_in("u-hm")
    before = a.call("GET", "/users/me").status_code
    subprocess.run(restart_cmd, shell=True, check=True, cwd=ROOT, capture_output=True)
    for _ in range(60):
        try:
            if requests.get(base + "/roles", timeout=5, headers=access_code.headers()).status_code == 200:
                break
        except requests.RequestException:
            pass
        time.sleep(2)
    after = a.call("GET", "/users/me")
    return {"before": before, "after": after.status_code if after is not None else "error",
            "ok": before == 200 and after is not None and after.status_code == 200}


def summary(results):
    s = defaultdict(lambda: [0, 0])
    for r in results:
        if "ok" in r and r.get("category") not in (None, "page_errors"):
            s[r["category"]][0] += bool(r["ok"])
            s[r["category"]][1] += 1
    return {k: f"{a} / {n}" for k, (a, n) in s.items()}


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    import egress_guard
    allow_egress = egress_guard.take_flag()
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--ui", default="http://localhost:3000")
    ap.add_argument("--skip-ui", action="store_true")
    ap.add_argument("--load-users", type=int, default=0)
    ap.add_argument("--load-seconds", type=int, default=300)
    ap.add_argument("--restart-cmd", default=None)
    ap.add_argument("--reuse-connections", action="store_true")
    a = ap.parse_args()
    egress_guard.check_api(a.api, allow_egress, "hard cases (and load test)")
    ui_api = a.api
    # Python on Windows waits ~2 s per new connection to "localhost" (it tries IPv6 ::1 first; Docker listens on
    # 127.0.0.1 only). Browsers do not (measured 19 ms). So the Python client talks to 127.0.0.1; the UI keeps a.api.
    a.api = a.api.replace("://localhost", "://127.0.0.1")
    cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    log = []
    res = {"api_base": a.api, "ui_base": None if a.skip_ui else a.ui, "api": run_api(cases, a.api, log)}
    by = defaultdict(list)
    for k, t, _ in log:
        by[k].append(t)
    res["api_summary"] = summary(res["api"])
    res["latency_p95_ms"] = {k: p95(v) for k, v in sorted(by.items())}
    res["latency_p95_ms_all"] = p95([x[1] for x in log])
    print("API:", res["api_summary"], "| p95 ms:", res["latency_p95_ms"])
    if not a.skip_ui:
        res["ui"] = run_ui(cases, a.ui, ui_api)
        res["ui_summary"] = summary(res["ui"])
        print("UI:", res["ui_summary"], "| page errors:", res["ui"][-1]["errors"][:3])
    if a.load_users:
        res["load"] = run_load(a.api, a.load_users, a.load_seconds, a.reuse_connections)
        print("load:", {k: v for k, v in res["load"].items() if k != "p95_by_endpoint"})
    if a.restart_cmd:
        res["session_restart"] = run_session(a.api, a.restart_cmd)
        print("session across restart:", res["session_restart"])
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("written", OUT.relative_to(ROOT))
