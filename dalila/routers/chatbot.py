"""POST /carte/chatbot: the brief's contract, kept exactly (ADR 0001).

In: `message` (≤ 500 characters), `history` (≤ 20 messages), `lang`, `contexte`. Out: `message` with its tags, `log_id`,
`source`, `action`. A slow, failing or missing model never reaches the visitor as an error: the answer is the designed
« agent indisponible » message with the AFI contact, and `source` says so.
"""
from __future__ import annotations

import asyncio
import inspect
import os
import re
import uuid
from typing import Any

from fastapi import APIRouter, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import tools
from . import promoteur
from ..tools._text import DIALECTS
from ..agent.toolspecs import TOOL_SPECS

# the steps the widget shows while Dalila works: tool names only, never their arguments (they can carry what the visitor typed)
KNOWN_TOOLS = {s["function"]["name"] for s in TOOL_SPECS}


def etapes(tool_calls) -> list[str]:
    names = [c.get("name") for c in (tool_calls or []) if isinstance(c, dict)]
    return list(dict.fromkeys(n for n in names if n in KNOWN_TOOLS))

router = APIRouter()
MAX_MESSAGE, MAX_HISTORY = 500, 20
UNAVAILABLE = {
    "fr": "Dalila est momentanément indisponible. Vous pouvez contacter l'AFI",
    "en": "Dalila is temporarily unavailable. You can contact the AFI",
    "ar": "دليلة غير متاحة حاليا. يمكنك الاتصال بالوكالة العقارية الصناعية",
}


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_MESSAGE)
    history: list[dict[str, Any]] = Field(default_factory=list, max_length=MAX_HISTORY)
    lang: str = "fr"
    contexte: dict[str, Any] | None = None


SESSION_COOKIE = "dalila_session"
SERVER_KEYS = ("session_id", "promoteur_id", "document")


class Avis(BaseModel):
    log_id: str = Field(min_length=1, max_length=64)
    utile: bool
    commentaire: str | None = Field(default=None, max_length=500)


def rate(log_id: str, utile: bool, commentaire: str | None) -> None:
    """The one place that calls the Brain's `rate`: `rate(log_id, utile, commentaire)` (contract v2), or the v1
    `rate(log_id, score)` until the Brain's N1 lands (then the comment is not stored)."""
    import inspect

    from dalila import learning

    params = inspect.signature(learning.rate).parameters
    if "utile" in params:
        learning.rate(log_id, utile, commentaire)
    else:
        learning.rate(log_id, 1 if utile else -1)


class ChatResponse(BaseModel):
    message: str
    log_id: str
    source: str | None = None
    action: dict[str, Any] | None = None
    etapes: list[str] = []


def unavailable(lang: str) -> dict:
    contact = tools.contact_afi()["data"]["contact"]
    how = " : ".join(x for x in (contact.get("telephone"), contact.get("email")) if x)
    base = UNAVAILABLE.get("ar" if lang in DIALECTS else lang, UNAVAILABLE["fr"])
    return {"message": f"{base}{' : ' + how if how else '.'}", "source": "agent_indisponible", "action": None, "log_id": uuid.uuid4().hex[:12]}


async def _call(respond, req: ChatRequest, contexte: dict) -> dict:
    args = (req.message, req.history, req.lang, contexte)
    if inspect.iscoroutinefunction(respond):
        return await respond(*args)
    return await run_in_threadpool(respond, *args)


def _contexte(req: ChatRequest, request: Request, response: Response) -> dict:
    session = _session(request, response)
    # session_id and promoteur_id belong to the server: the browser's copy is dropped. The promoteur id (memory across conversations) is set here
    # from the signed promoteur cookie (routers/promoteur.py), never from the request body.
    contexte = {**{k: v for k, v in (req.contexte or {}).items() if k not in SERVER_KEYS}, "session_id": session}
    if pid := promoteur.current(request):
        contexte["promoteur_id"] = pid
    if doc := _documents(request).get(session):
        contexte["document"] = doc
    return contexte


def _answers_db():
    """Dalila's answers, kept so the agent de l'AFI can read a conversation next to its questions (the learning store keeps the
    questions). Anonymised the same way; `AFI_CONVERSATIONS_DB` names the file (default data/cache/conversations.db, never committed)."""
    import sqlite3
    from pathlib import Path

    p = os.environ.get("AFI_CONVERSATIONS_DB", "data/cache/conversations.db")
    if p != ":memory:":
        Path(p).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE IF NOT EXISTS reponses(log_id TEXT PRIMARY KEY, ts TEXT DEFAULT CURRENT_TIMESTAMP, texte TEXT, etapes TEXT, source TEXT)")
    return con


