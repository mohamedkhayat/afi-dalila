"""What the routes call when the Brain's modules are not on this branch yet.

`dalila.agent.respond` and `dalila.learning.*` are the Brain's. Until they are merged, the service runs on the scaffolding
below, which has the exact shapes of the contract (SPEC « The two tracks »), so the front, the endpoints and their tests work
today and keep passing when the real code replaces it. The scaffolding answers from the tools only; it is not an agent.
"""
from __future__ import annotations

import importlib
import re
import uuid
from types import SimpleNamespace

from . import tools

LEARNING_FUNCS = ("journal", "undo", "candidates", "needs", "misunderstood")


def _canned_respond(message: str, history: list, lang: str, contexte: dict | None) -> dict:
    """A tagged answer built from real tool results: every tag the widget understands, every figure from a tool."""
    contexte = contexte or {}
    found = tools.search_lots(sort="prix_m2_asc", limit=2)
    lots = found["data"]["lots"]
    calls = [{"tool": "search_lots", "ok": True}]
    if re.search(r"\b2x\b|[=+]\s*\d+\s*=", message):
        text, source = "Je suis l'assistante de l'AFI: je réponds aux questions sur les zones, les lots et les démarches. Pour le reste, je ne peux pas vous aider.", "hors_perimetre"
    elif not lots:
        text, source = "Je ne trouve pas de lot disponible. Contactez l'AFI.", "contact_afi"
    else:
        l = lots[0]
        text = (f"Voici un lot disponible : [[LOT:{l['lot_id']}]] dans [[ZONE:{l['zone_id']}]], {l['surface_m2']:g} m² à {l['prix_m2']:g} DT le m². "
                f"Souhaitez-vous des précisions ? [[CHOIX:Voir la fiche d'acquisition]] [[CHOIX:Contacter l'AFI]] [[PDF:https://example.test/fiche.pdf]]")
        source = "outils: search_lots"
    return {"message": text, "source": source, "action": None, "log_id": uuid.uuid4().hex[:12], "tool_calls": calls,
            "lang_detected": lang or "fr", "script": "latin"}


def resolve_respond():
    try:
        return importlib.import_module("dalila.agent").respond
    except (ImportError, AttributeError):
        return _canned_respond


def _canned_learning() -> SimpleNamespace:
    def journal() -> list[dict]:
        return [{"version": 1, "statut": "publié", "type": "synonyme", "quoi": "« 9at3a » = terrain", "pourquoi": "demandé dans 3 sessions",
                 "support": 3, "source": "AFI data: lots", "date": "2026-11-28T12:00:00", "checks": ["support>=3", "source", "sans chiffre", "ontologie", "jeu de test"]}]

    def candidates() -> list[dict]:
        return [{"id": 1, "statut": "publié", "type": "synonyme", "quoi": "« 9at3a » = terrain", "support": 3, "check_echoue": None},
                {"id": 2, "statut": "rejeté", "type": "connaissance", "quoi": "le lot 5 coûte 1 DT", "support": 1, "check_echoue": "sans chiffre"}]

    def needs() -> list[dict]:
        rows = tools.conn().execute("SELECT besoin, COUNT(*) n, MAX(quand) derniere FROM needs GROUP BY besoin ORDER BY n DESC").fetchall()
        return [{"besoin": r["besoin"], "demandes": r["n"], "derniere": r["derniere"]} for r in rows]

    def misunderstood() -> list[dict]:
        return [{"question": "chnowa el prix mta3 el 9at3a", "lang": "tn", "script": "arabizi", "occurrences": 3, "derniere": "2026-11-28"}]

    def undo(version: int) -> dict:
        return {"annule": int(version), "version_courante": max(0, int(version) - 1)}

    return SimpleNamespace(journal=journal, undo=undo, candidates=candidates, needs=needs, misunderstood=misunderstood)


def resolve_learning():
    try:
        mod = importlib.import_module("dalila.learning")
        if all(hasattr(mod, f) for f in LEARNING_FUNCS):
            return mod
    except ImportError:
        pass
    return _canned_learning()
