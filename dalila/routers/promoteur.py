"""Promoteur space (story 105): demo login, favourites, « mes demandes », and the confirm button's route.

The signed cookie is the only source of `promoteur_id`; /carte/chatbot reads it through `current()` (memory, story 92). The id is an
opaque hash of the demo identifiant: no name is stored. A confirmed demande is kept for the promoteur and never submitted by Dalila
(HANDOFF « Human control »). `AFI_PROMOTEUR_DB` names the file (default data/cache/promoteurs.db, never committed).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

router = APIRouter(prefix="/carte/promoteur")
COOKIE = "dalila_promoteur"
# ponytail: per-process secret unless AFI_PROMOTEUR_SECRET is set; sign-ins end on restart, fine for a demo login.
_SECRET = (os.environ.get("AFI_PROMOTEUR_SECRET") or secrets.token_hex(32)).encode()


def _db() -> sqlite3.Connection:
    p = os.environ.get("AFI_PROMOTEUR_DB", "data/cache/promoteurs.db")
    if p != ":memory:":
        Path(p).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p)
    con.executescript("""
CREATE TABLE IF NOT EXISTS favoris(promoteur TEXT, type TEXT, id TEXT, label TEXT, PRIMARY KEY(promoteur, type, id));
CREATE TABLE IF NOT EXISTS alertes(n INTEGER PRIMARY KEY AUTOINCREMENT, promoteur TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP, criteres TEXT, vus TEXT);
CREATE TABLE IF NOT EXISTS demandes(n INTEGER PRIMARY KEY AUTOINCREMENT, promoteur TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP, formulaire TEXT);
CREATE TABLE IF NOT EXISTS conversations(promoteur TEXT PRIMARY KEY, ts TEXT DEFAULT CURRENT_TIMESTAMP, messages TEXT);
""")
    return con


def _sign(pid: str) -> str:
    return hmac.new(_SECRET, pid.encode(), hashlib.sha256).hexdigest()[:32]


def current(request: Request) -> str | None:
    """The signed-in promoteur's id, or None (no cookie, or a cookie that does not verify)."""
    pid, _, sig = (request.cookies.get(COOKIE) or "").partition(".")
    return pid if pid and hmac.compare_digest(sig, _sign(pid)) else None


def _need(request: Request) -> str:
    pid = current(request)
    if not pid:
        raise HTTPException(401, "connexion promoteur requise")
    return pid


class Login(BaseModel):
    identifiant: str = Field(min_length=1, max_length=64)


class Favori(BaseModel):
    type: Literal["lot", "zone"]
    id: str = Field(min_length=1, max_length=64)
    label: str | None = Field(default=None, max_length=120)  # what the list shows (« ZI Korba », « 12 »)


class Demande(BaseModel):
    formulaire: dict[str, Any]


@router.post("/login")
def login(body: Login, response: Response) -> dict:
    # ponytail: demo login, no password (SPEC 105 « a demo login is enough »); a real account system replaces this route.
    pid = "p" + hashlib.sha256(("dalila-promoteur:" + body.identifiant.strip().lower()).encode()).hexdigest()[:20]
    response.set_cookie(COOKIE, f"{pid}.{_sign(pid)}", httponly=True, samesite="lax", max_age=60 * 60 * 24 * 7)
    return {"promoteur_id": pid}


