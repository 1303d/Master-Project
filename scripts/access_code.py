"""Hosted demo access code for test scripts: env API_ACCESS_CODE (never printed). Unset = local API, no header.
The API wants it in the header X-Access-Code; the UI keeps it in localStorage 'rs_access' (asked once)."""
import json
import os


def code() -> str:
    return os.getenv("API_ACCESS_CODE", "").strip()


def headers() -> dict:
    return {"X-Access-Code": code()} if code() else {}


def init_script() -> str:
    """For Playwright contexts: the UI finds the code already stored, so it does not ask."""
    return f"localStorage.setItem('rs_access', {json.dumps(code())});" if code() else ""
