"""Routes of the agent de l'AFI page: learning journal and undo, rejected candidates, needs analysis, badly understood
questions, and the list of sources Dalila reads. Every route needs `AFI_AGENT_TOKEN` in `X-Agent-Token`; with no token
configured the routes are closed, unless `AFI_AGENT_INSECURE_DEV=1` (local work only). Supervision is never open by accident."""
from __future__ import annotations

import os
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from .. import sources, tools


def guard(x_agent_token: str | None = Header(default=None)) -> None:
    expected = os.environ.get("AFI_AGENT_TOKEN")
    if not expected:
        if os.environ.get("AFI_AGENT_INSECURE_DEV") == "1":
            return
        raise HTTPException(401, "accès fermé : aucun jeton de l'agent de l'AFI n'est configuré")
    if not secrets.compare_digest(x_agent_token or "", expected):
        raise HTTPException(401, "jeton de l'agent de l'AFI requis")


router = APIRouter(prefix="/agent", dependencies=[Depends(guard)])
afi = APIRouter(prefix="/agent-afi", dependencies=[Depends(guard)])  # SPEC v2 contract paths


class SourceIn(BaseModel):
    url: str
    nom: str | None = None


@router.get("/journal")
def journal(request: Request):
    return request.app.state.learning.journal()


@router.post("/undo/{version}")
def undo(version: int, request: Request):
    return request.app.state.learning.undo(version)


@router.get("/candidates")
def candidates(request: Request):
    return request.app.state.learning.candidates()


@router.get("/needs")
def needs(request: Request):
    return request.app.state.learning.needs()


@router.get("/misunderstood")
def misunderstood(request: Request):
    return request.app.state.learning.misunderstood()


@router.get("/sources")
def list_sources():
    return sources.list_sources(tools.conn())


@router.post("/sources", status_code=201)
def add_source(body: SourceIn):
    try:
        return sources.add_source(tools.conn(), body.url.strip(), body.nom)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.delete("/sources")
def remove_source(url: str):
    if not sources.remove_source(tools.conn(), url):
        raise HTTPException(404, "source inconnue")
    return {"retiree": url}


@router.post("/sources/relire")
async def reread():
    return await run_in_threadpool(sources.refresh, tools.conn())


@router.get("/sources/journal")
def sources_journal():
    return sources.journal(tools.conn())


@afi.get("/sources/status")
def sources_status():
    """Per configured URL: last read, ok or failure (with the reason), whether text is kept as the fallback (BF15)."""
    return sources.status(tools.conn())


@afi.post("/sources/relire")
async def sources_reread():
    return await run_in_threadpool(sources.refresh, tools.conn())


# ---- knowledge screen (story 102) and needs screen (story 103), over the Brain's functions ---------------------------

class Ajout(BaseModel):
    kind: str  # synonym | concept | connaissance
    concept: str
    label: str
    text: str | None = None
    source: str
    par: str  # who adds it: the journal says it


class Actif(BaseModel):
    active: bool


@afi.get("/connaissances")
def connaissances(request: Request):
    return request.app.state.learning.knowledge()


@afi.post("/connaissances")
def ajouter(body: Ajout, request: Request):
    if not body.par.strip() or not body.source.strip() or not body.label.strip():
        raise HTTPException(422, "qui ajoute, la source et le libellé sont obligatoires")
    # a synonym has no text: the Brain's checks concatenate it, so it goes as "" rather than None
    return request.app.state.learning.add_manual(body.kind, body.concept, body.label, body.text or "", body.source, body.par.strip())


@afi.post("/connaissances/{id}/actif")
def activer(id: int, body: Actif, request: Request):
    return request.app.state.learning.set_active(id, body.active)


@afi.post("/versions/{version}/restaurer")
def restaurer(version: int, request: Request):
    return request.app.state.learning.restore(version)


@afi.get("/analyses")
def analyses(request: Request, intention: str | None = None, stade: str | None = None, sentiment: str | None = None, profil: str | None = None):
    want = {k: v for k, v in (("intention", intention), ("stade", stade), ("sentiment", sentiment), ("profil", profil)) if v}
    return [a for a in request.app.state.learning.analyses() if all((a.get(k) or "") == v for k, v in want.items())]


