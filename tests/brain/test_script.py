"""arabizi_to_arabic keeps the rules and lexicon of dalila/eval/translit.mjs: the shared word pairs must come out equal."""
import json
from pathlib import Path

from dalila.agent.script import arabizi_to_arabic, candidates

PAIRS = json.loads((Path(__file__).resolve().parents[2] / "dalila" / "eval" / "translit_pairs.json").read_text(encoding="utf8"))


def test_every_shared_pair_matches_the_js_engine():
    for word, expected in PAIRS.items():
        assert candidates(word) == expected, word


def test_sentence_in_arabic_letters_other_words_unchanged():
    assert arabizi_to_arabic("n7eb ard f Korba bech ma3sra") .startswith("نحب أرض في ")
    assert arabizi_to_arabic("n7eb ard f Korba bech ma3sra").endswith("باش معصرة")
    assert arabizi_to_arabic("AFI 3000 m² développement, ZDR!") == "AFI 3000 m² développement, ZDR!"
    assert arabizi_to_arabic("") == ""
    assert arabizi_to_arabic("نحب ard") == "نحب أرض"
