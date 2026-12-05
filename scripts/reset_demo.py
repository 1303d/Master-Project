"""Reset the demo app state between rehearsals: delete the app-state SQLite file, re-apply the migrations, re-seed the
fictional sample data. Never touches the read-side serving DB (data/serving/). Free, local.

  python scripts/reset_demo.py          # or scripts/reset_demo.ps1; env APP_STATE_DB overrides the file
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]
from app import state  # noqa: E402

SERVING_DIR = ROOT / "data/serving"


def reset(path=None, repo=None) -> dict:
    import seed_sample_app
    p = Path(path or state.db_path()).resolve()
    if p.suffix != ".sqlite" or SERVING_DIR.resolve() in p.parents or p.name.startswith("serving"):
        raise SystemExit(f"STOP: {p} does not look like the app-state store; refusing to delete it")
    for f in (p, p.with_name(p.name + "-journal"), p.with_name(p.name + "-wal"), p.with_name(p.name + "-shm")):
        f.unlink(missing_ok=True)
    return {"store": str(p), "migrations": state.migrate(p), **seed_sample_app.seed(p, repo)}


if __name__ == "__main__":
    print(reset())
