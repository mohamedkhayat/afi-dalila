"""Story 104 / seam 4: the administrator chooses engines and languages from a page, without changing code."""
import base64
import io
import wave

from fastapi.testclient import TestClient

from dalila.api import create_app


def test_settings_page_reads_and_writes(make_client):
    c = make_client()
    d = c.get("/agent-afi/reglages").json()
    assert {"llm_main", "llm_judge", "stt", "tts", "langs_active"} <= set(d["valeurs"]) and d["choix"]["tts"]
    r = c.post("/agent-afi/reglages", json={"tts": "fake", "langs_active": ["fr", "ar", "tn"]})
    assert r.status_code == 200 and c.get("/agent-afi/reglages").json()["valeurs"]["langs_active"] == ["fr", "ar", "tn"]


def test_an_unknown_setting_or_value_is_refused(make_client):
    c = make_client()
    assert c.post("/agent-afi/reglages", json={"rm -rf": 1}).status_code == 422
    assert c.post("/agent-afi/reglages", json={"tts": "cloud-voice"}).status_code == 422
    assert c.post("/agent-afi/reglages", json={"langs_active": ["fr", "klingon"]}).status_code == 422


def test_the_settings_page_is_closed_without_the_token(conn, monkeypatch):
    monkeypatch.delenv("AFI_AGENT_TOKEN", raising=False)
    c = TestClient(create_app(conn=conn, refresh_sources=False))
    assert c.get("/agent-afi/reglages").status_code == 401 and c.post("/agent-afi/reglages", json={"tts": "fake"}).status_code == 401


def test_a_settings_change_swaps_the_voice_engine_with_no_code_change(conn, monkeypatch):
    from dalila import settings

    monkeypatch.delenv("AFI_VOICE_FAKE", raising=False)
    c = TestClient(create_app(conn=conn, refresh_sources=False), headers={"X-Agent-Token": "test-token"})
    settings.set("tts", "fake")
    body = c.post("/voix/tts", json={"texte": "Bonjour", "lang": "fr"}).json()
    wav = wave.open(io.BytesIO(base64.b64decode(body["audio_wav_base64"])))
    assert wav.getnframes() > 0  # the fake engine answered: no Piper voice was needed
    settings.set("tts", "off")
    assert c.post("/voix/tts", json={"texte": "Bonjour", "lang": "fr"}).status_code == 503  # off: the text answer stays


def test_the_widget_offers_only_the_active_languages(make_client):
    c = make_client()
    c.post("/agent-afi/reglages", json={"langs_active": ["fr", "ar"]})
    assert c.get("/api/langues").json() == ["fr", "ar"]
