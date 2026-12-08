"""Demo accounts for AUTH_MODE=supabase (branch auth-approval): pre-confirmed and pre-approved, on example.com only.
Free, no paid calls. Creating them sends no e-mail (the Auth admin API with email_confirm=true).

  python scripts/create_demo_accounts.py                     # the five accounts below; safe to run again
  python scripts/create_demo_accounts.py --extra-email ADDRESS --extra-role hiring_manager
        # one extra account with a real address, for the live forgot-password demo (only this one gets e-mail,
        # and only when someone asks for a reset link on forgot.html)

Needs SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY (this script only; never the API) and DEMO_ACCOUNT_PASSWORD, from the
secrets file (src/env_file.py). The password is never printed. The admin is made through create_first_admin.py's
one-time function (refused if another admin exists). Store: APP_STATE_SCHEMA (default app_state_auth).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import auth, state  # noqa: E402
from app.write import DEFAULT_ORG  # noqa: E402

ACCOUNTS = [  # (e-mail, role, person): her sample people p1 Amara, p7 Hannah
    ("maya@example.com", "hiring_manager", None),
    ("ana@example.com", "hr", None),
    ("amara@example.com", "employee", "p1"),
    ("hannah@example.com", "employee", "p7"),
    ("admin@example.com", "admin", None),
]
DEMO_DOMAIN = "@example.com"
NEVER = ("northbeam.io",)     # her fictional company's domain: a real domain we do not own


def check_demo(email: str) -> str:
    e = email.strip().lower()
    if not e.endswith(DEMO_DOMAIN) or e.count("@") != 1:
        raise SystemExit("Refused: demo accounts are on example.com only.")
    return e


def check_extra(email: str) -> str:
    e = email.strip().lower()
    if e.count("@") != 1 or "." not in e.split("@")[1]:
        raise SystemExit("Refused: --extra-email is not an e-mail address.")
    if e.split("@")[1] in NEVER or e.split("@")[1].endswith(tuple("." + d for d in NEVER)):
        raise SystemExit("Refused: never create accounts on northbeam.io.")
    return e


class AuthAdmin:
    """Supabase Auth admin REST calls with the service role key (kept in this process only, never printed)."""

    def __init__(self, url: str, key: str, http=None):
        import httpx
        self.url = url.rstrip("/") + "/auth/v1/admin/users"
        self.http = http or httpx.Client(timeout=30, headers={"apikey": key, "Authorization": "Bearer " + key})

    def find_in_auth(self, email: str) -> str | None:
        """The user id from the Auth admin user list (when the database lookup is not available)."""
        r = self.http.get(self.url, params={"per_page": 1000})
        if r.status_code != 200:
            return None
        users = r.json().get("users", []) if isinstance(r.json(), dict) else r.json()
        return next((u["id"] for u in users if (u.get("email") or "").lower() == email), None)

    def upsert(self, email: str, password: str, find) -> str:
        """Create a confirmed user, or (if the e-mail exists) set its password and confirm it. Returns the user id."""
        r = self.http.post(self.url, json={"email": email, "password": password, "email_confirm": True})
        if r.status_code in (200, 201):
            return r.json()["id"]
        uid = find(email) or self.find_in_auth(email)
        if r.status_code not in (400, 409, 422) or uid is None:
            raise SystemExit(f"Supabase Auth refused account {email.split('@')[0]}…: HTTP {r.status_code}")
        r = self.http.put(f"{self.url}/{uid}", json={"password": password, "email_confirm": True})
        if r.status_code != 200:
            raise SystemExit(f"Supabase Auth refused the update: HTTP {r.status_code}")
        return uid


def approve(c, uid: str, role: str, person):
    if auth.access_row(c, uid) is None:
        c.execute("insert into user_access (auth_user_id, status, created_at) values (?, 'pending', ?)",
                  (uid, auth.now()))
    c.execute("update user_access set status = 'approved', role = ?, person_id = ?, approved_by = ?, approved_at = ? "
              "where auth_user_id = ?", (role, person, "script:create_demo_accounts", auth.now(), uid))
    auth.sync_internal_user(c, uid, role, DEFAULT_ORG)
    c.commit()


def run(c, admin_api, password: str, extra=None) -> list[str]:
    import create_first_admin
    out = []

    def find(email):
        if state.backend() != "supabase":
            return None
        row = c.execute("select id::text from auth.users where lower(email) = lower(?)", (email,)).fetchone()
        return row[0] if row else None

    for email, role, person in ACCOUNTS:
        uid = admin_api.upsert(check_demo(email), password, find)
        if role == "admin":
            row = auth.access_row(c, uid)
            if not (row and row["role"] == "admin"):
                try:
                    create_first_admin.make_first_admin(c, uid, by="script:create_demo_accounts")
                except create_first_admin.Refused:
                    out.append("admin: not made (another admin exists; it can approve this account)")
                    continue
        else:
            approve(c, uid, role, person)
        out.append(f"{email.split('@')[0]}: {auth.ROLE_LABEL[role]}" + (f" ({person})" if person else ""))
    if extra:
        email, role, person = extra
        uid = admin_api.upsert(check_extra(email), password, find)
        approve(c, uid, role, person)
        out.append(f"extra account: {auth.ROLE_LABEL[role]}")              # its real address is never printed
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--extra-email")
    ap.add_argument("--extra-role", choices=("hiring_manager", "hr", "employee"), default="hiring_manager")
    ap.add_argument("--extra-person", help="p1..p10, for --extra-role employee")
    a = ap.parse_args(argv)
    import os
    import env_file
    env_file.load("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "DEMO_ACCOUNT_PASSWORD",
                  only=("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "DEMO_ACCOUNT_PASSWORD", "SUPABASE_DB_URL"))
    if state.backend() != "supabase":
        raise SystemExit("Demo accounts live in Supabase Auth: run with DB_BACKEND=supabase.")
    if a.extra_role == "employee" and a.extra_email and not (a.extra_person and auth.PERSON.match(a.extra_person)):
        raise SystemExit("--extra-role employee needs --extra-person like p1.")
    if not state.exists():
        raise SystemExit("The app-state store is not set up: run scripts/migrate_app.py and seed_sample_app.py first.")
    extra = (a.extra_email, a.extra_role, a.extra_person if a.extra_role == "employee" else None) if a.extra_email else None
    if extra:
        check_extra(extra[0])
    c = state.connect()
    try:
        done = run(c, AuthAdmin(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]),
                   os.environ["DEMO_ACCOUNT_PASSWORD"], extra)
    finally:
        c.close()
    print(f"Ready in schema {state.pg_schema()} (password: DEMO_ACCOUNT_PASSWORD, not shown):")
    print("\n".join("  " + x for x in done))
    return 0


if __name__ == "__main__":
    sys.exit(main())
