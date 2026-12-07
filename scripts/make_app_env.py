"""Write the API's own secrets file for Docker: %USERPROFILE%\\secrets\\taxonomy_app.env with ONLY SUPABASE_DB_URL
(docker-compose.yml reads it when it exists). The full secrets file (with the paid ANTHROPIC_API_KEY and other keys)
is never given to compose or the container. Nothing is printed except the file path and the variable name.

  python scripts/make_app_env.py        # once, on the demo laptop (needs SUPABASE_DB_URL in the secrets file)
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import env_file  # noqa: E402

OUT = Path(os.environ.get("USERPROFILE") or Path.home()) / "secrets" / "taxonomy_app.env"


def main():
    env_file.load("SUPABASE_DB_URL", only=("SUPABASE_DB_URL",))
    if env_file.in_repo(OUT):
        raise SystemExit(f"STOP: {OUT} is inside a repo folder")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("# API secrets for docker compose: only the database URL (scripts/make_app_env.py)\n"
                   f"SUPABASE_DB_URL={os.environ['SUPABASE_DB_URL']}\n", encoding="utf-8")
    print(f"wrote {OUT} (SUPABASE_DB_URL only)")


if __name__ == "__main__":
    main()
