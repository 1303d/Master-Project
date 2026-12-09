"""The ONE place that says where secrets come from (API keys, DB URL). Never print, log or commit them.

Order (2026-12-06):
1. Real environment variables (a hosted deploy or Docker sets them). They always win.
2. The secrets file: env var TAXONOMY_ENV_FILE if set, else %USERPROFILE%\\secrets\\taxonomy.env. It only fills
   variables that are not already set. A missing file is fine when the variables are already set.
Values: surrounding whitespace and one pair of matching quotes are stripped; an empty value counts as unset (in the
file and in the environment).
A file inside a git repository folder (any parent has .git) is never read, so a .env in C:\\master or a worktree is
ignored. Documented in CLAUDE.md ("Secrets file").
"""
import os
import sys
from pathlib import Path

from dotenv import dotenv_values

DEFAULT_FILE = Path(os.environ.get("USERPROFILE") or Path.home()) / "secrets" / "taxonomy.env"
ENV_FILE = Path(os.getenv("TAXONOMY_ENV_FILE") or DEFAULT_FILE)


def in_repo(p: Path) -> bool:
    """True when the file sits inside a git working folder (a .git dir or file in any parent)."""
    return any((d / ".git").exists() for d in Path(p).resolve().parents)


def clean(v: str | None) -> str:
    """Strip whitespace and one pair of matching quotes; None -> "" (unset)."""
    v = (v or "").strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        v = v[1:-1].strip()
    return v


def load(*required: str, only: tuple[str, ...] | None = None) -> Path | None:
    """Fill os.environ from the secrets file (existing variables win). Returns the file read, or None.
    required: variable names that must be set afterwards; stops naming the missing ones (never values).
    only: fill just these names (the API uses it, so the paid ANTHROPIC_API_KEY never enters its process)."""
    used = None
    if in_repo(ENV_FILE):
        print(f"env_file: ignored {ENV_FILE}: a secrets file inside a repo folder is never read", file=sys.stderr)
    elif ENV_FILE.exists():
        for k, v in dotenv_values(ENV_FILE).items():
            v = clean(v)
            if only is not None and k not in only:
                continue
            if v and not clean(os.environ.get(k)):
                os.environ[k] = v
        used = ENV_FILE
    missing = [n for n in required if not clean(os.environ.get(n))]
    if missing:
        raise SystemExit(f"Missing {', '.join(missing)}: set them as environment variables or in {ENV_FILE} "
                         "(see CLAUDE.md, 'Secrets file').")
    return used
