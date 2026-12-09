"""Does the local release file match Supabase? One query of the one-row serving.release (a few KB of egress with the
connection). Read-only. The API does the same check at every start on DB_BACKEND=supabase.

  python scripts/check_serving_release.py --allow-supabase-egress
Prints the release version and both checksums (first 12 characters) and "match" or "MISMATCH". Never the URL.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts")]

if __name__ == "__main__":
    import egress_guard
    if not egress_guard.take_flag():
        raise SystemExit(f"STOP: this reads one row from Supabase. {egress_guard.WHY}")
    import os
    from app.repository import DEFAULT_DB, file_sha256, read_release
    path = Path(os.getenv("SERVING_DB", DEFAULT_DB))
    rel = read_release()
    local = file_sha256(path)
    ok = local == rel["sqlite_sha256"]
    print(f"Supabase serving.release {rel['taxonomy_version']}: {rel['sqlite_sha256'][:12]}…; "
          f"local {path.name}: {local[:12]}… -> {'match' if ok else 'MISMATCH'}")
    sys.exit(0 if ok else 1)
