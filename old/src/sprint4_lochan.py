"""Run Lochan's Sprint 4 code UNCHANGED, pinned to his commit, with outputs in this repo (C:\\master).

    py src/sprint4_lochan.py check       # the pin: lochan/ worktree at LOCHAN_COMMIT, his src/ unmodified
    py src/sprint4_lochan.py freeze      # freeze_sprint4_input.export (Supabase read-only) -> data/processed/sprint4_input_<run>
    py src/sprint4_lochan.py features    # topic_features.build -> data/processed/sprint4_features_<run>
    py src/sprint4_lochan.py verify      # re-hash both folders against their manifests

His code lives in the git worktree C:\\master\\lochan (branch feature/sprint4-gold-validation-intrusion-v2, not merged,
never edited). This wrapper only imports his modules and passes root=C:\\master, so his files are not touched.
Tracked manifest copies go to reports/sprint4_input/<run>/ and reports/sprint4_features/<run>/ here.
"""
import subprocess
import sys
from pathlib import Path

from env_file import ENV_FILE  # secrets file outside the synced repo folder (CLAUDE.md "Secrets file")

ROOT = Path(__file__).resolve().parent.parent
LOCHAN = ROOT / "lochan"
LOCHAN_COMMIT = "4389ed7d309db60062c9fb0b3783b4f59a1e81d7"


def pin():
    head = subprocess.run(["git", "-C", str(LOCHAN), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head != LOCHAN_COMMIT:
        sys.exit(f"lochan/ is at {head or '?'}, expected {LOCHAN_COMMIT}")
    dirty = subprocess.run(["git", "-C", str(LOCHAN), "diff", "--quiet", LOCHAN_COMMIT, "--", "src"]).returncode
    if dirty:
        sys.exit("lochan/src differs from the pinned commit")
    sys.path.insert(0, str(LOCHAN / "src"))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    pin()
    import freeze_sprint4_input as fz
    import topic_features as tf
    if cmd == "check":
        print(f"OK: lochan/ pinned at {LOCHAN_COMMIT[:7]}, src unmodified; run {fz.RUN_ID}")
    elif cmd == "freeze":
        with fz.connect(str(ENV_FILE)) as con:
            raw, again = fz.fetch(con), fz.fetch(con)
        out, m = fz.export(raw, ROOT, f"lochan@{LOCHAN_COMMIT}", again)
        print(f"snapshot -> {out.relative_to(ROOT)} | counts {m['counts']}")
    elif cmd == "features":
        print(tf.build(ROOT))
    elif cmd == "verify":
        p = fz.verify(ROOT) + tf.verify(ROOT)
        print("OK" if not p else "PROBLEMS: " + "; ".join(p))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
