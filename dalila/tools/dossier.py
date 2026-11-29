"""« Comment la déposer » and « Vérifier mon dossier » (DALILA.pptx slides 4 and 13: « des dossiers incomplets qui retardent
l'affectation »; « aide à préparer un dossier complet »).

The acquisition fiche is AFI's own text, copied and checked (`fiches.verifie`): it is shown as it is, never rewritten. Its pièces are
read into a checklist, phase by phase; the visitor's documents are matched to it by their words. Nothing is stored, nothing is sent.
"""
from __future__ import annotations

import math
import re

from ._ctx import conn
from ._text import norm, stem, tokens

STOP = {"des", "les", "une", "pour", "aux", "par", "sur", "avec", "dans", "qui", "est", "son", "ses", "leur", "copie", "lot", "projet"}
_PHASE = re.compile(r"(?:^|\n)\s*[IVX]+\.\s*([^:\n]+?)\s*:\s*", re.M)


def pieces(text: str | None) -> list[dict]:
    """The fiche's pièces as a checklist: `{phase, texte, type}`; a « paiement » phase lists what is paid, not documents."""
    text = (text or "").strip()
    if not text:
        return []
    parts = _PHASE.split(text)
    sections = [(None, parts[0])] + list(zip(parts[1::2], parts[2::2])) if len(parts) > 1 else [(None, text)]
    out = []
    for phase, body in sections:
        body = body.strip().rstrip(".")
        if not body:
            continue
        kind = "paiement" if phase and "paiement" in norm(phase) else "piece"
        for item in (body.split(";") if ";" in body else body.split(",")):
            item = item.strip().rstrip(".").strip()
            if item:
                out.append({"phase": phase.strip() if phase else None, "texte": item, "type": kind})
    return out


def variante(zone_id) -> str:
    """Which acquisition fiche applies: the ZDR one, or the one for the coast and Grand Tunis."""
    z = conn().execute("SELECT zdr FROM zones WHERE zone_id = ?", (str(zone_id),)).fetchone()
    return "zdr" if z and z["zdr"] else "littoral_grand_tunis"


def depot(zone_id) -> dict | None:
    """The acquisition fiche for this zone's case, verbatim, with its pièces as a checklist."""
    v = variante(zone_id)
    f = conn().execute("SELECT * FROM fiches WHERE service = 'acquisition' AND variante = ?", (v,)).fetchone()
    if f is None:
        return None
    lien = f["lien"]
    if lien and not lien.startswith("http"):
        lien = "https://" + lien
    return {"variante": v, "conditions": f["conditions"], "etapes": f["etapes"], "frais": f["frais"], "lieu": f["lieu"], "lien": lien,
            "verifie": bool(f["verifie"]), "pieces": pieces(f["pieces"])}


def _keys(s: str) -> set[str]:
    return {stem(t) for t in tokens(s) if t not in STOP}


def verifier(zone_id, documents: list[dict]) -> dict | None:
    """Each pièce of the fiche: `fourni` (with the document that matches it), or `manquant`. A document matches a pièce when most of
    the pièce's words are in its name or text. Payments are listed apart."""
    d = depot(zone_id)
    if d is None:
        return None
    docs = [(doc.get("nom") or "document", _keys(f"{doc.get('nom', '')} {doc.get('texte', '')}")) for doc in documents]
    out, used = [], set()
    for p in d["pieces"]:
        if p["type"] != "piece":
            out.append({**p, "etat": "a_payer"})
            continue
        k = _keys(p["texte"])
        need = max(1, math.ceil(0.6 * len(k)))
        match = next((nom for nom, dk in docs if len(k & dk) >= need), None)
        if match:
            used.add(match)
        out.append({**p, "etat": "fourni" if match else "manquant", **({"document": match} if match else {})})
    return {"variante": d["variante"], "pieces": out, "manquants": sum(1 for p in out if p["etat"] == "manquant"),
            "fournis": sum(1 for p in out if p["etat"] == "fourni"), "non_reconnus": [nom for nom, _ in docs if nom not in used]}
