"""SQLite store for the learning cycle: conversation log, published additions (versions), rejected candidates, needs."""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS turns(log_id TEXT PRIMARY KEY, session TEXT, ts TEXT, lang TEXT, script TEXT, text TEXT, understood INT, rating INT, commentaire TEXT, promoteur TEXT);
CREATE TABLE IF NOT EXISTS additions(version INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, concept TEXT, label TEXT, lang TEXT, text TEXT,
  why TEXT, support INT, source TEXT, ts TEXT, checks TEXT, engine TEXT, status TEXT DEFAULT 'active', par TEXT);
CREATE TABLE IF NOT EXISTS rejected(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, concept TEXT, label TEXT, lang TEXT, text TEXT,
  why TEXT, support INT, source TEXT, ts TEXT, failed_check TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS needs(besoin TEXT, lang TEXT, ts TEXT);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, version INT, active INT, par TEXT, why TEXT, ts TEXT);
CREATE TABLE IF NOT EXISTS analyses(session TEXT PRIMARY KEY, nb_turns INT, profil TEXT, intention TEXT, stade TEXT, sentiment TEXT,
  questions_sans_reponse TEXT, besoin TEXT, ts TEXT);
"""


def path() -> str:
    return os.environ.get("AFI_LEARNING_DB", "data/cache/learning.db")


def db() -> sqlite3.Connection:
    p = path()
    if p != ":memory:":
        Path(p).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    for table, col in (("turns", "commentaire"), ("turns", "promoteur"), ("additions", "par")):  # databases made before v2 lack these columns
        if col not in {r[1] for r in con.execute(f"PRAGMA table_info({table})")}:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} TEXT")
    return con


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rows(sql: str, args=()) -> list[dict]:
    with db() as con:
        return [dict(r) for r in con.execute(sql, args)]


def run(sql: str, args=()):
    con = db()
    with con:
        cur = con.execute(sql, args)
    con.close()
    return cur


def log_turn(log_id: str, session: str, lang: str, script: str, text: str, understood: bool, promoteur: str | None = None) -> None:
    from dalila.learning.anonymise import anonymise
    run("INSERT OR REPLACE INTO turns(log_id,session,ts,lang,script,text,understood,promoteur) VALUES(?,?,?,?,?,?,?,?)",
        (log_id, session or "", now(), lang, script, anonymise(text), int(understood), promoteur or None))


def rate(log_id: str, utile: bool | int, commentaire: str | None = None) -> None:
    """+1 or -1 on the logged turn and the anonymised comment. An int is read as its sign (the v1 route sent a score)."""
    from dalila.learning.anonymise import anonymise
    run("UPDATE turns SET rating=?, commentaire=? WHERE log_id=?", (1 if utile > 0 else -1, anonymise(commentaire) if commentaire else None, log_id))


def record_need(besoin: str, lang: str = "") -> None:
    from dalila.learning.anonymise import anonymise
    run("INSERT INTO needs VALUES(?,?,?)", (anonymise(besoin), lang, now()))


def active() -> list[dict]:
    return rows("SELECT * FROM additions WHERE status='active' ORDER BY version")


def extra_labels() -> list[tuple[str, str, str]]:
    """The published synonyms, as the ontology wants them."""
    return [(a["concept"], a["label"], a["lang"]) for a in active() if a["kind"] == "synonym"]


def knowledge_text() -> str:
    notes = [f"- {a['text']} (source: {a['source']})" for a in active() if a["kind"] == "connaissance"]
    return "Connaissances validées par l'AFI:\n" + "\n".join(notes) if notes else ""


def entry(r: dict, status: str) -> dict:
    return {"version": r.get("version"), "what": r["label"] if r["kind"] == "synonym" else r["text"], "kind": r["kind"], "concept": r["concept"],
            "why": r["why"], "support": r["support"], "source": r["source"], "date": r["ts"], "status": status,
            "checks": json.loads(r["checks"]) if r.get("checks") else [], "engine": r.get("engine"), "failed_check": r.get("failed_check"),
            "detail": r.get("detail")}


def note(kind: str, version: int | None, active: bool | None, par: str | None, why: str | None) -> None:
    """Who switched or restored what, and why: the journal's account of a rollback (story 90)."""
    run("INSERT INTO notes(kind,version,active,par,why,ts) VALUES(?,?,?,?,?,?)", (kind, version, None if active is None else int(active), par, why, now()))
