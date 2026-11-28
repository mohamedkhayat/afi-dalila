"""Administrator settings (BNF10): engines (`llm_main`, `llm_judge`, `stt`, `tts`), `langs_active`, access rights.

A small SQLite table, read first by the model client and the voice routes; the environment stays the fallback, passed as
`default` by the caller. `AFI_SETTINGS_DB` names the file (default data/cache/settings.db, never committed).
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

KNOWN = ("llm_main", "llm_judge", "stt", "tts", "langs_active", "access")


def _db() -> sqlite3.Connection:
    p = os.environ.get("AFI_SETTINGS_DB", "data/cache/settings.db")
    if p != ":memory:":
        Path(p).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    return con


def get(key: str, default=None):
    with _db() as con:
        row = con.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def set(key: str, value) -> None:  # noqa: A001 - the contract's name
    with _db() as con:
        con.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, json.dumps(value, ensure_ascii=False)))


def all_settings() -> dict:
    with _db() as con:
        return {k: json.loads(v) for k, v in con.execute("SELECT key, value FROM settings")}
