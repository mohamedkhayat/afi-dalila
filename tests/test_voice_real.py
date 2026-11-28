"""Seam 3 with the real engines: Piper speaks, faster-whisper listens back. Slow and needs the models (voices/ and the
Whisper downloads), so it runs only with AFI_VOICE_REAL=1:  AFI_VOICE_REAL=1 uv run pytest tests/test_voice_real.py"""
import os
import time

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("AFI_VOICE_REAL") != "1", reason="real voice engines: set AFI_VOICE_REAL=1")


@pytest.fixture(scope="module")
def engines():
    from dalila.voice import FasterWhisperSTT, PiperTTS

    stt = FasterWhisperSTT()
    return PiperTTS("voices"), stt


@pytest.mark.parametrize("lang,text,words", [
    ("fr", "Le lot de 3 000 m² est à 12 km du port.", ["lot", "port"]),
    ("tn", "القطعة قريبة من الميناء", ["الميناء"]),
    ("en", "The industrial lot is close to the port.", ["industrial", "port"]),  # « lot » alone is heard as « love »: a real limit of small
])
def test_spoken_answer_is_understood_back_within_the_budget(engines, lang, text, words):
    from dalila.voice import speakable

    tts, stt = engines
    audio = tts.synthesize(speakable(text, lang), lang)
    stt.transcribe(audio)  # load the models before timing
    t0 = time.perf_counter()
    heard = stt.transcribe(audio)
    took = time.perf_counter() - t0
    assert all(w in heard.texte.lower() for w in words), heard.texte
    assert took <= 4.0, f"STT took {took:.2f}s (BNF3: 4 s)"
