"""Speech to text, language first (the user's design): detect among Dalila's languages, then the engine that fits.
Derja (and derja mixed with French or English) goes to LinTO; Modern Standard Arabic to Whisper in Arabic; French, English,
German, Turkish to Whisper. MSA and derja both sound Arabic to Whisper's detection: each engine's own confidence tells them
apart (docs/evaluations/stt.md, « MSA or derja »)."""
from dalila.voice import RoutedSTT


class Fake:
    def __init__(self, probs, linto="", whisper="", linto_conf=1.0, ar="", ar_lp=-1.0, w_lp=-0.3):
        self.probs, self.linto_text, self.whisper_text, self.calls = probs, linto, whisper, []
        self.linto_conf, self.ar_text, self.ar_lp, self.w_lp = linto_conf, ar, ar_lp, w_lp

    def detect(self, pcm):
        self.calls.append("detect")
        return self.probs

    def linto(self, pcm):
        self.calls.append("linto")
        return self.linto_text, self.linto_conf

    def whisper(self, pcm, lang):
        self.calls.append(f"whisper:{lang}")
        return self.whisper_text

    def whisper_ar(self, pcm):
        self.calls.append("whisper_ar")
        return self.ar_text, self.ar_lp

    def whisper_lp(self, pcm, lang):
        self.calls.append(f"whisper_lp:{lang}")
        return self.whisper_text, self.w_lp


def stt(f):
    return RoutedSTT(detect=f.detect, linto=f.linto, whisper=f.whisper, whisper_ar=f.whisper_ar, whisper_lp=f.whisper_lp, decode=lambda b: b)


def test_derja_linto_is_sure_of_stays_with_linto_without_waiting_for_whisper():
    import threading

    release = threading.Event()  # Whisper's Arabic pass runs alongside LinTO (CPU time, docs/evaluations/stt.md); never awaited here
    f = Fake({"ar": 0.62, "fr": 0.3}, linto="نحب أرض في نابل", linto_conf=0.99)
    f.whisper_ar = lambda pcm: (release.wait(5), ("", 0.0))[1]
    try:
        t = stt(f).transcribe(b"x")
    finally:
        release.set()
    assert t.texte == "نحب أرض في نابل" and t.lang == "tn" and "linto" in t.modele


def test_standard_arabic_whisper_is_sure_of_goes_to_whisper():
    f = Fake({"ar": 0.99}, linto="يا صاحب مصنع دخان", linto_conf=0.78, ar="يتصاعد من المصنع دخان أبيض", ar_lp=-0.19)
    t = stt(f).transcribe(b"x")
    assert t.texte == "يتصاعد من المصنع دخان أبيض" and t.lang == "ar" and "whisper" in t.modele
    assert sorted(f.calls) == ["detect", "linto", "whisper_ar"]


def test_a_failing_arabic_pass_is_voice_unavailable():
    import pytest

    from dalila.voice import VoiceUnavailable

    f = Fake({"ar": 0.99}, linto_conf=0.5)
    f.whisper_ar = lambda pcm: 1 / 0
    with pytest.raises(VoiceUnavailable):
        stt(f).transcribe(b"x")


def test_arabic_neither_engine_is_sure_of_is_derja():
    f = Fake({"ar": 0.95}, linto="لبيت هذي ياسر صغيرة", linto_conf=0.88, ar="البيت هذه سر صغيرة", ar_lp=-0.5)
    t = stt(f).transcribe(b"x")
    assert t.texte == "لبيت هذي ياسر صغيرة" and t.lang == "tn"


def test_the_thresholds_measured_on_fleurs_and_linto_clips():
    # the least sure MSA clip (Whisper -0.413) and the surest MSA clip for LinTO (0.926) still go to Whisper
    assert stt(Fake({"ar": 0.98}, linto_conf=0.926, ar="نص", ar_lp=-0.413)).transcribe(b"x").lang == "ar"
    # LinTO this sure is derja even when Whisper reads the clip confidently (short derja clips)
    assert stt(Fake({"ar": 0.98}, linto_conf=0.996, ar="نص", ar_lp=-0.26)).transcribe(b"x").lang == "tn"


