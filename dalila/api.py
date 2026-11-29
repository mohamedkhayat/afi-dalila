"""The Dalila HTTP service: `POST /carte/chatbot` (the brief's contract), the map routes, the agent de l'AFI routes, voice.

    uv run uvicorn dalila.api:create_app --factory --port 8000   # reads dalila.db (AFI_DB_PATH); AFI_DB_FIXTURE=1 serves the invented demo data
"""
from __future__ import annotations

import asyncio
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import api_support, db, fixtures, sources, tools
from .routers import agent_afi, chatbot, depot, map as map_routes, promoteur, voice as voice_routes

FRONT_DIST = Path(__file__).resolve().parent.parent / "front" / "dist"
REREAD_EVERY_S = 6 * 3600  # sources are re-read at least weekly (BF14); a few times a day is cheap


def _logs() -> None:
    """Dalila's own decisions (which speech engine, why) in the service's terminal; uvicorn shows only its own by default."""
    import logging

    lg = logging.getLogger("dalila")
    if not lg.handlers:
        h = logging.StreamHandler()
        h.setFormatter(logging.Formatter("DALILA:   %(message)s"))
        lg.addHandler(h)
        lg.setLevel(logging.INFO)


def create_app(conn: sqlite3.Connection | None = None, respond=None, learning=None, stt=None, tts=None, refresh_sources: bool = True) -> FastAPI:
    if conn is None:
        if os.environ.get("AFI_DB_FIXTURE") == "1":
            conn = db.connect(":memory:")
            fixtures.load(conn)
        else:
            conn = db.connect()
            db.init_schema(conn)
    tools.set_connection(conn)
    _logs()
    sources.set_embedder(sources.default_embedder())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(_reread_loop()) if refresh_sources else None
        yield
        if task:
            task.cancel()

    async def _reread_loop() -> None:
        try:  # load the embedding model and index the stored pages now, so no visitor waits for it
            await asyncio.to_thread(sources.search, tools.conn(), "amorce", 1)
        except Exception:
            pass
        only_stale = False  # every source at startup (SPEC « Read at startup »), then only the ones older than a week
        while True:
            try:
                await asyncio.to_thread(sources.refresh, tools.conn(), None, only_stale)
            except Exception:
                pass  # journaled per source; never stops the service
            only_stale = True
            await asyncio.sleep(REREAD_EVERY_S)

    app = FastAPI(title="Dalila", version="0.1.0", lifespan=lifespan)
    app.state.respond = respond or api_support.resolve_respond()
    app.state.learning = learning or api_support.resolve_learning()
    app.state.stt, app.state.tts = stt, tts  # injected engines (tests); otherwise the settings choose, per request
    app.state.trace = {}
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])
    app.include_router(chatbot.router)
    app.include_router(map_routes.router)
    app.include_router(map_routes.etudes)
    app.include_router(agent_afi.router)
    app.include_router(agent_afi.afi)
    app.include_router(voice_routes.router)
    app.include_router(promoteur.router)
    app.include_router(depot.router)
    app.include_router(depot.agent)

    @app.get("/api/health")
    def health():
        return {"ok": True, "zones": tools.conn().execute("SELECT COUNT(*) FROM zones").fetchone()[0]}

    @app.middleware("http")
    async def fresh_front_page(request, call_next):
        response = await call_next(request)
        if request.url.path in ("/", "/index.html"):
            response.headers["Cache-Control"] = "no-cache"  # a new build's bundle names reach the visitor at once
        return response

    if FRONT_DIST.exists():
        app.mount("/", StaticFiles(directory=FRONT_DIST, html=True), name="front")
    return app

