"""Project flows (SPEC v2, stories 99, 100, 105): qualifier_projet, etude_projet, preparer_demande.

Data-driven like the services tree (data/projet_tree.json). The guide's content is the Brain's (`guide_projet`); these tools
ask for the facts, call the tools that hold the figures, and never submit anything for the visitor.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ._ctx import conn

TREE = Path(__file__).resolve().parent.parent.parent / "data" / "projet_tree.json"
LANGS = ("fr", "en", "ar")


@lru_cache(maxsize=1)
def tree() -> dict:
    return json.loads(TREE.read_text(encoding="utf-8"))


def _lang(faits: dict) -> str:
    lg = str(faits.get("lang") or "fr")[:2]
    return lg if lg in LANGS else ("ar" if lg in ("tn", "dz", "ly") else "fr")


def _question(fait: str, lang: str) -> dict:
    q = tree()["qualification"]["questions"][fait]
    opts = q.get("options", [])
    labels = [o.get(lang) or o["fr"] for o in opts]
    return {"fait": fait, "texte": q.get(lang) or q["fr"], "options": [{"valeur": o["valeur"], "label": lab} for o, lab in zip(opts, labels)],
            "choix": "|".join(labels) or None}


def qualifier_projet(faits: dict | None = None) -> dict:
    """{missing, question, complete, guide?}: the next fact to ask among secteur, région, emplois, investissement, superficie."""
    faits = dict(faits or {})
    lang = _lang(faits)
    ordre = tree()["qualification"]["ordre"]
    missing = [f for f in ordre if not str(faits.get(f) or "").strip()]
    data = {"missing": missing, "question": _question(missing[0], lang) if missing else None, "complete": not missing}
    return {"data": data, "source": "arbre de qualification (data/projet_tree.json)"}


def etude_projet(faits: dict | None = None, etape: int = 0) -> dict:
    """The guided 10-question study: the next question, or {pdf, resume} once done."""
    total = tree()["etude"]["total"]
    qs = tree()["etude"]["questions"]
    q = qs[etape] if 0 <= etape < len(qs) else None
    return {"data": {"etape": etape, "total": total, "question": q}, "source": "étude de projet (data/projet_tree.json)"}


def preparer_demande(faits: dict | None = None) -> dict:
    """A pre-filled acquisition request. It never submits: only the promoteur's own confirm button, in the front, does."""
    faits = dict(faits or {})
    formulaire, manque = {}, []
    lot_id = faits.get("lot_id")
    if lot_id:
        r = conn().execute("SELECT l.lot_id, l.numero, l.surface_m2, z.nom AS zone, z.gouvernorat FROM lots l JOIN zones z USING(zone_id) WHERE l.lot_id = ?",
                           (str(lot_id),)).fetchone()
        if r:
            formulaire.update(lot=f"{r['numero']}", zone=r["zone"], gouvernorat=r["gouvernorat"], surface_m2=r["surface_m2"])
    if not formulaire:
        manque.append("lot")
    for k in ("societe", "activite", "emplois", "investissement"):
        if str(faits.get(k) or "").strip() and k != "lot_id":
            formulaire[k] = faits[k]
        else:
            manque.append(k)
    return {"data": {"formulaire": formulaire, "submitted": False, "manque": manque}, "source": "dump: lots, zones; faits de la conversation"}
