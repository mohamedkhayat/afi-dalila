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
