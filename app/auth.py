"""Sign-in modes and access approval (branch auth-approval).

AUTH_MODE (env, read at use; default "personas"):
  personas  Priyanka's mock sign-in: the browser checks a demo password and opens an API persona session (cookie).
  supabase  Supabase Auth: the browser signs in with Supabase (anon key only) and sends the access token as
            "Authorization: Bearer ...". The API verifies the token on every request (the project's public signing
            keys, JWKS; no secret needed) and checks the user's row in user_access (migration 0008). Persona sign-in is
            off. Every endpoint except /health, /auth/me ("who am I") and /auth/config needs an approved user;
            otherwise 401 not_signed_in, or 403 access_pending / access_revoked.

Privacy: passwords and e-mail addresses stay in Supabase Auth. user_access holds the Auth user id and access fields.
An admin sees a pending user's e-mail (read from Supabase Auth at request time, never stored by us) to approve them.
Free: no paid calls.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/auth.json"
MODES = ("personas", "supabase")
ROLES = ("hiring_manager", "hr", "employee", "admin")
ROLE_LABEL = {"hiring_manager": "Hiring manager", "hr": "HR partner", "employee": "Employee", "admin": "Admin"}
PERSON = re.compile(r"^p\d{1,3}$")             # her sample people (ui/js/evidence-data.js PEOPLE ids)
OPEN_PATHS = {"/health", "/auth/me", "/auth/config", "/docs", "/openapi.json", "/docs/oauth2-redirect"}
_test_key = None                                # tests only: a public key object used in place of the JWKS


class AuthError(Exception):
    """status 401/403 with a machine code (not_signed_in, bad_token, access_pending, access_revoked)."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message

    def body(self) -> dict:
        return {"detail": {"code": self.code, "message": self.message}}


def mode() -> str:
    m = os.getenv("AUTH_MODE", "personas").strip().lower() or "personas"
    if m not in MODES:
        raise RuntimeError(f"AUTH_MODE={m!r}: use one of {MODES}")
    return m


def config() -> dict:
    """Public settings for the browser: where the confirmation and reset links land (config/auth.json; AUTH_SITE_URL
    overrides the site, e.g. the Netlify URL later). The anon key comes from the environment, never from git."""
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    site = (os.getenv("AUTH_SITE_URL") or cfg["site_url"]).rstrip("/")
    out = {"mode": mode(), "pending_days": cfg["pending_days"]}
    if mode() == "supabase":
        load_public()
        out.update(supabase_url=supabase_url(), anon_key=os.getenv("SUPABASE_ANON_KEY", ""), site_url=site,
                   confirm_url=f"{site}/{cfg['confirm_path']}", reset_url=f"{site}/{cfg['reset_path']}")
    return out


PUBLIC_VARS = ("SUPABASE_URL", "SUPABASE_ANON_KEY")    # the only secrets-file names the API reads for sign-in


def load_public() -> None:
    """Fill SUPABASE_URL and SUPABASE_ANON_KEY from the secrets file (src/env_file.py) when unset. Never the service
    role key: the API does not need it (it verifies tokens with the public JWKS and manages users through the DB)."""
    if all(os.getenv(k, "").strip() for k in PUBLIC_VARS):
        return
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    import env_file
    env_file.load(only=PUBLIC_VARS)


def supabase_url() -> str:
    load_public()
    u = os.getenv("SUPABASE_URL", "").rstrip("/")
    if not u:
        raise RuntimeError("AUTH_MODE=supabase needs SUPABASE_URL")
    return u


