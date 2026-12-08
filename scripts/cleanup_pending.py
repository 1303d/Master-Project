"""Nightly job (AUTH_MODE=supabase, branch auth-approval): delete pending accounts that were not approved within
config/auth.json pending_days (14): the user_access row and the Supabase Auth user. Approved and revoked accounts stay.
Free, no paid calls. Prints counts only, never e-mails.

  python scripts/cleanup_pending.py              # delete
  python scripts/cleanup_pending.py --dry-run    # count only
Schedule it once a day (docs/demo_runbook.md, "Nightly cleanup").
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from app import auth, state  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    days = json.loads(auth.CONFIG.read_text(encoding="utf-8"))["pending_days"]
    c = state.connect()
    try:
        if a.dry_run:
            cut = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
            n = c.execute("select count(*) from user_access where status = 'pending' and created_at < ?",
                          (cut,)).fetchone()[0]
            print(f"{n} pending account(s) older than {days} days would be deleted (dry run).")
        else:
            print(f"Deleted {len(auth.cleanup_pending(c, days))} pending account(s) older than {days} days.")
    finally:
        c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
