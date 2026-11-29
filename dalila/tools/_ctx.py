"""The connection the tools read. Tests inject the fixture database; the service opens `dalila.db` lazily.

The service answers requests in parallel threads (a reply's lot cards are fetched at once). One SQLite connection shared by all of them
returned another lot's row, or nothing, under load (seen in QA): a database on disk is read through one connection per thread. An
in-memory database (the tests' fixture) cannot be reopened, so it stays the one connection.
"""
from __future__ import annotations

import sqlite3
import threading

from .. import db

_conn: sqlite3.Connection | None = None
_path: str | None = None
_generation = 0  # bumped by set_connection: a thread's connection to an older database is replaced
_local = threading.local()


def _file_of(c: sqlite3.Connection) -> str | None:
    row = c.execute("PRAGMA database_list").fetchone()
    return (row[2] or None) if row else None  # "" for an in-memory database


def set_connection(conn: sqlite3.Connection | None) -> None:
    global _conn, _path, _generation
    _conn, _path = conn, (_file_of(conn) if conn is not None else None)
    _generation += 1


def conn() -> sqlite3.Connection:
    global _conn, _path
    if _conn is None:
        _conn = db.connect()
        _path = _file_of(_conn)
    if not _path:
        return _conn
    if getattr(_local, "gen", None) != _generation:
        _local.conn, _local.gen = db.connect(_path), _generation
    return _local.conn
