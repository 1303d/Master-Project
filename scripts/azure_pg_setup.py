"""Create the API's own database user on Azure Database for PostgreSQL (DB_BACKEND=postgres), with only the rights it
needs. Run as the admin (DATABASE_URL) after the schemas are loaded (scripts/load_supabase.py, docs/demo_runbook.md):

  $env:DB_BACKEND = "postgres"; python scripts/azure_pg_setup.py

Rights of AZURE_PG_API_USER (password AZURE_PG_API_PASSWORD; both from the secrets file, never printed):
- CONNECT on the database; nothing on schema public (no CREATE anywhere, no DROP, not the owner of anything);
- serving: USAGE + SELECT (read-only; the API reads only serving.release at startup);
- the app-state schema (APP_STATE_SCHEMA, default app_state_v2): USAGE + SELECT, INSERT, UPDATE, DELETE, TRUNCATE on its
  tables (TRUNCATE: the nightly reset, POST /admin/reset) and USAGE, SELECT on its sequences; the same for tables a later
  migration adds (default privileges of the admin). Migrations stay with the admin.
Never touches Supabase: DATABASE_URL must not be a Supabase host (app/pg.py).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]


def main() -> dict:
    import env_file
    import psycopg
    from psycopg import sql
    from app import pg, state
    if state.backend() != "postgres":
        raise SystemExit("STOP: set DB_BACKEND=postgres (this script is for Azure Postgres, never Supabase)")
    env_file.load("AZURE_PG_API_USER", "AZURE_PG_API_PASSWORD", only=("AZURE_PG_API_USER", "AZURE_PG_API_PASSWORD"))
    user, pw = os.environ["AZURE_PG_API_USER"].strip(), os.environ["AZURE_PG_API_PASSWORD"].strip()
    app_schema = pg.check_schema(state.pg_schema())
    with psycopg.connect(pg.url(), connect_timeout=30) as c:
        db = c.execute("select current_database()").fetchone()[0]
        admin = c.execute("select current_user").fetchone()[0]
        u = sql.Identifier(user)
        if c.execute("select 1 from pg_roles where rolname = %s", (user,)).fetchone():
            c.execute(sql.SQL("alter role {} with login password {}").format(u, sql.Literal(pw)))
        else:
            c.execute(sql.SQL("create role {} with login password {} nosuperuser nocreatedb nocreaterole")
                      .format(u, sql.Literal(pw)))
        c.execute(sql.SQL("grant connect on database {} to {}").format(sql.Identifier(db), u))
        c.execute(sql.SQL("revoke all on schema public from {}").format(u))
        c.execute("revoke create on schema public from public")
        for s in ("serving", app_schema):
            if not c.execute("select 1 from pg_namespace where nspname = %s", (s,)).fetchone():
                raise SystemExit(f"STOP: schema {s} is missing: load it first (scripts/load_supabase.py)")
        S, A = sql.Identifier("serving"), sql.Identifier(app_schema)
        c.execute(sql.SQL("grant usage on schema {} to {}").format(S, u))
        c.execute(sql.SQL("grant select on all tables in schema {} to {}").format(S, u))
        c.execute(sql.SQL("grant usage on schema {} to {}").format(A, u))
        c.execute(sql.SQL("grant select, insert, update, delete, truncate on all tables in schema {} to {}").format(A, u))
        c.execute(sql.SQL("grant usage, select on all sequences in schema {} to {}").format(A, u))
        c.execute(sql.SQL("alter default privileges for role {} in schema {} grant select, insert, update, delete, "
                          "truncate on tables to {}").format(sql.Identifier(admin), A, u))
        c.execute(sql.SQL("alter default privileges for role {} in schema {} grant usage, select on sequences to {}")
                  .format(sql.Identifier(admin), A, u))
        c.commit()
        rights = c.execute("select table_schema, privilege_type, count(*) from information_schema.role_table_grants "
                           "where grantee = %s group by 1, 2 order by 1, 2", (user,)).fetchall()
    out = {"user": user, "database": db, "app_state_schema": app_schema,
           "grants": {f"{s}:{p}": n for s, p, n in rights}}
    print(out)
    return out


if __name__ == "__main__":
    main()
