"""Hard-case load test finding: concurrent writes gave "database is locked" (500). The app-state connection now uses
WAL and a 30 s busy timeout (app/state.py connect_sqlite). SQLite-specific: runs on the SQLite connection whatever
DB_BACKEND is (Postgres handles concurrent writers itself; the load test covers it)."""
import threading

from app import state


def test_connection_uses_wal_and_waits(tmp_path):
    c = state.connect_sqlite(tmp_path / "s.sqlite")
    assert c.execute("pragma journal_mode").fetchone()[0] == "wal"
    assert c.execute("pragma busy_timeout").fetchone()[0] >= 30000


def test_concurrent_read_then_write_requests_do_not_lock(tmp_path):
    db = tmp_path / "s.sqlite"
    c = state.connect_sqlite(db)
    c.execute("create table t (k integer primary key, v integer)")
    c.execute("insert into t values (1, 0)")
    c.commit()
    errors = []

    def worker():
        for _ in range(40):                       # the write handlers' shape: read, then write, then commit
            x = state.connect_sqlite(db)
            try:
                v = x.execute("select v from t where k = 1").fetchone()[0]
                x.execute("update t set v = ? where k = 1", (v + 1,))
                x.execute("insert into t (v) values (?)", (v,))
                x.commit()
            except Exception as e:   # noqa: BLE001
                errors.append(repr(e))
            finally:
                x.close()

    th = [threading.Thread(target=worker) for _ in range(16)]
    [t.start() for t in th]
    [t.join() for t in th]
    assert errors == []
    assert state.connect_sqlite(db).execute("select count(*) from t").fetchone()[0] == 1 + 16 * 40
