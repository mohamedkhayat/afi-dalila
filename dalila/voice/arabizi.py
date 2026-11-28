"""Arabizi → Arabic letters before speech (story 108), so the Arabic voice pronounces derja written in Latin letters.

A Python port of dalila/eval/translit.mjs (same rules, same built-in words): rules, not the model, so speech never waits on
the GPU. Stands in until the Brain's `dalila.agent.script.arabizi_to_arabic` lands (SPEC v2 contract); the voice route
prefers the Brain's when it exists. An unknown word is still spelled by the rules; acronyms, numbers and units are left.
"""
from __future__ import annotations

import re

DIGITS = {"2": "ء", "3": "ع", "5": "خ", "7": "ح", "8": "غ", "9": "ق"}
DIGRAPHS = [("ch", "ش"), ("sh", "ش"), ("gh", "غ"), ("kh", "خ"), ("th", "ث"), ("dh", "ذ")]
LETTERS = {"b": "ب", "t": "ت", "j": "ج", "d": "د", "r": "ر", "z": "ز", "s": "س", "f": "ف", "q": "ق", "k": "ك", "l": "ل", "m": "م", "n": "ن",
           "h": "ه", "w": "و", "y": "ي", "g": "ڨ", "p": "ب", "v": "ف", "c": "ك", "x": "كس"}
BUILTIN = {
    "n7eb": "نحب", "nheb": "نحب", "n7ib": "نحب", "t7eb": "تحب", "bech": "باش", "bch": "باش", "bach": "باش", "barcha": "برشا", "barsha": "برشا",
    "f": "في", "fi": "في", "men": "من", "mel": "مل", "mn": "من", "el": "ال", "l": "ل", "w": "و", "wa": "و", "3andi": "عندي", "3and": "عند",
    "ard": "أرض", "9at3a": "قطعة", "chnowa": "شنوة", "chnoua": "شنوة", "chniya": "شنية", "kifech": "كيفاش", "kifach": "كيفاش",
    "wa9tech": "وقتاش", "fama": "فما", "famma": "فما", "mouch": "موش", "mich": "ميش", "moch": "موش", "ama": "أما", "3la": "على", "3ala": "على",
    "lel": "لل", "mta3": "متاع", "mte3": "متاع", "ena": "أنا", "ana": "أنا", "enti": "إنتي", "inti": "إنتي", "howa": "هو", "hiya": "هي",
    "9rib": "قريب", "b3id": "بعيد", "zit": "زيت", "ma3sra": "معصرة", "kridi": "كريدي", "bank": "بنك", "nlawej": "نلوج", "na3mel": "نعمل",
    "nahel": "نحل", "n7el": "نحل", "el7a9": "الحق", "ya3tik": "يعطيك", "sa7a": "صحة", "chkoun": "شكون", "jiran": "جيران", "9bal": "قبل",
}
WORD = re.compile(r"(?<![\w²³])[A-Za-z0-9']+(?![\w²³])")
UNITS = {"m", "m2", "km", "dt", "tnd", "ha", "kg", "kw", "mw"}  # read by the speech step, not derja


def is_arabizi(word: str) -> bool:
    if not re.fullmatch(r"[A-Za-z0-9']+", word) or not re.search(r"[A-Za-z]", word):
        return False
    return not (len(word) >= 2 and word == word.upper() and not re.search(r"\d", word))  # AFI, ZDR stay


def spell(word: str, keep_short: bool = False) -> str:
    w, out, i = word.lower().replace("'", ""), [], 0
    while i < len(w):
        two, first, last = w[i:i + 2], i == 0, i == len(w) - 1
        dg = next((b for a, b in DIGRAPHS if a == two), None)
        if dg:
            out.append(dg); i += 2; continue
        if two in ("ou", "oo"):
            out.append("أو" if first else "و"); i += 2; continue
        c = w[i]
        if c in DIGITS:
            out.append(DIGITS[c])
        elif c == "a":
            out.append("أ" if first else ("ا" if keep_short else "ة") if last else ("ا" if keep_short else ""))
        elif c == "e":
            out.append("إ" if first else "")
        elif c == "i":
            out.append("إ" if first else "ي")
        elif c in "ou":
            out.append("أو" if first else "و")
        elif c in LETTERS:
            out.append(LETTERS[c])
        i += 1
    return "".join(out)


def word_to_arabic(word: str) -> str:
    return BUILTIN.get(word.lower().replace("'", "")) or spell(word) or word


def arabizi_to_arabic(text: str) -> str:
    """Every arabizi word in Arabic letters, everything else (punctuation, numbers, acronyms, units) unchanged."""
    def one(m: re.Match) -> str:
        w = m.group(0)
        return word_to_arabic(w) if is_arabizi(w) and w.lower() not in UNITS else w

    return WORD.sub(one, text)
