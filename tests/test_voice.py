"""Seam 3: voice routes. Engines are fakes; the contract is consent, budget, text fallback, spelled-out figures."""
import base64
import io
import wave

from dalila.voice import FailingEngine, FakeSTT, FakeTTS, speakable, voice_lang

CONSENT = {"X-Voice-Consent": "1"}


def post_audio(client, data=b"x", headers=CONSENT, **form):
    return client.post("/voix/stt", files={"audio": ("a.webm", io.BytesIO(data), "audio/webm")}, data=form, headers=headers)


def test_stt_requires_the_visitors_consent(make_client):
    r = post_audio(make_client(stt=FakeSTT()), headers={})
    assert r.status_code == 403 and r.json()["erreur"] == "consentement_requis"


def test_stt_returns_an_editable_transcript_within_the_budget(make_client):
    r = post_audio(make_client(stt=FakeSTT()), "n7eb terrain f Sfax".encode(), lang="tn")
    body = r.json()
    assert r.status_code == 200 and body["texte"] == "n7eb terrain f Sfax" and body["modifiable"] and body["dans_le_budget"]
    assert body["duree_traitement_s"] <= 4


def test_stt_derja_in_arabic_script_comes_back_intact(make_client):
    text = "نحب أرض باش نحل معصرة زيت قريب من نابل"
    assert post_audio(make_client(stt=FakeSTT()), text.encode()).json()["texte"] == text


def test_a_failing_stt_gives_a_text_message_not_a_raw_error(make_client):
    r = post_audio(make_client(stt=FailingEngine()))
    assert r.status_code == 503 and r.json()["erreur"] == "voix_indisponible" and "texte" in r.json()["message"]
    assert "Traceback" not in r.text


def test_empty_audio_is_refused(make_client):
    assert post_audio(make_client(stt=FakeSTT()), b"").status_code == 422


def test_tts_returns_playable_audio_and_the_text_that_was_read(make_client):
    r = make_client(tts=FakeTTS()).post("/voix/tts", json={"texte": "Le lot [[LOT:990001-01]] fait 3 000 m².", "lang": "fr"})
    body = r.json()
    wav = wave.open(io.BytesIO(base64.b64decode(body["audio_wav_base64"])))
    assert wav.getnframes() > 0 and body["voix"] == "fr" and body["avis"] is None
    assert "trois mille mètres carrés" in body["texte_lu"] and "[[" not in body["texte_lu"]


def test_a_zone_tag_is_read_as_the_zones_name(make_client):
    body = make_client(tts=FakeTTS()).post("/voix/tts", json={"texte": "Voici [[ZONE:990001]].", "lang": "fr"}).json()
    assert "ZI Korba" in body["texte_lu"]


def test_dialects_are_read_with_the_arabic_voice_and_a_notice(make_client):
    body = make_client(tts=FakeTTS()).post("/voix/tts", json={"texte": "مرحبا", "lang": "tn"}).json()
    assert body["voix"] == "ar" and body["avis"] == "lu en arabe standard"
    assert voice_lang("en") == ("en", None) and voice_lang("ly")[0] == "ar"


def test_a_failing_tts_leaves_the_text_answer(make_client):
    r = make_client(tts=FailingEngine()).post("/voix/tts", json={"texte": "bonjour", "lang": "fr"})
    assert r.status_code == 503 and r.json()["erreur"] == "voix_indisponible"


def test_figures_and_units_are_spelled_out_per_language():
    assert speakable("3 000 m²", "fr") == "trois mille mètres carrés"
    assert speakable("98 DT", "fr") == "quatre-vingt-dix-huit dinars"
    assert speakable("3000 m²", "en") == "three thousand square metres"
    assert "Quadratmeter" in speakable("3000 m²", "de") and "metrekare" in speakable("3000 m²", "tr")
    assert "متر مربع" in speakable("3000 m²", "ar") and not any(ch.isdigit() for ch in speakable("3000 m²", "ar"))
    assert speakable("à 25 km", "fr") == "à vingt-cinq kilomètres"


def test_decimals_are_spoken_digit_by_digit(make_client):
    assert "virgule" in speakable("12,5 km", "fr")


def test_audio_is_never_written_to_disk(make_client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    post_audio(make_client(stt=FakeSTT()), b"bonjour")
    assert list(tmp_path.iterdir()) == []


def test_an_arabic_script_answer_is_read_with_the_arabic_voice_whatever_the_interface(make_client):
    body = make_client(tts=FakeTTS()).post("/voix/tts", json={"texte": "نعم، المنطقة متاحة", "lang": "auto", "ui_lang": "fr"}).json()
    assert body["voix"] == "ar" and body["avis"] == "lu en arabe standard"


def test_the_notice_follows_the_interface_language(make_client):
    body = make_client(tts=FakeTTS()).post("/voix/tts", json={"texte": "شنوة تحب", "lang": "tn", "ui_lang": "en"}).json()
    assert body["avis"] == "read in Modern Standard Arabic"


def test_a_latin_answer_in_auto_mode_uses_the_interface_language(make_client):
    body = make_client(tts=FakeTTS()).post("/voix/tts", json={"texte": "Hello there", "lang": "auto", "ui_lang": "en"}).json()
    assert body["voix"] == "en" and body["avis"] is None


def test_dictation_without_a_language_lets_the_engine_detect_it(make_client):
    r = post_audio(make_client(stt=FakeSTT(lang="tn")), "n7eb terrain".encode())
    assert r.json()["lang"] == "tn"


def test_a_unit_without_a_number_is_spelled_out_too():
    assert speakable("35 DT le m²", "fr") == "trente-cinq dinars le mètre carré"
    assert speakable("prix par m²", "en") == "prix par square metre"


def test_debug_mode_keeps_the_teams_recordings_only_when_asked(make_client, tmp_path, monkeypatch, caplog):
    import json as _json
    import logging

    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.INFO, logger="dalila.voice")
    post_audio(make_client(stt=FakeSTT()), "n7eb ard".encode())
    assert list(tmp_path.iterdir()) == []  # default: nothing kept (BNF8)
    assert any("stt" in r.message and "fake" in r.message for r in caplog.records)  # the decision is logged, not the words
    assert not any("n7eb" in r.message for r in caplog.records)
    monkeypatch.setenv("AFI_STT_DEBUG_DIR", str(tmp_path / "dbg"))
    post_audio(make_client(stt=FakeSTT()), "n7eb ard".encode())
    files = sorted(p.name for p in (tmp_path / "dbg").iterdir())
    assert len(files) == 2 and files[0].endswith(".json") and files[1].endswith(".webm")
    meta = _json.loads((tmp_path / "dbg" / files[0]).read_text(encoding="utf-8"))
    assert meta["texte"] == "n7eb ard" and meta["modele"] == "fake"
