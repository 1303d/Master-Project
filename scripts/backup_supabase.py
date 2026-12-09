"""Full backup of our Supabase schemas before any drop (the free tier keeps no backups). Free, no paid calls.

  python scripts/backup_supabase.py --schemas public archive_v1 [--out data/supabase_backup_<date>]

Writes (folder gitignored: it holds posting text):
  full.dump          pg_dump custom format of the named schemas (tables, views, data, grants, RLS)
  schema_all.sql     schema-only dump of the whole database (for reference)
  csv/<schema>.<table>.csv   every table, CSV with header
  counts.json        live row counts, dump-restore row counts, CSV row counts, and whether they all match
Verification: the dump is restored into a throwaway local postgres:17 container and every table is counted.
pg_dump runs in Docker (postgres:17, same major as the server). The connection string goes to the container as an
environment variable; it is never printed or written.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
IMAGE = "postgres:17"
RESTORE_IMAGE = "pgvector/pgvector:pg17"   # vector columns (extensions.vector) need pgvector
csv.field_size_limit(2**31 - 1)


def tables(c, schemas):
    return [tuple(r) for r in c.execute(
        "select table_schema, table_name from information_schema.tables where table_type = 'BASE TABLE' "
        "and table_schema = any(%s) order by 1, 2", (list(schemas),))]


def docker(args, env=None, **kw):
    return subprocess.run(["docker", *args], env=env, check=True, **kw)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--schemas", nargs="+", required=True)
    ap.add_argument("--out", default=str(ROOT / f"data/supabase_backup_{dt.date.today():%Y-%m-%d}"))
    a = ap.parse_args()
    import env_file
    env_file.load("SUPABASE_DB_URL", only=("SUPABASE_DB_URL",))
    import psycopg
    out = Path(a.out)
    (out / "csv").mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "DBURL": os.environ["SUPABASE_DB_URL"]}
    mount = ["-v", f"{out.resolve()}:/out"]
    ns = [x for s in a.schemas for x in ("-n", s)]

    print("pg_dump schemas", a.schemas)
    docker(["run", "--rm", "-e", "DBURL", *mount, IMAGE, "sh", "-c",
            f'pg_dump "$DBURL" -Fc --no-owner {" ".join(ns)} -f /out/full.dump'], env=env)
    docker(["run", "--rm", "-e", "DBURL", *mount, IMAGE, "sh", "-c",
            'pg_dump "$DBURL" --schema-only -f /out/schema_all.sql'], env=env)

    live, csv_rows = {}, {}
    with psycopg.connect(os.environ["SUPABASE_DB_URL"], connect_timeout=30) as c:
        c.execute("set default_transaction_read_only = on")
        for s, t in tables(c, a.schemas):
            key = f"{s}.{t}"
            live[key] = c.execute(f'select count(*) from "{s}"."{t}"').fetchone()[0]
            f = out / "csv" / f"{key}.csv"
            with f.open("wb") as fh, c.cursor().copy(f'COPY "{s}"."{t}" TO STDOUT WITH (FORMAT csv, HEADER)') as cp:
                for chunk in cp:
                    fh.write(chunk)
            with f.open(newline="", encoding="utf-8") as fh:
                csv_rows[key] = sum(1 for _ in csv.reader(fh)) - 1
            print(f"  {key}: live {live[key]:,}, csv {csv_rows[key]:,}")

    # restore check in a throwaway container
    name = "supabase-backup-check"
    subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    docker(["run", "-d", "--name", name, "-e", "POSTGRES_PASSWORD=check", *mount, RESTORE_IMAGE], capture_output=True)
    try:
        for _ in range(60):
            if subprocess.run(["docker", "exec", name, "pg_isready", "-U", "postgres"], capture_output=True).returncode == 0:
                break
            time.sleep(1)
        time.sleep(2)
        # roles the dump grants to (Supabase's), so grants restore without errors
        roles = "anon authenticated service_role supabase_admin authenticator dashboard_user"
        docker(["exec", name, "sh", "-c", f'for r in {roles}; do psql -U postgres -qc "create role $r" ; done'],
               capture_output=True)
        ext = ("create schema extensions; create extension vector schema extensions; "
               "create extension pgcrypto schema extensions; create extension \"uuid-ossp\" schema extensions;")
        docker(["exec", name, "psql", "-U", "postgres", "-qc", ext], capture_output=True)
        r = subprocess.run(["docker", "exec", name, "pg_restore", "-U", "postgres", "-d", "postgres", "--no-owner",
                            "/out/full.dump"], capture_output=True, text=True)
        restore_errors = [l for l in r.stderr.splitlines() if "error" in l.lower()]
        restored = {}
        for key in live:
            s, t = key.split(".", 1)
            q = f'select count(*) from "{s}"."{t}"'
            restored[key] = int(subprocess.run(["docker", "exec", name, "psql", "-U", "postgres", "-tAc", q],
                                               capture_output=True, text=True, check=True).stdout.strip())
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)

    ok = all(live[k] == restored[k] == csv_rows[k] for k in live)
    res = {"created": dt.datetime.now().isoformat(timespec="seconds"), "schemas": a.schemas, "tables": len(live),
           "rows_total": sum(live.values()), "all_match": ok, "restore_errors": restore_errors[:20],
           "per_table": {k: {"live": live[k], "dump_restore": restored[k], "csv": csv_rows[k]} for k in live}}
    (out / "counts.json").write_text(json.dumps(res, indent=1) + "\n")
    print(f"{len(live)} tables, {res['rows_total']:,} rows; live = dump-restore = csv for every table: {ok}; "
          f"restore errors: {len(restore_errors)}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    import egress_guard
    if not egress_guard.take_flag():
        raise SystemExit(f"STOP: backup (pg_dump + CSV of every table) uses Supabase egress. {egress_guard.WHY}")
    main()