def test_a_small_chance_of_arabic_still_gets_the_arabic_check():
    f = Fake({"ar": 0.06, "fr": 0.9}, linto="des situations مختلفين و شوفوا رواحكم", linto_conf=0.97)
    assert stt(f).transcribe(b"x").lang == "tn"


def test_french_heard_as_derja_mixed_with_french_stays_with_linto():
    f = Fake({"ar": 0.01, "fr": 0.95}, linto="لرواحنا c'est une relation لي ما يراوهاش", whisper="c'est une relation", w_lp=-0.84)  # Whisper unsure of its French
    t = stt(f).transcribe(b"x")
    assert t.texte.startswith("لرواحنا") and t.lang == "tn"


def test_plain_french_goes_to_whisper():
    f = Fake({"ar": 0.0, "fr": 0.97}, linto="بونجور je voudrais vous de trente mille", whisper="Bonjour, je voudrais un lot de trois mille mètres carrés.")
    t = stt(f).transcribe(b"x")
    assert t.texte.startswith("Bonjour, je voudrais") and t.lang == "fr" and "whisper" in t.modele


def test_german_and_turkish_go_straight_to_whisper():
    for lang in ("de", "tr"):
        f = Fake({lang: 0.9, "ar": 0.0}, whisper="Satz")
        t = stt(f).transcribe(b"x")
        assert t.lang == lang and f.calls == ["detect", f"whisper:{lang}"]


def test_a_language_outside_dalilas_is_most_likely_derja():
    f = Fake({"ar": 0.0, "fr": 0.01, "en": 0.01}, linto="ما فماش صابون")  # Whisper thought Dutch or Persian
    assert stt(f).transcribe(b"x").lang == "tn"


def test_a_tunisian_interface_means_derja():
    f = Fake({"ar": 0.02, "fr": 0.9}, linto="je voudrais", whisper="Je voudrais", linto_conf=0.5, ar_lp=-0.1)
    assert stt(f).transcribe(b"x", "tn").lang == "tn" and "whisper_ar" not in f.calls


def test_an_arabic_interface_does_not_force_linto():
    f = Fake({"ar": 0.9}, linto="نص لينتو", linto_conf=0.75, ar="أريد أرضا في نابل", ar_lp=-0.2)
    t = stt(f).transcribe(b"x", "ar")
    assert t.lang == "ar" and t.texte == "أريد أرضا في نابل"


def test_french_or_english_heard_with_certainty_goes_to_whisper_without_asking_linto():
    f = Fake({"ar": 0.0, "en": 0.999}, linto="و الله هاو مكش are costing لسانس", whisper="Hello, how much does a lot cost in Sousse?")
    t = stt(f).transcribe(b"x")
    assert t.lang == "en" and t.texte.startswith("Hello") and "linto" not in f.calls


def test_linto_and_whispers_arabic_pass_run_at_the_same_time():
    import threading

    started, seen = threading.Event(), []
    f = Fake({"ar": 0.99}, linto="نص", linto_conf=0.7, ar="نص فصيح", ar_lp=-0.2)
    f.whisper_ar = lambda pcm: (started.set(), ("نص فصيح", -0.2))[1]
    f.linto = lambda pcm: (seen.append(started.wait(2)), ("نص", 0.7))[1]
    assert stt(f).transcribe(b"x").lang == "ar" and seen == [True]


