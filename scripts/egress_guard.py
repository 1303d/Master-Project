"""Supabase egress guard for test, check and load scripts (free tier: 5 GB egress a month; Dec 2026 went over).

A script that would read from Supabase refuses unless it is given --allow-supabase-egress:
- in-process scripts (the API inside the script): when DB_BACKEND is supabase (the default when unset);
- scripts that drive a running API: when the API says it runs on Supabase (response header X-Data-Backend) or does
  not say (an older API).
Use DB_BACKEND=sqlite for development and tests. Why and when Supabase is allowed: docs/demo_runbook.md
("Supabase egress").
"""
from __future__ import annotations

import os
import sys
import urllib.error
import urllib.request

FLAG = "--allow-supabase-egress"
WHY = ("Supabase's free tier allows 5 GB of egress a month; test, check and load runs against it used most of it. "
       "Use DB_BACKEND=sqlite, or add " + FLAG + " for a run the team approved (docs/demo_runbook.md, "
       "'Supabase egress').")


def take_flag(argv: list[str] | None = None) -> bool:
    """True when the flag is given; removes it from sys.argv so the script's own argparse never sees it."""
    argv = sys.argv if argv is None else argv
    if FLAG in argv:
        argv.remove(FLAG)
        return True
    return False


def local_backend() -> str:
    return (os.getenv("DB_BACKEND", "supabase").strip().lower() or "supabase")


def check_local(allow: bool, what: str) -> None:
    if local_backend() != "sqlite" and not allow:
        raise SystemExit(f"STOP: {what} would run on Supabase (DB_BACKEND={local_backend()}). {WHY}")


def api_backend(base: str) -> str | None:
    """The API's data backend from its X-Data-Backend header (one small GET /roles), or None if it does not say."""
    try:
        with urllib.request.urlopen(base.rstrip("/") + "/roles", timeout=30) as r:
            return r.headers.get("X-Data-Backend")
    except urllib.error.HTTPError as e:          # refusals (401/403) carry the header too
        return e.headers.get("X-Data-Backend")
    except urllib.error.URLError as e:
        raise SystemExit(f"Cannot reach the API at {base} ({e.reason}). Is it running?") from None


def check_api(base: str, allow: bool, what: str) -> None:
    b = api_backend(base)
    if b != "sqlite" and not allow:
        raise SystemExit(f"STOP: {what}: the API at {base} runs on {b or 'an unknown backend (no X-Data-Backend)'}. "
                         f"{WHY}")
