"""Ontology. H1 stub: `pourquoi` returns the contract shape with canned data."""


def pourquoi(secteur: str, zone_id: str | None = None) -> dict:
    return {"data": {"secteur": secteur, "zone_id": zone_id,
                     "path": [{"from": secteur, "rel": "relève de", "to": "APIA"}, {"from": secteur, "rel": "a besoin de", "to": "port"}]},
            "source": "ontologie:stub"}
