"""Write the API's own secrets file for Docker: %USERPROFILE%\\secrets\\taxonomy_app.env with SUPABASE_DB_URL, plus
SUPABASE_URL and SUPABASE_ANON_KEY when set (AUTH_MODE=supabase; the anon key is the browser's public key).
docker-compose.yml reads it when it exists. The full secrets file (with the paid ANTHROPIC_API_KEY, the service role
key and other keys) is never given to compose or the container. Nothing is printed except the path and the names.

  python scripts/make_app_env.py        # once, on the demo laptop (needs SUPABASE_DB_URL in the secrets file)
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import env_file  # noqa: E402

AUTH_VARS = ("SUPABASE_URL", "SUPABASE_ANON_KEY")      # never SUPABASE_SERVICE_ROLE_KEY
OUT = Path(os.environ.get("USERPROFILE") or Path.home()) / "secrets" / "taxonomy_app.env"


def main():
    env_file.load("SUPABASE_DB_URL", only=("SUPABASE_DB_URL",))
    env_file.load(only=AUTH_VARS)                     # AUTH_MODE=supabase: the Auth URL and the browser's anon key
    if env_file.in_repo(OUT):
        raise SystemExit(f"STOP: {OUT} is inside a repo folder")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    names = ["SUPABASE_DB_URL"] + [k for k in AUTH_VARS if os.getenv(k, "").strip()]
    OUT.write_text("# API secrets for docker compose (scripts/make_app_env.py): database URL; Auth URL + anon key\n"
                   + "".join(f"{k}={os.environ[k].strip()}\n" for k in names), encoding="utf-8")
    print(f"wrote {OUT} ({', '.join(names)})")


if __name__ == "__main__":
    main()
