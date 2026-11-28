"""zone_rules: is an activité allowed in a zone, by sous-zone, with the cahier's article and page.

Matching is the Brain's (`dalila.ontology.zone_rules.lookup`: the ontology's synonyms, établissement-classé categories, a
forbidden word beating a permission by category). The rows come from Product's database, where the verifications kept beside
the Brain's file are applied, so `texte_verbatim` is set exactly for the passages a check has confirmed against the scan.
Nothing the model passed in is handed back (the guards trust tool results). `inconnu` comes with the AFI contact.
"""
from __future__ import annotations

from ._ctx import conn
from ._text import norm
from .services import contact_afi


def _rows(zone_id: str) -> list[dict]:
    return [dict(r) for r in conn().execute(
        "SELECT zone_id, pdf, page, page_imprimee, sous_zone, article, statut, texte, verifie FROM zone_rules WHERE zone_id = ?", (zone_id,))]


def zone_rules(zone_id, activite, sous_zone=None) -> dict:
    """`autorisée` | `sous_conditions` | `interdite` | `inconnu`, with each matching passage (sous-zone, article, page, verbatim text once verified)."""
    from dalila.ontology.zone_rules import lookup

    rows = _rows(str(zone_id))
    out = lookup(str(zone_id), str(activite), rows)
    data = out["data"]
    if sous_zone is not None:
        data["matches"] = [m for m in data["matches"] if norm(m["sous_zone"]) == norm(sous_zone)]
        st = {m["statut"] for m in data["matches"]}
        data["statut"] = "inconnu" if not st else (st.pop() if len(st) == 1 else "sous_conditions")
    data["par_sous_zone"] = {m["sous_zone"] or "?": m["statut"] for m in data["matches"]}
    if data["statut"] == "inconnu":
        data["contact"] = contact_afi()["data"]["contact"]
        data["sous_zones_du_cahier"] = sorted({r["sous_zone"] for r in rows if r["sous_zone"]})
    source = out["source"] if rows else "cahier des charges: aucune règle connue pour cette zone"
    return {"data": data, "source": source}
