"""AUTH_MODE=supabase (branch auth-approval): token check, access approval, admin rules, 14-day cleanup.
Tokens are signed here with a throwaway test key (app.auth._test_key), so no Supabase Auth user is made and no
e-mail is sent. Runs on both backends (DB_BACKEND). Free, local."""
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
pytestmark = pytest.mark.skipif(not (ROOT / "data/serving/serving_v1.sqlite").exists(), reason="serving DB not built")
URL = "https://test-project.supabase.co"
OPEN = {("GET", "/health"), ("GET", "/auth/me"), ("GET", "/auth/config")}
DOCS = {"/docs", "/openapi.json", "/docs/oauth2-redirect", "/redoc"}


def keypair():
    from cryptography.hazmat.primitives.asymmetric import ec
    k = ec.generate_private_key(ec.SECP256R1())
    return k, k.public_key()


def token(key, sub, email="someone@example.com", minutes=30, aud="authenticated"):
    import jwt
    t = int(time.time())
    return jwt.encode({"sub": sub, "email": email, "role": "authenticated", "aud": aud, "iss": f"{URL}/auth/v1",
                       "iat": t, "exp": t + minutes * 60}, key, algorithm="ES256")


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    import seed_sample_app
    from fastapi.testclient import TestClient
    from app import auth, state
    from app.main import app
    p = tmp_path_factory.mktemp("auth") / "app_state.sqlite"
    saved = {k: os.environ.get(k) for k in ("APP_STATE_DB", "AUTH_MODE", "SUPABASE_URL", "SUPABASE_ANON_KEY")}
    os.environ.update(APP_STATE_DB=str(p), AUTH_MODE="supabase", SUPABASE_URL=URL, SUPABASE_ANON_KEY="test-anon")
    assert seed_sample_app.seed(p)["seeded"]
    priv, pub = keypair()
    auth._test_key = pub
    ids = {k: str(uuid.uuid4()) for k in ("admin", "hm", "hr", "emp", "pending", "revoked", "newbie")}
    c = state.connect(p)
    for k, role, person in (("admin", "admin", None), ("hm", "hiring_manager", None), ("hr", "hr", None),
                            ("emp", "employee", "p1")):
        c.execute("insert into user_access (auth_user_id, status, role, person_id, created_at, approved_at) "
                  "values (?, 'approved', ?, ?, ?, ?)", (ids[k], role, person, auth.now(), auth.now()))
        auth.sync_internal_user(c, ids[k], role, "org-sample")
    c.execute("insert into user_access (auth_user_id, status, created_at) values (?, 'pending', ?)",
              (ids["pending"], auth.now()))
    c.execute("insert into user_access (auth_user_id, status, role, created_at) values (?, 'revoked', 'hr', ?)",
              (ids["revoked"], auth.now()))
    c.commit()
    c.close()

    def client(k=None, tok=None):
        cl = TestClient(app)
        t = tok or (token(priv, ids[k]) if k else None)
        if t:
            cl.headers["Authorization"] = "Bearer " + t
        return cl
    yield {"client": client, "ids": ids, "priv": priv, "app": app, "path": p}
    auth._test_key = None
    for k, v in saved.items():
        os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def all_routes(app):
    """(method, path) of every endpoint: the app's own routes and both routers (the app holds routers as entries)."""
    from app.admin import router as admin_router
    from app.write import router as write_router
    out = set()
    for r in list(app.routes) + list(write_router.routes) + list(admin_router.routes):
        path = getattr(r, "path", None)
        for m in getattr(r, "methods", None) or ():
            if path and m not in ("HEAD", "OPTIONS") and path not in DOCS:
                out.add((m, path))
    return sorted(out)


def hit(cl, m, path):
    url = path.replace("{role_id}", "data-engineer").replace("{skill_id}", "SK4235227b51") \
        .replace("{req_id}", "S-REQ-1").replace("{intro_id}", "x").replace("{auth_user_id}", "x")
    body = {"title": "data engineer", "text": "build pipelines", "role_id": "data-engineer", "row_version": 1}
    return cl.request(m, url, params={"q": "python", "req": "S-REQ-1"},
                      json=body if m in ("POST", "PUT", "PATCH") else None)


def test_every_endpoint_refuses_pending_revoked_and_no_token(env):
    routes = all_routes(env["app"])
    assert ("POST", "/roles/match") in routes and ("GET", "/roles/{role_id}/tasks") in routes   # market endpoints
    assert ("GET", "/admin/users") in routes and len(routes) >= 35
    pending, revoked, nobody = env["client"]("pending"), env["client"]("revoked"), env["client"]()
    checked = 0
    for m, path in routes:
        if (m, path) in OPEN:
            continue
        for cl, status, code in ((pending, 403, "access_pending"), (revoked, 403, "access_revoked"),
                                 (nobody, 401, "not_signed_in")):
            r = hit(cl, m, path)
            assert r.status_code == status and r.json()["detail"]["code"] == code, (m, path, r.status_code, r.text[:150])
            assert "data" not in r.json()                                # a pending user gets nothing
        checked += 1
    assert checked == len(routes) - len(OPEN)


def test_bad_tokens_are_refused(env):
    other, _ = keypair()
    for tok in (token(other, env["ids"]["hm"]), token(env["priv"], env["ids"]["hm"], minutes=-5),
                token(env["priv"], env["ids"]["hm"], aud="anon"), "not-a-token"):
        r = env["client"](tok=tok).get("/roles")
        assert r.status_code == 401 and r.json()["detail"]["code"] == "bad_token"


