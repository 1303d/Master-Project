"""Export the API contract (OpenAPI) to docs/api/openapi_v<major>.json. Free, local.

  python scripts/export_openapi.py          # after a deliberate API change AND a bump of app.main.API_VERSION

tests/test_api_contract.py fails when the live spec differs from the committed file and the version was not bumped.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]


def spec() -> dict:
    from app.main import app
    return app.openapi()


def path_for(version: str) -> Path:
    return ROOT / f"docs/api/openapi_v{version.split('.')[0]}.json"


def dump(s: dict) -> str:
    return json.dumps(s, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    s = spec()
    p = path_for(s["info"]["version"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(dump(s), encoding="utf-8")
    print(p, s["info"]["version"], len(s["paths"]), "paths")
