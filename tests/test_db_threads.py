"""The service answers many requests at once (a reply's lot cards are fetched in parallel). One SQLite connection shared by every
thread returned another lot's row or a 500 under load (seen in QA on the real model): each thread reads through its own connection."""
import concurrent.futures as cf
import threading

from dalila import db, fixtures, tools


def test_each_thread_reads_the_file_database_through_its_own_connection(tmp_path):
    path = tmp_path / "dalila.db"
    c = db.connect(path)
    fixtures.load(c)
    c.commit()
    tools.set_connection(c)
    try:
        seen = {}

        def grab(_):
            seen[threading.get_ident()] = tools.conn()
            return tools.conn() is seen[threading.get_ident()]  # stable within a thread

        with cf.ThreadPoolExecutor(4) as ex:
            assert all(ex.map(grab, range(40)))
        conns = list(seen.values())
        assert len({id(x) for x in conns}) == len(conns) > 1
    finally:
        tools.set_connection(None)


def test_parallel_lot_reads_always_get_their_own_lot(tmp_path):
    path = tmp_path / "dalila.db"
    c = db.connect(path)
    fixtures.load(c)
    c.commit()
    tools.set_connection(c)
    try:
        ids = [r[0] for r in c.execute("SELECT lot_id FROM lots")] * 20

        def read(i):
            r = tools.conn().execute("SELECT l.lot_id, z.nom FROM lots l JOIN zones z USING(zone_id) WHERE l.lot_id = ?", (i,)).fetchone()
            return r is not None and r["lot_id"] == i

        with cf.ThreadPoolExecutor(12) as ex:
            assert all(ex.map(read, ids))
    finally:
        tools.set_connection(None)


def test_the_in_memory_test_database_is_still_shared(conn):
    assert tools.conn() is conn
