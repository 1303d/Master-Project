"""Apply the app-state migrations (sql/migrations) to the app-state SQLite file. Free, local.

  python scripts/migrate_app.py            # default data/app_state/app_state_v1.sqlite (env APP_STATE_DB overrides)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from app.state import db_path, migrate  # noqa: E402

if __name__ == "__main__":
    print(db_path(), "applied:", migrate() or "nothing (up to date)")