def _keep_answer(log_id: str, message: str, steps: list[str], source: str | None) -> None:
    try:
        from contextlib import closing
        import json as _json

        from dalila.learning.anonymise import anonymise
        with closing(_answers_db()) as con, con:
            con.execute("INSERT OR REPLACE INTO reponses(log_id, texte, etapes, source) VALUES (?,?,?,?)",
                        (log_id, anonymise(message)[:6000], _json.dumps(steps), (source or "")[:300]))
    except Exception:  # keeping the answer must never break it
        pass


def _finish(out, req: ChatRequest, state) -> ChatResponse:
    if not isinstance(out, dict) or not str(out.get("message") or "").strip():
        out = unavailable(req.lang)
    log_id = str(out.get("log_id") or uuid.uuid4().hex[:12])
    _keep_answer(log_id, out["message"], etapes(out.get("tool_calls")), out.get("source"))
    state.trace[log_id] = {k: out.get(k) for k in ("tool_calls", "lang_detected", "script", "source")} | {"lang": req.lang}
    if len(state.trace) > 500:
        state.trace.pop(next(iter(state.trace)))
    return ChatResponse(message=out["message"], log_id=log_id, source=out.get("source"), action=out.get("action"), etapes=etapes(out.get("tool_calls")))


@router.post("/carte/chatbot", response_model=ChatResponse)
async def chatbot(req: ChatRequest, request: Request, response: Response) -> ChatResponse:
    timeout = float(os.environ.get("AFI_AGENT_TIMEOUT_S", "60"))
    contexte = _contexte(req, request, response)
    try:
        out = await asyncio.wait_for(_call(request.app.state.respond, req, contexte), timeout=timeout)
    except Exception:  # timeout, model down, bad shape: the visitor sees the designed state, never a trace
        out = None
    return _finish(out, req, request.app.state)


def _takes_tools(respond) -> bool:
    try:
        return "tools" in inspect.signature(respond).parameters
    except (TypeError, ValueError):
        return False


@router.post("/carte/chatbot/flux")
async def chatbot_flux(req: ChatRequest, request: Request, response: Response):
    """The same answer as /carte/chatbot, with Dalila's steps sent as she takes them (an answer takes 10-30 s on the real model):
    newline-delimited JSON, `{"etape": tool}` per tool call, then `{"reponse": …}`. The steps are the tools' names only, never their
    arguments. A respond that takes no `tools` (a test's, an older Brain) answers without steps."""
    import json as _json

    from fastapi.responses import StreamingResponse

    timeout = float(os.environ.get("AFI_AGENT_TIMEOUT_S", "60"))
    contexte = _contexte(req, request, response)
    respond = request.app.state.respond
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()

    def step(name):
        loop.call_soon_threadsafe(queue.put_nowait, {"etape": name})

    def run():
        if _takes_tools(respond):
            from dalila.agent.loop import default_tools

            def watched(name, fn):
                def call(*a, **kw):
                    step(name)
                    return fn(*a, **kw)
                return call
            wrapped = {n: watched(n, f) for n, f in default_tools().items()}
            return respond(req.message, req.history, req.lang, contexte, tools=wrapped)
        return respond(req.message, req.history, req.lang, contexte)

    async def work():
        try:
            out = await asyncio.wait_for(run_in_threadpool(run), timeout=timeout)
        except Exception:
            out = None
        await queue.put({"reponse": _finish(out, req, request.app.state).model_dump()})

    async def stream():
        task = asyncio.create_task(work())
        try:
            while True:
                ev = await queue.get()
                yield _json.dumps(ev, ensure_ascii=False) + "\n"
                if "reponse" in ev:
                    break
        finally:
            task.cancel()

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    resp = StreamingResponse(stream(), media_type="application/x-ndjson", headers=headers)
    for k, v in response.headers.items():  # the session cookie set above
        if k.lower() == "set-cookie":
            resp.headers.append(k, v)
    return resp


def _session(request: Request, response: Response) -> str:
    """The session is the server's: learning counts distinct sessions, so a visitor must not be able to pick one."""
    session = request.cookies.get(SESSION_COOKIE) or ""
    if not (len(session) == 32 and session.isalnum()):
        session = uuid.uuid4().hex
    response.set_cookie(SESSION_COOKIE, session, httponly=True, samesite="lax", max_age=60 * 60 * 24)
    return session


MAX_DOC_BYTES, MAX_DOC_CHARS = 50 * 1024 * 1024, 8000
DOC_TYPES = {"application/pdf": "pdf", "text/plain": "text", "image/png": "image", "image/jpeg": "image", "image/webp": "image"}


def _documents(request: Request) -> dict:
    """The visitor's attached document, per session, in memory only: never logged, never learned, gone on restart."""
    if not hasattr(request.app.state, "documents"):
        request.app.state.documents = {}
    return request.app.state.documents


