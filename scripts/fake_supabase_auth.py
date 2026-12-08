"""A fake Supabase Auth server for local tests of AUTH_MODE=supabase (branch auth-approval). Test tool only.

It answers the Auth REST calls the UI and the scripts make (password sign-in, refresh, sign-up, recover, set password,
sign out, admin create/update) and publishes its own ES256 public key at /auth/v1/.well-known/jwks.json, so the API
checks its tokens with the real JWKS code path. Nothing goes to Supabase, and no e-mail is sent: confirmation and
reset "mails" go to an in-memory outbox (GET /__outbox, local only), and the test opens the link from there.

  python scripts/fake_supabase_auth.py [--port 9999]
Then run the API with SUPABASE_URL=http://localhost:9999 SUPABASE_ANON_KEY=fake-anon AUTH_MODE=supabase.
"""
from __future__ import annotations

import argparse
import base64
import json
import secrets
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

ANON, SERVICE = "fake-anon", "fake-service"


def b64(n: int) -> str:
    return base64.urlsafe_b64encode(n.to_bytes(32, "big")).rstrip(b"=").decode()


class FakeAuth:
    def __init__(self, base: str):
        from cryptography.hazmat.primitives.asymmetric import ec
        self.base, self.kid = base.rstrip("/"), "fake-" + secrets.token_hex(4)
        self.key = ec.generate_private_key(ec.SECP256R1())
        nums = self.key.public_key().public_numbers()
        self.jwk = {"kty": "EC", "crv": "P-256", "x": b64(nums.x), "y": b64(nums.y), "kid": self.kid,
                    "alg": "ES256", "use": "sig"}
        self.users: dict[str, dict] = {}            # email -> {id, password, confirmed}
        self.refresh: dict[str, str] = {}           # refresh token -> email
        self.links: dict[str, tuple] = {}           # one-time link token -> (email, type, redirect_to)
        self.outbox: list[dict] = []
        self.lock = threading.Lock()

    def by_id(self, uid):
        return next((e for e, u in self.users.items() if u["id"] == uid), None)

    def session(self, email: str, minutes: int = 60) -> dict:
        import jwt
        u, t = self.users[email], int(time.time())
        tok = jwt.encode({"sub": u["id"], "email": email, "role": "authenticated", "aud": "authenticated",
                          "iss": f"{self.base}/auth/v1", "iat": t, "exp": t + minutes * 60}, self.key,
                         algorithm="ES256", headers={"kid": self.kid})
        r = secrets.token_urlsafe(16)
        self.refresh[r] = email
        return {"access_token": tok, "token_type": "bearer", "expires_in": minutes * 60, "expires_at": t + minutes * 60,
                "refresh_token": r, "user": {"id": u["id"], "email": email}}

    def mail(self, email, kind, redirect_to):
        tok = secrets.token_urlsafe(16)
        self.links[tok] = (email, kind, redirect_to)
        self.outbox.append({"to": email, "type": kind,
                            "link": f"{self.base}/auth/v1/verify?" + urlencode({"token": tok, "type": kind})})

    def user_of(self, headers):
        import jwt
        h = headers.get("Authorization") or ""
        try:
            c = jwt.decode(h[7:], self.key.public_key(), algorithms=["ES256"], audience="authenticated")
        except Exception:
            return None
        return self.by_id(c["sub"])


