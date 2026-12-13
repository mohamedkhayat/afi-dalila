"""Administrator settings (BNF10): engines (`llm_main`, `llm_judge`, `stt`, `tts`), `langs_active`, access rights.

A small SQLite table, read first by the model client and the voice routes; the environment stays the fallback, passed as
`default` by the caller. `AFI_SETTINGS_DB` names the file (default data/cache/settings.db, never committed).
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

KNOWN = ("llm_main", "llm_judge", "stt", "tts", "langs_active", "access", "learn_min_support", "sources_max_age_days", "site_max_pages",
         "seuil_non_compris", "seuil_pas_utile")
# Numbers the agent de l'AFI may change on the Réglages page: (lowest, highest, default), and what each one means.
NUMBERS = {
    "learn_min_support": (1, 10, 3, "Nombre de visiteurs différents qui doivent employer un mot avant que Dalila l'apprenne seule"),
    "sources_max_age_days": (1, 60, 7, "Relire chaque source au moins tous les … jours"),
    "site_max_pages": (1, 200, 25, "Pages lues au plus pour une source « site entier »"),
    "seuil_non_compris": (5, 80, 25, "Alerte quand plus de …% des questions des 7 derniers jours ne sont pas comprises"),
    "seuil_pas_utile": (5, 80, 30, "Alerte quand plus de …% des avis des 7 derniers jours sont « pas utile »"),
}


def _db() -> sqlite3.Connection:
    p = os.environ.get("AFI_SETTINGS_DB", "data/cache/settings.db")
    if p != ":memory:":
        Path(p).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    return con


def get(key: str, default=None):
    with _db() as con:
        row = con.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def set(key: str, value) -> None:  # noqa: A001 - the contract's name
    with _db() as con:
        con.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, json.dumps(value, ensure_ascii=False)))


def all_settings() -> dict:
    with _db() as con:
        return {k: json.loads(v) for k, v in con.execute("SELECT key, value FROM settings")}


LANGS = ("fr", "en", "ar", "tn", "dz", "ly", "de", "tr")
CHOICES = {"stt": ("routed", "faster-whisper", "fake", "off"), "tts": ("piper", "fake", "off")}  # routed: LinTO for derja, Whisper otherwise


def defaults() -> dict:
    """What applies when the administrator has set nothing: the environment, as before."""
    fake = os.environ.get("AFI_VOICE_FAKE") == "1"
    return {"llm_main": os.environ.get("AFI_LLM_MAIN", "gemma4-31b"), "llm_judge": os.environ.get("AFI_LLM_JUDGE", "d1-3b"),
            "stt": "fake" if fake else "routed", "tts": "fake" if fake else "piper", "langs_active": list(LANGS),
            **{k: v[2] for k, v in NUMBERS.items()}}


def number(key: str) -> int:
    """A numeric setting, always inside its range (a broken store gives the default)."""
    lo, hi, default, _ = NUMBERS[key]
    try:
        return max(lo, min(hi, int(get(key, default))))
    except Exception:
        return default


def effective() -> dict:
    return {**defaults(), **{k: v for k, v in all_settings().items() if k in KNOWN}}


def validate(changes: dict) -> dict:
    """Only known keys and allowed values; raises ValueError with the reason."""
    import re

    for k, v in changes.items():
        if k not in KNOWN or k == "access":
            raise ValueError(f"réglage inconnu: {k}")
        if k in CHOICES and v not in CHOICES[k]:
            raise ValueError(f"{k} doit être l'un de {', '.join(CHOICES[k])}")
        if k == "langs_active" and (not isinstance(v, list) or not v or any(x not in LANGS for x in v)):
            raise ValueError("langues: une liste non vide parmi " + ", ".join(LANGS))
        if k in NUMBERS:
            lo, hi, _, label = NUMBERS[k]
            if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
                raise ValueError(f"{label} : un nombre entre {lo} et {hi}")
        if k in ("llm_main", "llm_judge") and not (isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", v)):
            raise ValueError(f"{k}: un nom de modèle")
    return changes