def test_open_paths_and_who_am_i(env):
    assert env["client"]().get("/health").json() == {"ok": True}
    cfg = env["client"]().get("/auth/config").json()
    assert cfg["mode"] == "supabase" and cfg["reset_url"].endswith("/reset-password.html")
    assert env["client"]().get("/auth/me").status_code == 401
    me = env["client"]("pending").get("/auth/me").json()
    assert me["status"] == "pending" and me["role"] is None and set(me) == {
        "mode", "auth_user_id", "email", "status", "role", "person_id"}               # no product data


def test_first_sign_in_creates_a_pending_row(env):
    new = env["client"]("newbie")
    assert new.get("/roles").json()["detail"]["code"] == "access_pending"   # any first call makes the row
    assert new.get("/auth/me").json()["status"] == "pending"


def test_persona_sign_in_is_off(env):
    nobody = env["client"]()
    assert env["client"]("hm").post("/session", json={"user_id": "u-hm"}).status_code == 403
    assert env["client"]("hm").get("/personas").status_code == 403
    assert nobody.post("/session", json={"user_id": "u-admin"}).status_code == 401   # the gate comes first


def test_approved_users_keep_their_role_rules(env):
    hm, hr, emp = env["client"]("hm"), env["client"]("hr"), env["client"]("emp")
    assert hm.post("/roles/match", json={"title": "data engineer"}).status_code == 200     # market data
    q = hm.post("/requisitions", json={"title": "Auth DE", "role_id": "data-engineer"})
    assert q.status_code == 201, q.text
    rid = q.json()["data"]["req_id"]
    assert hr.get(f"/requisitions/{rid}").status_code == 200
    assert emp.get(f"/requisitions/{rid}").status_code == 404                              # drafts hidden
    lst = emp.get("/requisitions").json()["data"]
    assert lst and {x["status"] for x in lst} <= {"Posted", "Posted internally"}           # posted roles only
    assert emp.get(f"/requisitions/{lst[0]['req_id']}/history").status_code == 403
    assert emp.get("/candidates", params={"req": lst[0]["req_id"]}).status_code == 403
    me = emp.get("/users/me").json()["data"]
    assert me["roles"] == ["employee"] and me["person_id"] == "p1"


def test_non_admin_cannot_manage_access(env):
    target = env["ids"]["pending"]
    for k in ("hm", "hr", "emp"):
        cl = env["client"](k)
        assert cl.get("/admin/users").status_code == 403
        assert cl.post(f"/admin/users/{target}/approve", json={"role": "hr"}).status_code == 403
        assert cl.post(f"/admin/users/{target}/role", json={"role": "hr"}).status_code == 403
        assert cl.post(f"/admin/users/{target}/revoke").status_code == 403
        assert cl.delete(f"/admin/users/{target}").status_code == 403
    assert env["client"]("pending").get("/roles").json()["detail"]["code"] == "access_pending"   # unchanged


def test_admin_approves_changes_revokes_and_deletes(env):
    admin, ids = env["client"]("admin"), env["ids"]
    lst = admin.get("/admin/users", params={"status": "pending"}).json()["data"]
    assert ids["pending"] in [x["auth_user_id"] for x in lst]
    u = ids["pending"]
    assert admin.post(f"/admin/users/{u}/approve", json={"role": "admin"}).status_code == 422      # never admin
    assert admin.post(f"/admin/users/{u}/approve", json={"role": "employee"}).status_code == 422   # needs person
    assert admin.post(f"/admin/users/{u}/approve", json={"role": "hr", "person_id": "p1"}).status_code == 422
    r = admin.post(f"/admin/users/{u}/approve", json={"role": "employee", "person_id": "p7"})
    assert r.status_code == 200 and r.json()["data"]["status"] == "approved"
    who = env["client"]("pending")
    assert who.get("/users/me").json()["data"]["roles"] == ["employee"]
    assert admin.post(f"/admin/users/{u}/approve", json={"role": "hr"}).status_code == 409         # not pending
    assert admin.post(f"/admin/users/{u}/role", json={"role": "hr"}).status_code == 200
    assert who.get("/users/me").json()["data"]["roles"] == ["hr"]                                   # at once
    assert admin.post(f"/admin/users/{u}/revoke").status_code == 200
    assert who.get("/requisitions").json()["detail"]["code"] == "access_revoked"
    assert admin.post(f"/admin/users/{ids['admin']}/revoke").status_code == 409                     # not yourself
    assert admin.delete(f"/admin/users/{u}").status_code == 200
    assert u not in [x["auth_user_id"] for x in admin.get("/admin/users").json()["data"]]
    assert who.get("/auth/me").json()["status"] == "pending"           # signing in again starts over, pending


def test_14_day_cleanup_deletes_old_pending_only(env):
    from app import auth, state
    c = state.connect(env["path"])
    try:
        old, young, approved_old = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
        ts = lambda d: (datetime.now(timezone.utc) - timedelta(days=d)).strftime("%Y-%m-%dT%H:%M:%SZ")
        c.execute("insert into user_access (auth_user_id, status, created_at) values (?, 'pending', ?)", (old, ts(15)))
        c.execute("insert into user_access (auth_user_id, status, created_at) values (?, 'pending', ?)", (young, ts(13)))
        c.execute("insert into user_access (auth_user_id, status, role, created_at) values (?, 'approved', 'hr', ?)",
                  (approved_old, ts(40)))
        c.commit()
        gone = auth.cleanup_pending(c)
        assert old in gone and young not in gone and approved_old not in gone
        left = {r[0] for r in c.execute("select auth_user_id from user_access").fetchall()}
        assert old not in left and young in left and approved_old in left
    finally:
        c.close()
