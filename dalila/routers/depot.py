"""« Comment la déposer », « Vérifier mon dossier » and the call-back to an AFI adviser (DALILA.pptx slides 4, 12, 13).

- `GET /carte/depot?zone_id=`: the acquisition fiche for that zone's case (ZDR, or coast and Grand Tunis), verbatim, pièces as a checklist.
- `POST /carte/dossier/verifier?zone_id=`: the visitor's documents (PDF, image or text, 6 at most, 50 MB each) matched to the pièces.
  Read in memory and dropped: never stored, never logged, never learned.
- `POST /carte/rappels`: the visitor sends Dalila's summary (which they read and may correct) and how to reach them, with consent.
  `GET /agent-afi/rappels`, `POST /agent-afi/rappels/{n}/traite`: the agent de l'AFI's queue, behind the agent token.
  `AFI_RAPPELS_DB` names the file (default data/cache/rappels.db, never committed).
"""
from __future__ import annotations

import os
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from ..tools import dossier
from .agent_afi import guard

router = APIRouter()
agent = APIRouter(prefix="/agent-afi", dependencies=[Depends(guard)])

MAX_FILES, MAX_BYTES, MAX_CHARS, MAX_IMAGES = 6, 50 * 1024 * 1024, 20000, 3
_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def limit(request: Request, key: str, n: int, per_s: float) -> None:
    """At most `n` calls per `per_s` seconds from one address: these routes are open to visitors (no account) and one of them reads
    images with the shared model. ponytail: in memory, per process; enough for the demo, a proxy limit in production."""
    q = _hits[(key, request.client.host if request.client else "?")]
    now = time.monotonic()
    while q and now - q[0] > per_s:
        q.popleft()
    if len(q) >= n:
        raise HTTPException(429, "trop de demandes, réessayez dans quelques minutes")
    q.append(now)
TYPES = {"application/pdf": "pdf", "image/jpeg": "image", "image/png": "image", "image/webp": "image", "text/plain": "text"}


def _zone(zone_id: str | None, lot_id: str | None) -> str:
    """The zone a request is about: given, or the one of the lot (a confirmed demande carries its lot_id)."""
    from ..tools import conn
    if not zone_id and lot_id:
        r = conn().execute("SELECT zone_id FROM lots WHERE lot_id = ?", (str(lot_id),)).fetchone()
        zone_id = r["zone_id"] if r else None
    if not zone_id:
        raise HTTPException(422, "zone_id ou lot_id requis")
    return zone_id


def _case(zone_id, lot_id, variante) -> tuple[str | None, str | None]:
    """The fiche's case: chosen by the visitor (`variante`), or the one of the zone or the lot."""
    if variante is not None:
        if variante not in dossier.VARIANTES:
            raise HTTPException(422, "variante inconnue")
        return None, variante
    return _zone(zone_id, lot_id), None


@router.get("/carte/depot")
def depot(zone_id: str | None = None, lot_id: str | None = None, variante: str | None = None) -> dict:
    d = dossier.depot(*_case(zone_id, lot_id, variante))
    if d is None:
        raise HTTPException(404, "fiche d'acquisition introuvable")
    return d


async def _read(f: UploadFile, images_left: list[int]) -> dict:
    kind = TYPES.get((f.content_type or "").split(";")[0])
    nom = (f.filename or "document")[:80]
    if not kind:
        return {"nom": nom, "texte": "", "erreur": "type non lu (PDF, image ou texte)"}
    data = await f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        return {"nom": nom, "texte": "", "erreur": "plus de 50 Mo"}
    try:
        if kind == "pdf":
            from .. import sources
            try:
                text = await run_in_threadpool(sources.pdf_text, data, 30, MAX_CHARS, MAX_BYTES)
            except ValueError:  # a scanned pièce: read like photos
                from .chatbot import scanned_pdf_text
                text = await run_in_threadpool(scanned_pdf_text, data)
        elif kind == "text":
            text = data.decode("utf-8", "replace")
        else:
            if images_left[0] <= 0:
                return {"nom": nom, "texte": "", "erreur": f"{MAX_IMAGES} photos au plus par vérification"}
            images_left[0] -= 1
            from .chatbot import read_image
            text = await run_in_threadpool(read_image, data, f.content_type)
    except Exception:
        return {"nom": nom, "texte": "", "erreur": "illisible pour le moment"}  # an image needs the model's vision; the name still counts
    return {"nom": nom, "texte": text[:MAX_CHARS]}


@router.post("/carte/dossier/verifier")
async def verifier(request: Request, zone_id: str | None = None, lot_id: str | None = None, variante: str | None = None,
                   fichiers: list[UploadFile] = File(...)) -> dict:
    limit(request, "dossier", 6, 600)
    zone_id, variante = _case(zone_id, lot_id, variante)
    if len(fichiers) > MAX_FILES:
        raise HTTPException(422, f"{MAX_FILES} documents au plus")
    images_left = [MAX_IMAGES]
    docs = [await _read(f, images_left) for f in fichiers]
    r = dossier.verifier(zone_id, docs, variante)
    if r is None:
        raise HTTPException(404, "fiche d'acquisition introuvable")
    return {**r, "illisibles": [d["nom"] for d in docs if d.get("erreur")]}


def _db() -> sqlite3.Connection:
    p = os.environ.get("AFI_RAPPELS_DB", "data/cache/rappels.db")
    if p != ":memory:":
        Path(p).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE IF NOT EXISTS rappels(n INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT DEFAULT CURRENT_TIMESTAMP, resume TEXT,"
                " questions TEXT, contact TEXT, statut TEXT DEFAULT 'a_traiter')")
    return con


class Rappel(BaseModel):
    resume: str = Field(min_length=1, max_length=1500)
    contact: str = Field(min_length=3, max_length=120)   # what the visitor chose to give: a phone or an e-mail
    consentement: bool
    questions: list[str] = Field(default_factory=list, max_length=8)


def _row(r) -> dict:
    return {"n": r["n"], "ts": r["ts"], "resume": r["resume"], "questions": [q for q in (r["questions"] or "").split("\n") if q],
            "contact": r["contact"], "statut": r["statut"]}


@router.post("/carte/rappels")
def demander_rappel(body: Rappel, request: Request) -> dict:
    """The visitor's own button: their contact goes to the AFI only with their consent, for this call-back only."""
    if not body.consentement:
        raise HTTPException(422, "consentement requis pour transmettre vos coordonnées")
    limit(request, "rappel", 5, 3600)
    with closing(_db()) as con, con:
        n = con.execute("INSERT INTO rappels(resume, questions, contact) VALUES (?,?,?)",
                        (body.resume.strip(), "\n".join(q.strip()[:200] for q in body.questions if q.strip()), body.contact.strip())).lastrowid
        return _row(con.execute("SELECT * FROM rappels WHERE n=?", (n,)).fetchone())


@agent.get("/rappels")
def rappels() -> list[dict]:
    with closing(_db()) as con, con:
        return [_row(r) for r in con.execute("SELECT * FROM rappels ORDER BY statut = 'traite', n DESC LIMIT 200")]


@agent.post("/rappels/{n}/traite")
def traite(n: int) -> dict:
    """Called back: the visitor's contact is erased (kept only as long as the call-back needs it); the summary stays for the record."""
    with closing(_db()) as con, con:
        con.execute("UPDATE rappels SET statut='traite', contact='' WHERE n=?", (n,))
        r = con.execute("SELECT * FROM rappels WHERE n=?", (n,)).fetchone()
    if r is None:
        raise HTTPException(404, "demande de rappel introuvable")
    return _row(r)