def _job(app) -> dict:
    if not hasattr(app.state, "analyse_job"):
        app.state.analyse_job = {"en_cours": False, "faites": 0, "total": 0, "non_lues": 0, "busy": None, "erreur": None}
    return app.state.analyse_job


@afi.post("/analyses/lancer")
def lancer_analyses(request: Request) -> dict:
    """Start the analysis of the conversations not analysed yet, in the background, one at a time (the Brain's `analyse_pending` checks
    the GPU before each one), and return at once; `GET /agent-afi/analyses/etat` follows it. A second click while it runs changes nothing."""
    import threading

    learning = request.app.state.learning
    job = _job(request.app)
    if job["en_cours"]:
        return dict(job)
    try:
        todo = sum(1 for a in learning.analyses() if not any(a.get(k) for k in ("profil", "intention", "stade", "sentiment", "besoin")))
    except Exception:
        todo = 0
    job.update(en_cours=todo > 0, faites=0, total=todo, non_lues=0, busy=None, erreur=None)

    def run():
        try:
            while job["faites"] < job["total"]:
                r = learning.analyse_pending(limit=1) or {}
                if r.get("busy"):
                    job["busy"] = str(r["busy"])[:200]
                    break
                if not r.get("analysed"):  # the model could not read the next one: it stays pending, tried again next time
                    job["non_lues"] = job["total"] - job["faites"]
                    break
                job["faites"] += 1
        except Exception as e:  # never a trace for the agent de l'AFI: the reason, in a word
            job["erreur"] = type(e).__name__
        finally:
            job["en_cours"] = False

    if job["en_cours"]:
        threading.Thread(target=run, name="analyses", daemon=True).start()
    return dict(job)


@afi.get("/analyses/etat")
def etat_analyses(request: Request) -> dict:
    return dict(_job(request.app))



# ---- settings page (story 104, BNF10) -------------------------------------------------------------------------------

@afi.get("/reglages")
def reglages():
    from dalila import settings

    return {"valeurs": settings.effective(), "choix": {**settings.CHOICES, "langs_active": settings.LANGS},
            "note": "Le modèle principal et le juge sont lus par le client du modèle du Brain; la voix et les langues s'appliquent tout de suite."}


@afi.post("/reglages")
def changer_reglages(body: dict):
    from dalila import settings

    try:
        settings.validate(body)
    except ValueError as e:
        raise HTTPException(422, str(e))
    for k, v in body.items():
        settings.set(k, v)
    return {"valeurs": settings.effective()}


@afi.get("/conversations/{session}")
def conversation(session: str) -> dict:
    """One conversation, turn by turn: the visitor's question (anonymised, from the learning store), Dalila's answer (anonymised, kept by
    /carte/chatbot), the steps she took, whether she understood, and the visitor's rating and comment."""
    import json
    from contextlib import closing

    from dalila.learning import store

    from .chatbot import _answers_db
    turns = store.rows("SELECT log_id, ts, lang, script, text, understood, rating, commentaire FROM turns WHERE session = ? ORDER BY ts, rowid",
                       (session,))
    if not turns:
        raise HTTPException(404, "conversation introuvable")
    ids = [t["log_id"] for t in turns]
    with closing(_answers_db()) as con:
        ans = {r[0]: r for r in con.execute(f"SELECT log_id, texte, etapes, source FROM reponses WHERE log_id IN ({','.join('?' * len(ids))})", ids)}
    tours = []
    for t in turns:
        a = ans.get(t["log_id"])
        tours.append({"log_id": t["log_id"], "quand": t["ts"], "langue": t["lang"], "ecriture": t["script"], "question": t["text"],
                      "compris": bool(t["understood"]), "avis": t["rating"], "commentaire": t["commentaire"],
                      "reponse": a[1] if a else None, "etapes": json.loads(a[2]) if a and a[2] else [], "source": a[3] if a else None})
    return {"session": session, "tours": tours}
