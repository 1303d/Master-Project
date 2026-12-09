"""Hosted demo access code for test scripts: env API_ACCESS_CODE (never printed). Unset = local API, no header.
The API wants it in the header X-Access-Code; the UI keeps it in localStorage 'rs_access' (asked once)."""
import json
import os


def code() -> str:
    return os.getenv("API_ACCESS_CODE", "").strip()


def headers() -> dict:
    return {"X-Access-Code": code()} if code() else {}


def via_link() -> bool:
    """Env ACCESS_VIA_LINK=1: each browser context enters through the access link (open_link), as a visitor does."""
    return os.getenv("ACCESS_VIA_LINK") == "1"


def init_script() -> str:
    """For Playwright contexts: the UI finds the code already stored, so it does not ask."""
    return f"localStorage.setItem('rs_access', {json.dumps(code())});" if code() and not via_link() else ""


def open_link(page, ui: str) -> None:
    """With via_link(): open UI/index.html#access=CODE; stop if a pop-up shows, the code stays in the address bar,
    or it is not saved. The message never contains the code."""
    if not (code() and via_link()):
        return
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(1), d.dismiss()))
    page.goto(f"{ui}/index.html#access={code()}")
    page.wait_for_load_state("networkidle")
    if dialogs or code() in page.url or page.evaluate("localStorage.getItem('rs_access')") != code():
        raise SystemExit("access link failed: pop-up shown, code left in the address bar, or code not saved")
