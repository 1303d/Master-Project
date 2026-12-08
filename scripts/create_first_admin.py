"""Make the FIRST admin (AUTH_MODE=supabase, branch auth-approval). The only way an admin is made: the API never grants
the admin role (app/admin.py). Refuses when an admin already exists. Free, no paid calls.

The person signs up on signup.html and confirms the e-mail first. Then:
  python scripts/create_first_admin.py --email you@example.com          # finds the account in Supabase Auth (DB)
  python scripts/create_first_admin.py --auth-user-id <uuid>            # or by its Auth user id
Store: APP_STATE_SCHEMA (default app_state_auth) on DB_BACKEND=supabase; APP_STATE_DB on sqlite (tests).
The e-mail is never printed.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from app import auth, state  # noqa: E402
from app.write import DEFAULT_ORG  # noqa: E402


class Refused(Exception):
    pass


def find_user_id(c, email: str) -> str:
    """The confirmed Supabase Auth user with this e-mail (Supabase backend only)."""
    if state.backend() != "supabase":
        raise Refused("--email needs DB_BACKEND=supabase; use --auth-user-id")
    row = c.execute("select id::text, email_confirmed_at from auth.users where lower(email) = lower(?)",
                    (email.strip(),)).fetchone()
    if row is None:
        raise Refused("no account with that e-mail: sign up on signup.html first")
    if row[1] is None:
        raise Refused("the account's e-mail is not confirmed yet: open the confirmation link first")
    return row[0]


def make_first_admin(c, auth_user_id: str, by: str = "script:create_first_admin") -> None:
    if c.execute("select 1 from user_access where role = 'admin'").fetchone():
        raise Refused("an admin already exists; the admin approves everyone else on admin.html")
    if auth.access_row(c, auth_user_id) is None:
        c.execute("insert into user_access (auth_user_id, status, created_at) values (?, 'pending', ?)",
                  (auth_user_id, auth.now()))
    c.execute("update user_access set status = 'approved', role = 'admin', person_id = null, approved_by = ?, "
              "approved_at = ? where auth_user_id = ?", (by, auth.now(), auth_user_id))
    auth.sync_internal_user(c, auth_user_id, "admin", DEFAULT_ORG)
    c.commit()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--email")
    g.add_argument("--auth-user-id")
    a = ap.parse_args(argv)
    if not state.exists():
        print("The app-state store is not set up: run scripts/migrate_app.py and scripts/seed_sample_app.py first.")
        return 1
    c = state.connect()
    try:
        uid = a.auth_user_id or find_user_id(c, a.email)
        make_first_admin(c, uid)
    except Refused as e:
        print("Refused:", e)
        return 1
    finally:
        c.close()
    print(f"First admin made (Auth user {uid[:8]}…). Sign in on signin.html; the admin page opens.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
