"""zone_rules: is an activité allowed in a zone, by sous-zone, with the cahier's article and page.

The cahier text is copied, never generated (HANDOFF): `texte` is returned only for a passage a person has checked
(`verifie`). Anything the cahier does not mention is `inconnu`, with the AFI contact, never a guess.
"""
from __future__ import annotations

from ._ctx import conn
from ._text import norm, stem, tokens
from .services import contact_afi

STATUTS = ("autorisée", "sous_conditions", "interdite")
STOP = {"les", "des", "pour", "dans", "avec", "une", "aux", "the", "and", "son", "ses", "est", "sur", "par", "etablissements", "etablissement", "activites", "activite", "industries", "industrie"}


def _synonyms(activite: str) -> list[str]:
    """The ontology's synonyms and établissement-classé categories (Brain) when available; the term itself otherwise."""
    try:
        from dalila.ontology import synonyms  # type: ignore[attr-defined]

        extra = list(synonyms(activite))
    except Exception:
        extra = []
    return [activite, *[s for s in extra if s]]


def _match(terms: list[str], texte: str, article: str | None) -> bool:
    haystack = {stem(t) for t in tokens(f"{texte} {article or ''}")}
    for term in terms:
        want = {stem(t) for t in tokens(term) if t not in STOP}
        if want and want <= haystack:
            return True
    return False


def zone_rules(zone_id, activite, sous_zone=None) -> dict:
    """`autorisée` | `sous_conditions` | `interdite` | `inconnu` for an activité in a zone, with sous-zone, article, page and the verbatim text."""
    c = conn()
    zid = str(zone_id)
    rows = c.execute("SELECT * FROM zone_rules WHERE zone_id = ?", (zid,)).fetchall()
    source = f"cahier des charges, zone {zid}"
    terms = _synonyms(activite)
    hits = [r for r in rows if r["statut"] in STATUTS and _match(terms, r["texte"], r["article"])
            and (sous_zone is None or norm(r["sous_zone"]) == norm(sous_zone))]
    if not hits:
        known = sorted({r["sous_zone"] for r in rows if r["sous_zone"]})
        return {"data": {"statut": "inconnu", "activite": activite, "zone_id": zid, "resultats": [], "sous_zones_du_cahier": known,
                         "contact": contact_afi()["data"]["contact"],
                         "note": "Le cahier ne mentionne pas cette activité: orienter vers le contact AFI, ne pas deviner."}, "source": source}
    resultats = [{
        "sous_zone": r["sous_zone"], "article": r["article"], "page": r["page"], "page_imprimee": r["page_imprimee"], "statut": r["statut"],
        "verifie": bool(r["verifie"]), "texte": r["texte"] if r["verifie"] else None,
    } for r in hits]
    statuts = {r["statut"] for r in resultats}
    statut = statuts.pop() if len(statuts) == 1 else "sous_conditions"
    return {"data": {
        "statut": statut, "activite": activite, "zone_id": zid, "resultats": resultats,
        "par_sous_zone": {r["sous_zone"] or "?": r["statut"] for r in resultats},
        "sous_zones_autorisees": sorted({r["sous_zone"] for r in resultats if r["statut"] == "autorisée" and r["sous_zone"]}),
        "a_verifier": any(not r["verifie"] for r in resultats),
    }, "source": f"{source}, " + "; ".join(sorted({f"{r['article']} p.{r['page']}" for r in resultats if r["article"]}))}