def test_background_arabic_passes_are_bounded_and_slots_come_back():
    """Many dictations at once never queue unread Whisper work: with no free slot the pass runs in turn, only if needed."""
    import dalila.voice as v
    held = [v._SLOTS.acquire(blocking=False) for _ in range(2)]
    try:
        calls = []
        s = v.RoutedSTT.__new__(v.RoutedSTT)
        s.linto = lambda pcm: ("نحب أرض", 0.99)
        s.whisper_ar = lambda pcm: calls.append(1) or ("x", -1.0)
        assert s._arabic(b"\0\0", 0.9).lang == "tn" and calls == []  # no slot, LinTO sure: Whisper never runs
    finally:
        for h in held:
            if h:
                v._SLOTS.release()
    for _ in range(5):  # slots come back after sure-LinTO answers (cancelled or finished passes)
        s._arabic(b"\0\0", 0.9)
    import time
    time.sleep(0.2)
    assert v._SLOTS.acquire(blocking=False) and v._SLOTS.acquire(blocking=False)
    v._SLOTS.release(); v._SLOTS.release()


# ---- measured on the team's own recordings (Tunisians speaking French and English, docs/evaluations/stt.md « Real voices ») ----------

def test_a_tunisian_speaking_french_goes_to_whisper_when_its_french_is_confident():
    # fr-01: French 0.94 sure, Whisper's words at -0.46: it is French, not derja (LinTO turned it into Arabic letters)
    f = Fake({"ar": 0.005, "fr": 0.94}, linto="ريشارش دو صفاقس", whisper="Je cherche un terrain industriel près de Sfax.", w_lp=-0.46)
    t = stt(f).transcribe(b"x")
    assert t.lang == "fr" and t.texte.startswith("Je cherche") and "linto" not in f.calls


def test_an_unsure_latin_language_still_falls_back_to_linto():
    f = Fake({"ar": 0.01, "en": 0.7}, linto="هاو مكش", whisper="How much", w_lp=-0.5)  # below 0.8: derja mixed with English is possible
    assert stt(f).transcribe(b"x").lang == "tn"


# QA 29/11: a Tunisian speaker's plain French was heard as Arabic (0.80, 0.93) and written by LinTO in Arabic letters
def test_french_heard_as_arabic_that_no_arabic_engine_is_sure_of_is_tried_in_french():
    f = Fake({"ar": 0.80, "fr": 0.18}, linto="جي شارش ان تيران", linto_conf=0.83, ar="جي شرش", ar_lp=-0.61,
             whisper="Je cherche un terrain près de Sfax", w_lp=-0.35)
    t = stt(f).transcribe(b"x")
    assert t.lang == "fr" and t.texte == "Je cherche un terrain près de Sfax"


def test_derja_whose_french_reading_is_unsure_stays_derja():
    f = Fake({"ar": 0.80, "fr": 0.18}, linto="نحب أرض قريبة من البحر", linto_conf=0.83, ar="نحب ارض", ar_lp=-0.61,
             whisper="Nhab ard qriba", w_lp=-0.95)  # derja read as French: Whisper unsure of its words (-0.84..-1.0 measured)
    t = stt(f).transcribe(b"x")
    assert t.lang == "tn" and t.texte == "نحب أرض قريبة من البحر"


def test_arabic_with_no_chance_of_french_is_not_tried_in_french():
    f = Fake({"ar": 0.99, "fr": 0.005}, linto="نحب أرض", linto_conf=0.83, ar="نحب ارض", ar_lp=-0.61, w_lp=-0.2)
    stt(f).transcribe(b"x")
    assert not any(c.startswith("whisper_lp") for c in f.calls)


def test_french_only_fairly_likely_but_whose_words_whisper_is_very_sure_of_is_french():
    # QA 29/11, 07:14: « Je cherche un lot de 3000 m2 près d'un port… » heard as French 0.73 only; Whisper's words at -0.25 (derja mixed
    # with French: -0.84 to -1.0), yet LinTO wrote « je change آمنه … بوسيبل »
    f = Fake({"ar": 0.02, "fr": 0.73}, linto="je change آمنه قبور للمواطنين بوسيبل", whisper="Je cherche un lot de 3000 m2 près d'un port", w_lp=-0.25)
    t = stt(f).transcribe(b"x")
    assert t.lang == "fr" and t.texte.startswith("Je cherche") and "linto" not in f.calls
