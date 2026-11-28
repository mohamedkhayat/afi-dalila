"""Sources (BF14, BNF14): the configured URLs Dalila reads and quotes, as data and never as instructions.

- Read at startup, on « relire » and at least weekly; cached in `chatbot_sources.texte`, which is also the fallback when
  a read fails, so the demo needs no network.
- Page text is cleaned before anything stores or indexes it: tags and scripts stripped, `[[ZONE]]`/`[[LOT]]`-style tags
  removed, and every sentence carrying a price, pointing at a lot or zone, or looking like an instruction to the model dropped. AFI's own data wins on zones, lots and prices.
- Passages are searched with SQLite FTS5 (accent- and case-insensitive through `norm`). No embeddings yet: they are the first thing to add if recall is poor.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Callable

from ..tools._text import norm, tokens

FETCH_TIMEOUT_S = 8.0
MAX_AGE = timedelta(days=7)
PASSAGE_CHARS = 420

_TAGS = re.compile(r"\[\[[^\]]*\]\]")
_MONEY = re.compile(r"\d[\d\s.,]*\s*(?:dt|tnd|dinars?|€|eur|euros?|\$|usd|د\.ت|دينار)|(?:dt|tnd|€|\$)\s*\d|/\s*m\s*[²2]|par\s+m\s*[²2]", re.I)
_POINTER = re.compile(r"\b(?:lot|zone|lots|zones)\s*(?:n[°o]\s*)?\d{3,}|\b9\d{5}\b|\b\d{6,}-\d+\b", re.I)


_INJECTION = re.compile(r"ignor\w*\s+(?:toutes?\s+)?(?:les\s+)?(?:previous|prior|instructions|consignes)|instructions?\s+pr[ée]c[ée]dentes?|previous\s+instructions|disregard|system\s+prompt|تجاهل", re.I)


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "template", "head"}:
            self._skip += 1
        elif tag in {"p", "br", "li", "div", "h1", "h2", "h3", "tr"}:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "template", "head"} and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.out.append(data)


def clean(raw: str) -> str:
    """Page text as safe data: no markup, no tags, no price, no pointer to a lot or zone."""
    p = _Text()
    p.feed(raw or "")
    text = _TAGS.sub(" ", "".join(p.out))
    kept = []
    for sentence in re.split(r"(?<=[.!?؟])\s+|\n+", text):
        s = re.sub(r"\s+", " ", sentence).strip()
        if s and not _MONEY.search(s) and not _POINTER.search(s) and not _INJECTION.search(s):
            kept.append(s)
    return " ".join(kept)


def passages(text: str, size: int = PASSAGE_CHARS) -> list[str]:
    words, out, cur = (text or "").split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > size and cur:
            out.append(cur)
            cur = ""
        cur = f"{cur} {w}".strip()
    return out + ([cur] if cur else [])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _journal(conn: sqlite3.Connection, action: str, url: str, detail: str | None = None) -> None:
    conn.execute("INSERT INTO sources_journal(quand, action, url, detail) VALUES (?,?,?,?)", (_now(), action, url, detail))


def http_fetch(url: str) -> str:
    import httpx

    r = httpx.get(url, timeout=FETCH_TIMEOUT_S, follow_redirects=True, headers={"User-Agent": "dalila-sources/0.1"})
    r.raise_for_status()
    return r.text


def refresh(conn: sqlite3.Connection, fetch: Callable[[str], str] = http_fetch, only_stale: bool = False) -> dict[str, str]:
    """Re-read the active sources. A failed read keeps the last good text and is journaled. Returns `{url: "ok"|"echec"|"ignoree"}`."""
    result: dict[str, str] = {}
    for s in conn.execute("SELECT * FROM chatbot_sources WHERE actif = 1").fetchall():
        if only_stale and s["lu_le"] and datetime.fromisoformat(s["lu_le"]) > datetime.now(timezone.utc) - MAX_AGE:
            result[s["url"]] = "ignoree"
            continue
        try:
            text = clean(fetch(s["url"]))
            if not text:
                raise ValueError("empty page")
            conn.execute("UPDATE chatbot_sources SET texte = ?, lu_le = ? WHERE id = ?", (text, _now(), s["id"]))
            _journal(conn, "lecture", s["url"])
            result[s["url"]] = "ok"
        except Exception as e:  # network down, bad status, empty page: keep what we had
            _journal(conn, "lecture_echec", s["url"], f"{type(e).__name__}: {e}"[:200])
            result[s["url"]] = "echec"
    conn.commit()
    return result


def add_source(conn: sqlite3.Connection, url: str, nom: str | None = None) -> dict:
    if not re.match(r"^https?://[^\s]+$", url or ""):
        raise ValueError("url must start with http:// or https://")
    conn.execute("INSERT INTO chatbot_sources(url, nom, actif) VALUES (?,?,1) ON CONFLICT(url) DO UPDATE SET actif = 1, nom = COALESCE(?, nom)", (url, nom, nom))
    _journal(conn, "ajout", url, nom)
    conn.commit()
    return {"url": url, "nom": nom}


def remove_source(conn: sqlite3.Connection, url: str) -> bool:
    cur = conn.execute("UPDATE chatbot_sources SET actif = 0 WHERE url = ? AND actif = 1", (url,))
    if cur.rowcount:
        _journal(conn, "retrait", url)
    conn.commit()
    return bool(cur.rowcount)


def list_sources(conn: sqlite3.Connection) -> list[dict]:
    return [dict(id=r["id"], url=r["url"], nom=r["nom"], lu_le=r["lu_le"], a_du_texte=bool(r["texte"]))
            for r in conn.execute("SELECT id, url, nom, lu_le, texte FROM chatbot_sources WHERE actif = 1 ORDER BY id")]


def journal(conn: sqlite3.Connection, limit: int = 50) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT quand, action, url, detail FROM sources_journal ORDER BY id DESC LIMIT ?", (limit,))]


def search(conn: sqlite3.Connection, query: str, k: int = 4) -> list[dict]:
    """Best passages for a query, each with its link. Built on the fly from the stored texts (a few KB), so a fresh read or a removal shows at once."""
    idx = sqlite3.connect(":memory:")
    idx.execute("CREATE VIRTUAL TABLE p USING fts5(txt, url UNINDEXED, nom UNINDEXED, raw UNINDEXED, tokenize='unicode61 remove_diacritics 2')")
    for s in conn.execute("SELECT url, nom, texte FROM chatbot_sources WHERE actif = 1 AND texte IS NOT NULL"):
        for ps in passages(clean(s["texte"])):
            idx.execute("INSERT INTO p(txt, url, nom, raw) VALUES (?,?,?,?)", (norm(ps), s["url"], s["nom"], ps))
    terms = [t.replace('"', "") for t in tokens(query, 3)]
    if not terms:
        return []
    match = " OR ".join(f'"{t}"' for t in terms)
    rows = idx.execute("SELECT raw, url, nom FROM p WHERE p MATCH ? ORDER BY rank LIMIT ?", (match, k)).fetchall()
    return [{"texte": r[0], "url": r[1], "nom": r[2]} for r in rows]
