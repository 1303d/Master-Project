"""Demo session secret (API v1.1.0): makes the signed session cookie survive an API restart.

  python scripts/session_secret.py      # prints the secret; scripts/run_demo.ps1 puts it in env APP_SESSION_SECRET

The secret is created once (random, 64 hex characters) in a local untracked file and reused after that:
data/app_state/session_secret.txt (data/app_state/ is gitignored; env APP_SESSION_SECRET_FILE overrides the path).
Never commit or share it. Delete the file to sign everyone out for good. Free, local.
"""
from __future__ import annotations

import os
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "data/app_state/session_secret.txt"


def secret_file() -> Path:
    return Path(os.getenv("APP_SESSION_SECRET_FILE", DEFAULT))


def ensure(path: Path | str | None = None) -> str:
    p = Path(path or secret_file())
    if p.exists():
        s = p.read_text(encoding="ascii").strip()
        if not re.fullmatch(r"[0-9a-f]{64}", s):
            raise SystemExit(f"STOP: {p} does not hold a 64-hex secret; delete it to make a new one")
        return s
    p.parent.mkdir(parents=True, exist_ok=True)
    s = secrets.token_hex(32)
    p.write_text(s + "\n", encoding="ascii")
    return s


if __name__ == "__main__":
    sys.stdout.write(ensure())
