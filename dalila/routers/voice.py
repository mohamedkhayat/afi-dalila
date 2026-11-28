"""Voice routes. Consent first (BNF8): no audio is processed without `X-Voice-Consent: 1`, which the widget sends once the
visitor has agreed, once per session. Audio is handled in memory and never kept. A failing engine answers 503 with a text
message, so the visitor always gets the written answer (BNF4, BNF7)."""
from __future__ import annotations

import base64
import json
import logging
import os
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, Header, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import tools
from ..voice import VoiceUnavailable, engine, speakable, text_lang, voice_lang

router = APIRouter(prefix="/voix")
log = logging.getLogger("dalila.voice")
STT_BUDGET_S = 4.0
MAX_AUDIO_BYTES = 8 * 1024 * 1024


def _script(text: str) -> str:
    """The Brain's script detection: latin, arabic, arabizi or mixed (tags ignored)."""
    from dalila.agent.lang import detect

    return detect(text)[1]


def _to_arabic(text: str) -> str:
    """The Brain's `arabizi_to_arabic` (contract v2): rules and lexicon shared with the editor's translit.mjs."""
    from dalila.agent.script import arabizi_to_arabic

    return arabizi_to_arabic(text)


class SpeakIn(BaseModel):
    texte: str = Field(min_length=1, max_length=4000)
    lang: str = "auto"      # "auto": from the text's script (the answer's language, not the interface's)
    ui_lang: str = "fr"     # language of the notice shown to the visitor


def _down(detail: str) -> JSONResponse:
    return JSONResponse(status_code=503, content={"erreur": "voix_indisponible", "message": "La voix est indisponible, la réponse reste disponible en texte.", "detail": detail})


@router.get("/etat")
def state():
    return {"consentement": "à demander une fois par session", "audio_conserve": False, "budget_stt_s": STT_BUDGET_S}


@router.post("/stt")
async def stt(request: Request, audio: UploadFile = File(...), lang: str | None = Form(default=None), x_voice_consent: str | None = Header(default=None)):
    if x_voice_consent != "1":
        return JSONResponse(status_code=403, content={"erreur": "consentement_requis", "message": "Le consentement du visiteur est requis avant d'ouvrir le micro."})
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if not data or len(data) > MAX_AUDIO_BYTES:
        return JSONResponse(status_code=422, content={"erreur": "audio_invalide", "message": "Audio vide ou trop long."})
    t0 = time.perf_counter()
    try:
        tr = await run_in_threadpool((request.app.state.stt or engine("stt")).transcribe, data, lang)
    except VoiceUnavailable as e:
        return _down(str(e))
    took = round(time.perf_counter() - t0, 2)
    log.info("stt: %s, langue %s, %.2f s, %d octets", tr.modele, tr.lang, took, len(data))  # the decision, never the words
    debug = os.environ.get("AFI_STT_DEBUG_DIR")
    if debug:  # team tests only, opt-in on this machine: keep the recording to calibrate the engines; never on by default (BNF8)
        d = Path(debug)
        d.mkdir(parents=True, exist_ok=True)
        stem = time.strftime("%H%M%S") + "-" + uuid.uuid4().hex[:6]
        (d / f"{stem}.webm").write_bytes(data)
        (d / f"{stem}.json").write_text(json.dumps({"texte": tr.texte, "lang": tr.lang, "modele": tr.modele, "secondes": took, "indice": lang},
                                                   ensure_ascii=False), encoding="utf-8")
    return {"texte": tr.texte, "lang": tr.lang, "modele": tr.modele, "duree_traitement_s": took, "dans_le_budget": took <= STT_BUDGET_S, "modifiable": True}


@router.post("/tts")
async def tts(body: SpeakIn, request: Request):
    texte = body.texte
    if body.lang in ("auto", "tn", "dz", "ly") and _script(texte) == "arabizi":
        texte, lang = _to_arabic(texte), "tn"  # story 108: derja in Latin letters is read from its Arabic-letter version
    else:
        lang = text_lang(texte, body.ui_lang) if body.lang == "auto" else body.lang
    vlang, notice = voice_lang(lang, body.ui_lang)
    names = {r["zone_id"]: r["nom"] for r in tools.conn().execute("SELECT zone_id, nom FROM zones")}
    spoken = speakable(texte, lang, names)
    if not spoken:
        return _down("nothing to read")
    try:
        wav = await run_in_threadpool((request.app.state.tts or engine("tts")).synthesize, spoken, lang)
    except VoiceUnavailable as e:
        return _down(str(e))
    return {"audio_wav_base64": base64.b64encode(wav).decode("ascii"), "voix": vlang, "avis": notice, "texte_lu": spoken}
