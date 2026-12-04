"""The ONE place that says where the secrets file is (API keys, DB URL, UI password).

Default: C:\\master\\.env (moved into the repo 2026-12-03, after Google Drive was uninstalled; gitignored by .gitignore).
Absolute path, so the git worktrees (C:\\master-*) use the same file. Override with the environment variable
TAXONOMY_ENV_FILE.
Documented in CLAUDE.md ("Secrets file"). Never print, log or commit its contents.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ENV_FILE = Path(os.getenv("TAXONOMY_ENV_FILE", r"C:\master\.env"))


def load():
    """Load the secrets file into os.environ (existing variables win, as load_dotenv does by default)."""
    if not ENV_FILE.exists():
        raise SystemExit(f"Secrets file not found: {ENV_FILE} (see CLAUDE.md, 'Secrets file').")
    load_dotenv(ENV_FILE)
