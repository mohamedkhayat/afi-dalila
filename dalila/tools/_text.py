"""Text normalisation shared by the tools: accent-, case- and Arabic-variant-insensitive matching."""
from __future__ import annotations

import re
import unicodedata

_AR_MARKS = re.compile("[ؐ-ًؚ-ٰٟۖ-ۭـ]")
_AR_FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
_TOKEN = re.compile(r"[\w]+", re.U)
DIALECTS = frozenset({"tn", "dz", "ly"})  # answered and read in Arabic: no labels or voice of their own


def norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).lower()
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = _AR_MARKS.sub("", s).translate(_AR_FOLD)
    return re.sub(r"\s+", " ", s.replace("’", "'")).strip()


def tokens(s: str | None, min_len: int = 3) -> list[str]:
    return [t for t in _TOKEN.findall(norm(s)) if len(t) >= min_len]


def stem(tok: str) -> str:
    """A crude prefix stem so « huileries » matches « huilerie » and « huileries et… »."""
    for suf in ("ies", "ie", "es", "s", "x"):
        if tok.endswith(suf) and len(tok) - len(suf) >= 4:
            return tok[: -len(suf)]
    return tok
