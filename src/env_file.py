"""The ONE place that says where the secrets file is (API keys, DB URL, UI password).

It lives OUTSIDE C:\\master, because C:\\master is a Google Drive sync root (moved 2026-11-15).
Default: %USERPROFILE%\\secrets\\taxonomy.env. Override with the environment variable TAXONOMY_ENV_FILE.
Documented in CLAUDE.md ("Secrets file"). Never print, log or commit its contents.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ENV_FILE = Path(os.getenv("TAXONOMY_ENV_FILE", str(Path.home() / "secrets" / "taxonomy.env")))


def load():
    """Load the secrets file into os.environ (existing variables win, as load_dotenv does by default)."""
    if not ENV_FILE.exists():
        raise SystemExit(f"Secrets file not found: {ENV_FILE} (see CLAUDE.md, 'Secrets file').")
    load_dotenv(ENV_FILE)
