"""Speech to text, language first (the user's design): detect among Dalila's languages, then the engine that fits.
Derja (and derja mixed with French or English) goes to LinTO; French, English, German, Turkish go to Whisper."""
from dalila.voice import RoutedSTT


class Fake:
    def __init__(self, probs, linto="", whisper=""):
        self.probs, self.linto_text, self.whisper_text, self.calls = probs, linto, whisper, []

    def detect(self, pcm):
        self.calls.append("detect")
        return self.probs

    def linto(self, pcm):
        self.calls.append("linto")
        return self.linto_text

    def whisper(self, pcm, lang):
        self.calls.append(f"whisper:{lang}")
        return self.whisper_text


def stt(f):
    return RoutedSTT(detect=f.detect, linto=f.linto, whisper=f.whisper, decode=lambda b: b)


def test_arabic_or_derja_goes_to_linto_only():
    f = Fake({"ar": 0.62, "fr": 0.3}, linto="نحب أرض في نابل")
    t = stt(f).transcribe(b"x")
    assert t.texte == "نحب أرض في نابل" and t.lang == "tn" and "linto" in t.modele and f.calls == ["detect", "linto"]


def test_even_a_small_chance_of_arabic_means_derja():
    f = Fake({"ar": 0.06, "fr": 0.9}, linto="des situations مختلفين و شوفوا رواحكم")
    assert stt(f).transcribe(b"x").lang == "tn"


def test_french_heard_as_derja_mixed_with_french_stays_with_linto():
    f = Fake({"ar": 0.01, "fr": 0.95}, linto="لرواحنا c'est une relation لي ما يراوهاش", whisper="c'est une relation")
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


def test_the_visitors_interface_language_breaks_a_tie_toward_derja():
    f = Fake({"ar": 0.02, "fr": 0.9}, linto="je voudrais", whisper="Je voudrais")
    assert stt(f).transcribe(b"x", "tn").lang == "tn"  # a Tunisian interface: derja first


def test_french_or_english_heard_with_certainty_goes_to_whisper_without_asking_linto():
    f = Fake({"ar": 0.0, "en": 0.999}, linto="و الله هاو مكش are costing لسانس", whisper="Hello, how much does a lot cost in Sousse?")
    t = stt(f).transcribe(b"x")
    assert t.lang == "en" and t.texte.startswith("Hello") and "linto" not in f.calls
