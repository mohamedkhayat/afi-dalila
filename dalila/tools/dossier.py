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
PAID = re.compile(r"(prix|frais|montant|droits?|caution|avance)\b")
HEAD = 1500  # a document is recognised by its name and its first lines (its title), not by a word somewhere in a business plan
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
        paying = bool(phase) and "paiement" in norm(phase)
        for item in (body.split(";") if ";" in body else body.split(",")):
            item = item.strip().rstrip(".").strip()
            if item:  # in the payment phase, a price or a fee is paid; anything else (« validation de l'étude d'impact ») is a document
                kind = "paiement" if paying and PAID.match(norm(item)) else "piece"
                out.append({"phase": phase.strip() if phase else None, "texte": item, "type": kind})
    return out


def variante(zone_id) -> str:
    """Which acquisition fiche applies: the ZDR one, or the one for the coast and Grand Tunis."""
    z = conn().execute("SELECT zdr FROM zones WHERE zone_id = ?", (str(zone_id),)).fetchone()
    return "zdr" if z and z["zdr"] else "littoral_grand_tunis"


VARIANTES = ("zdr", "littoral_grand_tunis")


def depot(zone_id=None, v: str | None = None) -> dict | None:
    """The acquisition fiche for this zone's case (or the case `v` chosen by the visitor), verbatim, with its pièces as a checklist."""
    v = v if v in VARIANTES else variante(zone_id)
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


def verifier(zone_id, documents: list[dict], v: str | None = None) -> dict | None:
    """Each pièce of the fiche: `fourni` (with the document that matches it), or `manquant`. A document matches a pièce when most of
    the pièce's words are in its name or text. Payments are listed apart."""
    d = depot(zone_id, v)
    if d is None:
        return None
    docs = [(doc.get("nom") or "document", _keys(f"{doc.get('nom', '')} {(doc.get('texte') or '')[:HEAD]}")) for doc in documents]
    items = d["pieces"]
    # each document counts for one pièce: the best pairs first (share of the pièce's words found), then the next, never twice
    pairs = []
    for i, p in enumerate(items):
        k = _keys(p["texte"]) if p["type"] == "piece" else set()
        for j, (_, dk) in enumerate(docs):
            if k and len(k & dk) >= max(1, math.ceil(0.6 * len(k))):
                pairs.append((len(k & dk) / len(k), len(k & dk), i, j))
    match: dict[int, str] = {}
    taken: set[int] = set()
    for _, _, i, j in sorted(pairs, reverse=True):
        if i not in match and j not in taken:
            match[i] = docs[j][0]
            taken.add(j)
    used = set(match.values())
    out = []
    for i, p in enumerate(items):
        if p["type"] != "piece":
            out.append({**p, "etat": "a_payer"})
        else:
            out.append({**p, "etat": "fourni" if i in match else "manquant", **({"document": match[i]} if i in match else {})})
    return {"variante": d["variante"], "pieces": out, "manquants": sum(1 for p in out if p["etat"] == "manquant"),
            "fournis": sum(1 for p in out if p["etat"] == "fourni"), "non_reconnus": [nom for nom, _ in docs if nom not in used]}
