"""Reset the demo app state between rehearsals: empty the app-state store, re-apply the migrations, re-seed the
fictional sample data. Never touches the read-side serving data (data/serving/ or the Supabase schema serving). Free.

  python scripts/reset_demo.py                     # DB_BACKEND=sqlite: the file APP_STATE_DB
  python scripts/reset_demo.py --confirm-shared    # DB_BACKEND=supabase (default): schema app_state in Supabase

The Supabase app state is shared by the whole team, so a reset there refuses without --confirm-shared. Only the demo
runner resets it (docs/demo_runbook.md).
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import state  # noqa: E402

SERVING_DIR = ROOT / "data/serving"
SHARED = ("STOP: DB_BACKEND=supabase: the app state in Supabase is shared by the whole team. Only the demo runner "
          "resets it: add --confirm-shared (or set DB_BACKEND=sqlite to reset your own local copy).")


def reset(path=None, repo=None, confirm_shared=False) -> dict:
    import seed_sample_app
    if state.is_pg():
        schema = state.pg_schema(path)
        test_schema = os.getenv("APP_STATE_PG_PER_PATH") == "1"
        if not (confirm_shared or test_schema):
            raise SystemExit(SHARED)
        if state.backend() == "postgres" and state.exists(path):
            state.truncate_pg_schema(schema)    # same result as drop + migrate + seed; needs no DROP/CREATE right
        else:
            state.drop_pg_schema(schema)
        return {"store": f"{state.backend()}:{schema}", "migrations": state.migrate(path), **seed_sample_app.seed(path, repo)}
    p = Path(path or state.db_path()).resolve()
    if p.suffix != ".sqlite" or SERVING_DIR.resolve() in p.parents or p.name.startswith("serving"):
        raise SystemExit(f"STOP: {p} does not look like the app-state store; refusing to delete it")
    for f in (p, p.with_name(p.name + "-journal"), p.with_name(p.name + "-wal"), p.with_name(p.name + "-shm")):
        f.unlink(missing_ok=True)
    return {"store": str(p), "migrations": state.migrate(p), **seed_sample_app.seed(p, repo)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--confirm-shared", action="store_true", help="needed on DB_BACKEND=supabase (shared team data)")
    print(reset(confirm_shared=ap.parse_args().confirm_shared))
