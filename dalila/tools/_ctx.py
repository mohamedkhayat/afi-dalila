"""The connection the tools read. Tests inject the fixture database; the service opens `dalila.db` lazily."""
from __future__ import annotations

import sqlite3

from .. import db

_conn: sqlite3.Connection | None = None


def set_connection(conn: sqlite3.Connection | None) -> None:
    global _conn
    _conn = conn


def conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = db.connect()
    return _conn