def read_image(data: bytes, mime: str) -> str:
    """A photo or a scan: the main model's vision copies the text. ponytail: one page per image; multi-page scans as PDF need a text layer."""
    import base64

    from dalila.agent.client import HttpClient, Unavailable
    data, mime = _shrink(data, mime)
    r = HttpClient().chat([{"role": "user", "content": [
        {"type": "text", "text": "Recopie fidèlement tout le texte de ce document, sans rien ajouter ni résumer."},
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(data).decode()}"}}]}])
    if isinstance(r, Unavailable) or not r.content.strip():
        raise ValueError("lecture d'image indisponible")
    return r.content


def _shrink(data: bytes, mime: str, side: int = 2000) -> tuple[bytes, str]:
    """A large photo (up to 50 Mo) is resized to 2000 px and re-encoded as JPEG before it goes to the model: the text stays
    legible and the request stays small. Anything Pillow cannot open is sent as it came."""
    if len(data) < 2 * 1024 * 1024:
        return data, mime
    try:
        import io

        from PIL import Image
        im = Image.open(io.BytesIO(data))
        im.thumbnail((side, side))
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=85)
        return out.getvalue(), "image/jpeg"
    except Exception:
        return data, mime


def _pdftoppm() -> str | None:
    import glob
    import shutil
    found = os.environ.get("AFI_PDFTOPPM") or shutil.which("pdftoppm")
    if not found:  # poppler installed with winget on the demo laptop
        hits = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\*Poppler*\*\Library\bin\pdftoppm.exe"))
        found = hits[0] if hits else None
    return found


def scanned_pdf_text(data: bytes, pages: int = 3) -> str:
    """A scanned PDF (no text layer): its first pages rendered with poppler's pdftoppm, each read like a photo. ponytail: 3 pages,
    one model call each; raise the count if long scans matter."""
    import subprocess
    import tempfile
    from pathlib import Path

    tool = _pdftoppm()
    if not tool:
        raise ValueError("PDF scanné et poppler absent")
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "doc.pdf"
        src.write_bytes(data)
        try:
            subprocess.run([tool, "-r", "110", "-jpeg", "-f", "1", "-l", str(pages), str(src), str(Path(d) / "p")],
                           check=True, timeout=60, capture_output=True)
        except (subprocess.SubprocessError, OSError) as e:
            raise ValueError("PDF illisible") from e
        texts = [read_image(p.read_bytes(), "image/jpeg") for p in sorted(Path(d).glob("p*.jpg"))]
    text = "\n".join(t for t in texts if t.strip())
    if not text.strip():
        raise ValueError("aucun texte lisible")
    return text


@router.post("/carte/chatbot/document")
async def document(request: Request, response: Response, fichier: UploadFile = File(...)) -> dict:
    """Grid « analyse intelligente d'un document »: a business plan, a scan or a photo; Dalila reads it and matches the project."""
    kind = DOC_TYPES.get((fichier.content_type or "").split(";")[0])
    if not kind:
        raise HTTPException(415, "PDF, image ou texte seulement")
    data = await fichier.read(MAX_DOC_BYTES + 1)
    if len(data) > MAX_DOC_BYTES:
        raise HTTPException(413, "document trop lourd (50 Mo au plus)")
    try:
        if kind == "pdf":
            from .. import sources
            try:  # off the event loop, pages and text capped
                text = await run_in_threadpool(sources.pdf_text, data, 30, MAX_DOC_CHARS * 2, MAX_DOC_BYTES)
            except ValueError:  # a scan has no text layer: its first pages are read like photos
                text = await run_in_threadpool(scanned_pdf_text, data)
        elif kind == "text":
            text = data.decode("utf-8", "replace")
        else:
            text = await run_in_threadpool(read_image, data, fichier.content_type)
    except ValueError as e:
        raise HTTPException(422, str(e))
    text = text[:MAX_DOC_CHARS].replace("[[", " ").replace("]]", " ").strip()  # capped first; no tags smuggled in through a document
    if not text:
        raise HTTPException(422, "aucun texte lisible")
    docs = _documents(request)
    docs[_session(request, response)] = {"nom": (fichier.filename or "document")[:80], "texte": text}
    while len(docs) > 200:
        docs.pop(next(iter(docs)))
    return {"nom": (fichier.filename or "document")[:80], "caracteres": len(text)}


@router.delete("/carte/chatbot/document")
def remove_document(request: Request, response: Response) -> dict:
    _documents(request).pop(_session(request, response), None)
    return {"ok": True}


@router.post("/carte/chatbot/avis")
def avis(body: Avis) -> dict:
    """The visitor rates an answer; badly rated questions feed the learning cycle (BF18)."""
    try:
        rate(body.log_id, body.utile, (body.commentaire or "").strip() or None)
    except Exception:
        raise HTTPException(503, "avis non enregistré")
    return {"ok": True}