@router.post("/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(COOKIE)
    return {"ok": True}


@router.get("/me")
def me(request: Request) -> dict:
    return {"promoteur_id": _need(request)}


@router.get("/favoris")
def favoris(request: Request) -> list[dict]:
    pid = _need(request)
    with _db() as con:
        return [{"type": t, "id": i, "label": lb} for t, i, lb in con.execute("SELECT type, id, label FROM favoris WHERE promoteur=? ORDER BY rowid", (pid,))]


@router.post("/favoris")
def add_favori(body: Favori, request: Request) -> dict:
    pid = _need(request)
    with _db() as con:
        con.execute("INSERT OR IGNORE INTO favoris VALUES (?,?,?,?)", (pid, body.type, body.id, body.label))
    return {"ok": True}


@router.delete("/favoris")
def del_favori(body: Favori, request: Request) -> dict:
    pid = _need(request)
    with _db() as con:
        con.execute("DELETE FROM favoris WHERE promoteur=? AND type=? AND id=?", (pid, body.type, body.id))
    return {"ok": True}


def _demande(n, ts, formulaire) -> dict:
    return {"n": n, "ts": ts, "formulaire": json.loads(formulaire), "statut": "confirmee_par_le_promoteur", "submitted": False}


@router.get("/demandes")
def demandes(request: Request) -> list[dict]:
    pid = _need(request)
    with _db() as con:
        return [_demande(*r) for r in con.execute("SELECT n, ts, formulaire FROM demandes WHERE promoteur=? ORDER BY n DESC", (pid,))]


@router.post("/demandes")
def confirmer(body: Demande, request: Request) -> dict:
    """The promoteur's own confirm button. Kept in « mes demandes »; Dalila never sends it anywhere."""
    pid = _need(request)
    data = json.dumps(body.formulaire, ensure_ascii=False, sort_keys=True)
    if len(data) > 4000:
        raise HTTPException(422, "formulaire trop long")
    with _db() as con:
        # a second click on « Confirmer » (or the same draft confirmed again) keeps one demande, not two
        for n, ts, f in con.execute("SELECT n, ts, formulaire FROM demandes WHERE promoteur=?", (pid,)):
            if json.loads(f) == body.formulaire:
                return _demande(n, ts, f)
        n = con.execute("INSERT INTO demandes(promoteur, formulaire) VALUES (?,?)", (pid, data)).lastrowid
        return _demande(*con.execute("SELECT n, ts, formulaire FROM demandes WHERE n=?", (n,)).fetchone())


class Alerte(BaseModel):
    criteres: dict[str, Any]


def _alerte(n, ts, criteres, vus) -> dict:
    """An alert with the free lots that match now and were not there when it was made (checked on the current data)."""
    from dalila import tools
    crit, seen = json.loads(criteres), set(json.loads(vus))
    now = tools.search_lots(**tools.alert_criteria(crit), limit=500)["data"]["lots"]
    return {"n": n, "ts": ts, "criteres": crit, "nouveaux": [{k: l[k] for k in ("lot_id", "zone_id", "zone", "numero", "surface_m2", "prix_m2")}
                                                             for l in now if l["lot_id"] not in seen]}


@router.get("/alertes")
def alertes(request: Request) -> list[dict]:
    pid = _need(request)
    with _db() as con:
        rows = con.execute("SELECT n, ts, criteres, vus FROM alertes WHERE promoteur=? ORDER BY n DESC", (pid,)).fetchall()
    return [_alerte(*r) for r in rows]


@router.post("/alertes")
def creer_alerte(body: Alerte, request: Request) -> dict:
    """The promoteur's own button (Dalila only proposes). The lots matching today are remembered so only new ones are shown."""
    from dalila import tools
    pid = _need(request)
    crit = tools.alert_criteria(body.criteres)
    if not crit:
        raise HTTPException(422, "aucun critère de recherche")
    with _db() as con:
        if con.execute("SELECT COUNT(*) FROM alertes WHERE promoteur=?", (pid,)).fetchone()[0] >= 20:
            raise HTTPException(422, "20 alertes au plus")
        n = con.execute("INSERT INTO alertes(promoteur, criteres, vus) VALUES (?,?,?)",
                        (pid, json.dumps(crit, ensure_ascii=False), json.dumps(tools.matching_lots(crit)))).lastrowid
        return _alerte(*con.execute("SELECT n, ts, criteres, vus FROM alertes WHERE n=?", (n,)).fetchone())


@router.delete("/alertes/{n}")
def supprimer_alerte(n: int, request: Request) -> dict:
    pid = _need(request)
    with _db() as con:
        con.execute("DELETE FROM alertes WHERE n=? AND promoteur=?", (n, pid))
    return {"ok": True}


# The conversation with Dalila, kept for the signed-in promoteur so it follows them to another device (the browser tab keeps it for
# anyone). What the widget shows, never more: the last 60 messages, each text capped; « Nouvelle conversation » deletes it.
MAX_KEPT, MAX_TEXT = 60, 4000


class Conversation(BaseModel):
    messages: list[dict[str, Any]] = Field(default_factory=list, max_length=400)


def _kept(messages: list[dict]) -> list[dict]:
    out = []
    for m in messages[-MAX_KEPT:]:
        if m.get("role") not in ("user", "assistant"):
            continue
        m = {k: v for k, v in m.items() if k in ("role", "text", "logId", "etapes", "card", "demande", "rated")}
        m["text"] = str(m.get("text") or "")[:MAX_TEXT]
        out.append(m)
    return out


@router.get("/conversation")
def conversation(request: Request) -> dict:
    pid = _need(request)
    with _db() as con:
        r = con.execute("SELECT messages FROM conversations WHERE promoteur=?", (pid,)).fetchone()
    return {"messages": json.loads(r[0]) if r else []}


@router.put("/conversation")
def save_conversation(body: Conversation, request: Request) -> dict:
    pid = _need(request)
    kept = _kept(body.messages)
    data = json.dumps(kept, ensure_ascii=False)
    if len(data) > 400_000:
        raise HTTPException(422, "conversation trop longue")
    with _db() as con:
        con.execute("INSERT INTO conversations(promoteur, messages) VALUES (?,?) ON CONFLICT(promoteur) DO UPDATE SET messages=excluded.messages, ts=CURRENT_TIMESTAMP",
                    (pid, data))
    return {"ok": True, "kept": len(kept)}


@router.delete("/conversation")
def delete_conversation(request: Request) -> dict:
    pid = _need(request)
    with _db() as con:
        con.execute("DELETE FROM conversations WHERE promoteur=?", (pid,))
    return {"ok": True}
