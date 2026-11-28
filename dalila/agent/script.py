"""Arabizi to Arabic letters, by rules and a small lexicon, so speech never waits on the GPU.

Same rules and lexicon as `dalila/eval/translit.mjs`; `translit_pairs.json` keeps the two equal (tests/brain/test_script.py, translit.test.mjs).
"""
from __future__ import annotations

import re

DIGITS = {"2": "ء", "3": "ع", "5": "خ", "7": "ح", "8": "غ", "9": "ق"}
DIGRAPHS = {"ch": "ش", "sh": "ش", "gh": "غ", "kh": "خ", "th": "ث", "dh": "ذ"}
LETTERS = {"b": "ب", "t": "ت", "j": "ج", "d": "د", "r": "ر", "z": "ز", "s": "س", "f": "ف", "q": "ق", "k": "ك", "l": "ل", "m": "م", "n": "ن", "h": "ه",
           "w": "و", "y": "ي", "g": "ڨ", "p": "ب", "v": "ف", "c": "ك", "x": "كس"}
BUILTIN = {
    'n7eb': 'نحب', 'nheb': 'نحب', 'n7ib': 'نحب', 't7eb': 'تحب', 'bech': 'باش', 'bch': 'باش', 'bach': 'باش', 'barcha': 'برشا', 'barsha': 'برشا',
    'f': 'في', 'fi': 'في', 'men': 'من', 'mel': 'مل', 'mn': 'من', 'el': 'ال', 'l': 'ل', 'w': 'و', 'wa': 'و', '3andi': 'عندي', '3and': 'عند',
    'ard': 'أرض', '9at3a': 'قطعة', 'chnowa': 'شنوة', 'chnoua': 'شنوة', 'chniya': 'شنية', 'kifech': 'كيفاش', 'kifach': 'كيفاش', 'wa9tech':
    'وقتاش', 'fama': 'فما', 'famma': 'فما', 'mouch': 'موش', 'mich': 'ميش', 'moch': 'موش', 'ama': 'أما', '3la': 'على', '3ala': 'على', 'lel':
    'لل', 'mta3': 'متاع', 'mte3': 'متاع', 'ena': 'أنا', 'ana': 'أنا', 'enti': 'إنتي', 'inti': 'إنتي', 'howa': 'هو', 'hiya': 'هي', '9rib':
    'قريب', 'b3id': 'بعيد', 'zit': 'زيت', 'ma3sra': 'معصرة', 'kridi': 'كريدي', 'bank': 'بنك', 'nlawej': 'نلوج', 'na3mel': 'نعمل', 'nahel':
    'نحل', 'n7el': 'نحل', 'el7a9': 'الحق', 'ya3tik': 'يعطيك', 'sa7a': 'صحة', 'chkoun': 'شكون', 'jiran': 'جيران', '9bal': 'قبل'
}
_WORD = re.compile(r"[\w']+")


def is_arabizi(word: str) -> bool:
    if not re.fullmatch(r"[A-Za-z0-9']+", word) or not re.search(r"[A-Za-z]", word):
        return False  # accents (French) or digits only: leave it
    return not (len(word) >= 2 and word == word.upper() and not re.search(r"\d", word))  # AFI, ZDR, APII: acronyms stay


def spell(word: str, keep_short: bool) -> str:
    w = word.lower().replace("'", "")
    out, i = "", 0
    while i < len(w):
        two, first, last, c = w[i:i + 2], i == 0, i == len(w) - 1, w[i]
        if two in DIGRAPHS:
            out, i = out + DIGRAPHS[two], i + 2
            continue
        if two in ("ou", "oo"):
            out, i = out + ("أو" if first else "و"), i + 2
            continue
        if c in DIGITS:
            out += DIGITS[c]
        elif c == "a":
            out += "أ" if first else ("ا" if keep_short else "ة") if last else "ا" if keep_short else ""
        elif c == "e":
            out += "إ" if first else ""
        elif c == "i":
            out += "إ" if first else "ي"
        elif c in "ou":
            out += "أو" if first else "و"
        elif c in LETTERS:
            out += LETTERS[c]
        i += 1
    return out


def candidates(word: str, lexicon: dict[str, list[str]] | None = None) -> list[str]:
    w = word.lower().replace("'", "")
    out = [*(lexicon or {}).get(w, []), *([BUILTIN[w]] if w in BUILTIN else []), spell(word, False), spell(word, True)]
    return list(dict.fromkeys([o for o in out if o] + [word]))


def arabizi_to_arabic(text: str, lexicon: dict[str, list[str]] | None = None) -> str:
    """The text with every arabizi word in Arabic letters; digits, acronyms, accented words and punctuation stay."""
    return _WORD.sub(lambda m: candidates(m.group(), lexicon)[0] if is_arabizi(m.group()) else m.group(), text)
