"""The Tunisian voice (BF8, demo only): XTTS-v2 fine-tuned on derja reads `tn` answers when `AFI_TTS_TN=xtts`; anything else,
or a failing XTTS, keeps the Piper Arabic voice with its notice (BNF4). No model is loaded here: XTTS is a fake."""
import base64
import io
import wave

import numpy as np
import pytest

from dalila import voice
from dalila.voice import FakeTTS, VoiceUnavailable, XttsTunisianTTS, split_for_tts


class FakeXtts:
    """The two calls the engine makes on a loaded XTTS model."""

    def __init__(self):
        self.latents_calls, self.chunks = 0, []

    def get_conditioning_latents(self, audio_path):
        self.latents_calls += 1
        return "gpt", "speaker"

    def inference(self, text, language, gpt_cond_latent, speaker_embedding, **kw):
        assert language == "ar" and (gpt_cond_latent, speaker_embedding) == ("gpt", "speaker")
        self.chunks.append(text)
        return {"wav": np.full(2400, 0.5, dtype=np.float32)}


class FailingXtts:
    def synthesize(self, text, lang):
        raise VoiceUnavailable("xtts down")


def frames(b64: str) -> wave.Wave_read:
    return wave.open(io.BytesIO(base64.b64decode(b64)))


def test_the_tunisian_voice_reads_tn_without_the_msa_notice(make_client):
    client = make_client(tts=FakeTTS())
    client.app.state.tts_tn = XttsTunisianTTS(model=FakeXtts(), speaker_wav="ref.wav")
    body = client.post("/voix/tts", json={"texte": "نحب أرض قريب من نابل", "lang": "tn"}).json()
    assert body["voix"] == "tn" and body["avis"] is None
    assert frames(body["audio_wav_base64"]).getframerate() == 24000


def test_a_failing_tunisian_voice_falls_back_to_arabic_with_the_notice(make_client):
    client = make_client(tts=FakeTTS())
    client.app.state.tts_tn = FailingXtts()
    body = client.post("/voix/tts", json={"texte": "نحب أرض", "lang": "tn"}).json()
    assert body["voix"] == "ar" and body["avis"] == "lu en arabe standard"


@pytest.mark.parametrize("lang", ["ar", "dz", "ly", "fr"])
def test_other_languages_never_use_the_tunisian_voice(make_client, lang):
    client = make_client(tts=FakeTTS())
    client.app.state.tts_tn = FailingXtts()  # would 503 or change the voice if it were called
    body = client.post("/voix/tts", json={"texte": "مرحبا" if lang != "fr" else "bonjour", "lang": lang}).json()
    assert body["voix"] == ("fr" if lang == "fr" else "ar")


def test_the_tunisian_voice_is_off_unless_asked(monkeypatch):
    monkeypatch.delenv("AFI_TTS_TN", raising=False)
    assert voice.tn_engine() is None
    monkeypatch.setenv("AFI_TTS_TN", "xtts")
    assert isinstance(voice.tn_engine(), XttsTunisianTTS)


def test_long_answers_are_cut_under_the_xtts_limit_and_joined():
    fake = XttsTunisianTTS(model=FakeXtts(), speaker_wav="ref.wav")
    text = "المنطقة الصناعية في نابل فيها برشا مقاسم متاحة. " * 12
    wav = wave.open(io.BytesIO(fake.synthesize(text, "tn")))
    chunks = fake._model.chunks
    assert len(chunks) > 1 and all(len(c) <= 160 for c in chunks)
    assert wav.getnframes() == 2400 * len(chunks) and wav.getsampwidth() == 2
    assert fake._model.latents_calls == 1  # the speaker is computed once
    fake.synthesize("باهي", "tn")
    assert fake._model.latents_calls == 1


def test_split_keeps_every_word():
    text = "كلمة " * 100 + "؟ وبعد. آخر"
    parts = split_for_tts(text, 50)
    assert all(len(p) <= 50 for p in parts) and " ".join(parts).split() == text.split()


def test_a_missing_model_is_a_voice_unavailable_never_a_raw_error(tmp_path):
    eng = XttsTunisianTTS(model_dir=str(tmp_path / "absent"), speaker_wav=str(tmp_path / "ref.wav"))
    with pytest.raises(VoiceUnavailable):
        eng.synthesize("باهي", "tn")
