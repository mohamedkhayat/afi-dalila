"""Seam 3, story 108: an arabizi answer is spoken from its Arabic-letter version (the engine receives Arabic letters)."""
import re

import pytest

from dalila.voice import FakeTTS
from dalila.voice.arabizi import arabizi_to_arabic

PAIRS = [("n7eb", "نحب"), ("bech", "باش"), ("barcha", "برشا"), ("3andi", "عندي"), ("9rib", "قريب"), ("ma3sra", "معصرة"), ("f", "في")]


@pytest.mark.parametrize("latin,arabic", PAIRS)
def test_the_same_word_pairs_as_the_editor(latin, arabic):
    assert arabizi_to_arabic(latin) == arabic


def test_other_words_are_left_as_they_are():
    assert arabizi_to_arabic("AFI 3000 m² ZDR") == "AFI 3000 m² ZDR"
    assert arabizi_to_arabic("n7eb, bech!") == "نحب، باش!".replace("،", ",")


class Spy(FakeTTS):
    def __init__(self):
        self.seen = []

    def synthesize(self, text, lang):
        self.seen.append((text, lang))
        return super().synthesize(text, lang)


def test_an_arabizi_answer_reaches_the_voice_engine_in_arabic_letters(make_client):
    spy = Spy()
    body = make_client(tts=spy).post("/voix/tts", json={"texte": "Fama barcha lots f Nabeul, ama el ma3sra mamnou3a f Korba.", "lang": "auto", "ui_lang": "fr"}).json()
    text, lang = spy.seen[0]
    assert not re.search(r"[A-Za-z]", text) and "معصرة" in text
    assert body["voix"] == "ar" and body["avis"] == "lu en arabe standard"


def test_a_french_answer_is_not_converted(make_client):
    spy = Spy()
    make_client(tts=spy).post("/voix/tts", json={"texte": "Le lot est disponible à Korba.", "lang": "auto", "ui_lang": "fr"})
    assert spy.seen[0][0].startswith("Le lot est disponible")
