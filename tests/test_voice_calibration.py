"""Voice calibration: the visitor reads one known sentence per language they will speak; the routing thresholds of that session
follow how the engines hear this speaker (measured: a Tunisian's French is heard less surely than a native's, docs/evaluations/stt.md)."""
from dalila.voice import LATIN_LP, LATIN_SURE, LINTO_SURE, MSA_LP, RoutedSTT, calibrate


def s(lang, p, lp=-0.3, linto=0.6, war=-0.8):
    return {"lang": lang, "p": p, "lp": lp, "linto_conf": linto, "war_lp": war}


def test_no_sample_no_change():
    assert calibrate([]) == {}


def test_a_hesitant_french_speaker_lowers_the_latin_bar_for_this_session():
    cal = calibrate([s("fr", {"fr": 0.72, "ar": 0.05}, lp=-0.82)])
    assert cal["latin_sure"] < 0.72 and cal["latin_lp"] < -0.82
    assert cal["latin_sure"] >= 0.5 and cal["latin_lp"] >= -1.2  # never wide open


def test_the_latin_bar_never_drops_to_what_the_same_speakers_derja_reaches():
    cal = calibrate([s("fr", {"fr": 0.72}, lp=-0.82), s("tn", {"ar": 0.3, "fr": 0.7}, lp=-0.9)])
    assert cal["latin_sure"] > 0.7 or cal["latin_lp"] > -0.9  # the derja sample would not pass as French


def test_msa_moves_only_when_a_derja_sample_shows_the_two_apart():
    assert "msa_lp" not in calibrate([s("ar", {"ar": 0.9}, war=-0.6)])  # alone, lowering it would send derja to Whisper
    cal = calibrate([s("ar", {"ar": 0.9}, war=-0.55), s("tn", {"ar": 0.9}, war=-1.0)])
    assert -1.0 < cal["msa_lp"] < -0.55
    assert "msa_lp" not in calibrate([s("ar", {"ar": 0.9}, war=-0.9), s("tn", {"ar": 0.9}, war=-0.6)])  # overlap: keep the default


def test_the_session_thresholds_change_the_route():
    class F:
        def detect(self, pcm):
            return {"ar": 0.01, "fr": 0.72}

        def linto(self, pcm):
            return "نص", 0.5

        def whisper(self, pcm, lang):
            return "Je cherche un terrain"

        def whisper_ar(self, pcm):
            return "", -1.0

        def whisper_lp(self, pcm, lang):
            return "Je cherche un terrain", -0.8

    f = F()
    r = RoutedSTT(detect=f.detect, linto=f.linto, whisper=f.whisper, whisper_ar=f.whisper_ar, whisper_lp=f.whisper_lp, decode=lambda b: b)
    assert r.transcribe(b"x").lang == "tn"  # default bars: 0.72 < 0.8, LinTO
    cal = calibrate([s("fr", {"fr": 0.72}, lp=-0.8)])
    assert r.transcribe(b"x", None, cal=cal).lang == "fr"


def test_defaults_are_the_measured_ones():
    assert (LATIN_SURE, LATIN_LP, LINTO_SURE, MSA_LP) == (0.8, -0.7, 0.95, -0.42)


def test_the_calibration_route_stores_samples_per_session(make_client):
    class Feats:
        def transcribe(self, audio, lang=None, cal=None):
            from dalila.voice import Transcript
            return Transcript("Je cherche", "fr" if (cal or {}).get("latin_sure", 1) < 0.8 else "tn", "fake")

        def features(self, audio, lang):
            return {"lang": lang, "p": {"fr": 0.72, "ar": 0.02}, "lp": -0.8, "linto_conf": 0.5, "war_lp": -1.0, "texte": "Je cherche un terrain"}

    c = make_client(stt=Feats())
    h = {"X-Voice-Consent": "1"}
    assert c.post("/voix/calibrer", data={"lang": "fr"}, files={"audio": ("a.webm", b"xx", "audio/webm")}).status_code == 403
    phrases = c.get("/voix/calibrer").json()["phrases"]
    assert {"fr", "tn", "ar", "en"} <= set(phrases)
    r = c.post("/voix/calibrer", data={"lang": "fr"}, files={"audio": ("a.webm", b"xx", "audio/webm")}, headers=h).json()
    assert r["reconnu"] == "Je cherche un terrain" and r["langues"] == ["fr"]
    assert c.post("/voix/stt", files={"audio": ("a.webm", b"xx", "audio/webm")}, headers=h).json()["lang"] == "fr"
    c.delete("/voix/calibrer")
    assert c.post("/voix/stt", files={"audio": ("a.webm", b"xx", "audio/webm")}, headers=h).json()["lang"] == "tn"