def make_handler(fa: FakeAuth):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):                   # quiet: the log would hold e-mail addresses
            pass

        def send(self, code, body=None, extra=None):
            self.send_response(code)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Type", "application/json")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if body is not None:
                self.wfile.write(json.dumps(body).encode())

        def do_OPTIONS(self):
            self.send(204, None, {"Access-Control-Allow-Headers": "apikey, authorization, content-type",
                                  "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS"})

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}") if n else {}

        def route(self, method):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            p = u.path
            if p == "/auth/v1/.well-known/jwks.json":
                return self.send(200, {"keys": [fa.jwk]})
            if p == "/__outbox":
                return self.send(200, fa.outbox)
            if p == "/auth/v1/verify":                 # the link in a "mail": confirm or recover, then redirect
                email, kind, redirect = fa.links.pop(q.get("token"), (None, None, None))
                if not email:
                    return self.send(303, None, {"Location": (redirect or "/") + "#error=access_denied&"
                                                 "error_description=Email+link+is+invalid+or+has+expired"})
                fa.users[email]["confirmed"] = True
                s = fa.session(email)
                frag = urlencode({"access_token": s["access_token"], "refresh_token": s["refresh_token"],
                                  "expires_in": s["expires_in"], "token_type": "bearer", "type": kind})
                return self.send(303, None, {"Location": f"{redirect}#{frag}"})
            key = self.headers.get("apikey")
            if key not in (ANON, SERVICE):
                return self.send(401, {"message": "Invalid API key"})
            b = self.body() if method in ("POST", "PUT") else {}
            with fa.lock:
                if p == "/auth/v1/token" and q.get("grant_type") == "password":
                    u = fa.users.get((b.get("email") or "").lower())
                    if not u or u["password"] != b.get("password"):
                        return self.send(400, {"error": "invalid_grant", "error_description": "Invalid login credentials"})
                    if not u["confirmed"]:
                        return self.send(400, {"error": "invalid_grant", "error_description": "Email not confirmed"})
                    return self.send(200, fa.session(b["email"].lower()))
                if p == "/auth/v1/token" and q.get("grant_type") == "refresh_token":
                    email = fa.refresh.pop(b.get("refresh_token"), None)
                    return self.send(200, fa.session(email)) if email else self.send(400, {"error_description": "bad"})
                if p == "/auth/v1/signup":
                    email = (b.get("email") or "").lower()
                    if email not in fa.users:
                        fa.users[email] = {"id": str(uuid.uuid4()), "password": b.get("password"), "confirmed": False}
                        fa.mail(email, "signup", q.get("redirect_to"))
                    return self.send(200, {"id": fa.users[email]["id"]})
                if p == "/auth/v1/recover":
                    email = (b.get("email") or "").lower()
                    if email in fa.users:
                        fa.mail(email, "recovery", q.get("redirect_to"))
                    return self.send(200, {})
                if p == "/auth/v1/user" and method == "PUT":
                    email = fa.user_of(self.headers)
                    if not email:
                        return self.send(401, {"message": "invalid token"})
                    fa.users[email]["password"] = b.get("password")
                    return self.send(200, {"id": fa.users[email]["id"]})
                if p == "/auth/v1/logout":
                    return self.send(204)
                if p.startswith("/auth/v1/admin/users") and key == SERVICE:
                    uid = p.rsplit("/", 1)[1] if p.count("/") == 5 else None
                    if method == "GET" and not uid:
                        return self.send(200, {"users": [{"id": u["id"], "email": e} for e, u in fa.users.items()]})
                    if method == "POST" and not uid:
                        email = b["email"].lower()
                        if email in fa.users:
                            return self.send(422, {"msg": "already been registered"})
                        fa.users[email] = {"id": str(uuid.uuid4()), "password": b["password"],
                                           "confirmed": bool(b.get("email_confirm"))}
                        return self.send(200, {"id": fa.users[email]["id"]})
                    if method == "PUT" and uid and fa.by_id(uid):
                        u = fa.users[fa.by_id(uid)]
                        u.update(password=b.get("password", u["password"]), confirmed=bool(b.get("email_confirm")))
                        return self.send(200, {"id": uid})
            return self.send(404, {"message": "not found"})

        def do_GET(self):
            self.route("GET")

        def do_POST(self):
            self.route("POST")

        def do_PUT(self):
            self.route("PUT")
    return H


def start(port: int = 9999) -> tuple[ThreadingHTTPServer, FakeAuth]:
    fa = FakeAuth(f"http://localhost:{port}")
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(fa))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, fa


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9999)
    srv, _ = start(ap.parse_args().port)
    print(f"fake Supabase Auth on http://localhost:{srv.server_port} (local test tool; no e-mail is sent)")
    threading.Event().wait()