@lru_cache(maxsize=1)
def _jwks():
    import jwt
    return jwt.PyJWKClient(f"{supabase_url()}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=3600)


def verify(token: str | None) -> dict:
    """The token's claims if it is a valid Supabase access token for this project, else AuthError(401)."""
    import jwt
    if not token:
        raise AuthError(401, "not_signed_in", "sign in first")
    try:
        key = _test_key if _test_key is not None else _jwks().get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["ES256", "RS256"], audience="authenticated",
                            issuer=f"{supabase_url()}/auth/v1", options={"require": ["exp", "sub"]})
    except Exception as e:                       # expired, wrong signature, wrong project: never the token itself
        raise AuthError(401, "bad_token", f"sign in again ({type(e).__name__})") from None
    if claims.get("role") != "authenticated":
        raise AuthError(401, "bad_token", "sign in again (not a user token)")
    return claims


def bearer(headers) -> str | None:
    h = headers.get("authorization") or ""
    return h[7:].strip() if h.lower().startswith("bearer ") else None


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def internal_id(auth_user_id: str) -> str:
    return "auth:" + auth_user_id


def access_row(c, auth_user_id: str, create: bool = False):
    """The user's user_access row; with create=True a missing one is made 'pending' (first sign-in)."""
    row = c.execute("select * from user_access where auth_user_id = ?", (auth_user_id,)).fetchone()
    if row is None and create:
        c.execute("insert into user_access (auth_user_id, status, created_at) values (?, 'pending', ?) "
                  "on conflict (auth_user_id) do nothing", (auth_user_id, now()))
        c.commit()
        row = c.execute("select * from user_access where auth_user_id = ?", (auth_user_id,)).fetchone()
    return row


def require_approved(c, token: str | None) -> dict:
    """Gate for every protected request: claims + approved access row, else AuthError."""
    claims = verify(token)
    row = access_row(c, claims["sub"], create=True)
    if row["status"] == "pending":
        raise AuthError(403, "access_pending", "Your account is waiting for access. Contact your admin.")
    if row["status"] == "revoked":
        raise AuthError(403, "access_revoked", "Your access was revoked. Contact your admin.")
    return {"sub": claims["sub"], "email": claims.get("email"), "role": row["role"], "person_id": row["person_id"]}


def sync_internal_user(c, auth_user_id: str, role: str, org_id: str):
    """The app-side user an approved account acts as (requisitions reference users): display name = role label."""
    uid = internal_id(auth_user_id)
    if c.execute("select 1 from users where user_id = ?", (uid,)).fetchone() is None:
        c.execute("insert into users (user_id, org_id, display_name, email, provenance, created_at) "
                  "values (?, ?, ?, null, 'real', ?)", (uid, org_id, ROLE_LABEL[role], now()))
    else:
        c.execute("update users set display_name = ? where user_id = ?", (ROLE_LABEL[role], uid))
    c.execute("delete from user_roles where user_id = ?", (uid,))
    c.execute("insert into user_roles values (?, ?)", (uid, role))


def emails_for(c, ids: list[str]) -> dict:
    """E-mail per Auth user id, read from Supabase Auth now (not stored by us). Supabase backend only."""
    from app import state
    if not ids or state.backend() != "supabase":
        return {}
    marks = ",".join("?" * len(ids))
    rows = c.execute(f"select id::text, email from auth.users where id::text in ({marks})", tuple(ids)).fetchall()
    return {r[0]: r[1] for r in rows}


def delete_auth_user(c, auth_user_id: str):
    """Delete the Supabase Auth user (identities and sessions go with it). Supabase backend only."""
    from app import state
    if state.backend() == "supabase":
        c.execute("delete from auth.users where id::text = ?", (auth_user_id,))


def cleanup_pending(c, days: int | None = None, at: datetime | None = None) -> list[str]:
    """Delete pending accounts older than `days` (config pending_days, 14): the access row and the Auth user."""
    days = days if days is not None else json.loads(CONFIG.read_text(encoding="utf-8"))["pending_days"]
    cut = ((at or datetime.now(timezone.utc)) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    old = [r[0] for r in c.execute("select auth_user_id from user_access where status = 'pending' and created_at < ?",
                                   (cut,)).fetchall()]
    for uid in old:
        c.execute("delete from user_access where auth_user_id = ?", (uid,))
        delete_auth_user(c, uid)
    c.commit()
    return old
