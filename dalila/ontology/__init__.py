"""Ontology: concepts in 8 languages, the `pourquoi` tool, and the family SPARQL queries."""
from __future__ import annotations

import re
from functools import lru_cache

from rdflib import RDF, RDFS, Graph

from dalila.ontology.build import AFI, build_graph, label_index, norm

PREFIX = "PREFIX afi: <http://afi.tn/dalila#> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#>\n"

# one test query per family (BNF19): each returns at least one row on the built ontology
FAMILY_QUERIES = {
    "lieu": 'SELECT ?x WHERE { ?x a afi:Lieu ; rdfs:label "Sfax"@fr }',
    "lot": 'SELECT ?x WHERE { ?x a afi:Lot ; rdfs:label|skos:altLabel "9at3a"@aeb-Latn }',
    "secteur": "SELECT ?x ?o WHERE { ?x a afi:Secteur ; afi:releveDe ?o }",
    "commodite": 'SELECT ?x WHERE { ?x a afi:Commodite ; rdfs:label "Hafen"@de }',
    "demarche": 'SELECT ?x WHERE { ?x a afi:Demarche ; rdfs:label ?l FILTER(lang(?l)="fr") }',
    "incitation": "SELECT ?x ?o WHERE { ?x a afi:Incitation ; afi:concerne ?o }",
    "organisme": 'SELECT ?x WHERE { ?x a afi:Organisme ; rdfs:label "APIA"@fr }',
    "projet": "SELECT ?p ?s WHERE { ?p a afi:Projet ; afi:pourSecteur ?s }",
    "service": 'SELECT ?x WHERE { ?x a afi:Service ; rdfs:label|skos:altLabel "hypothèque"@fr }',
}


@lru_cache(maxsize=8)
def _cached(key: frozenset) -> tuple[Graph, dict]:
    extra: dict[str, list] = {}
    for cid, label, lang in key:
        extra.setdefault(cid, []).append((label, lang))
    g = build_graph(extra)
    return g, label_index(g)


def graph(extra: list[tuple[str, str, str]] | None = None) -> tuple[Graph, dict[str, set[str]]]:
    """The ontology graph and its label index. `extra` = published synonyms [(concept_id, label, lang)]."""
    return _cached(frozenset(extra or []))


def find_concepts(text: str, extra=None) -> list[str]:
    """Concept ids whose label occurs in `text`, longest label first (« 9at3a », « terrain » and « أرض » all reach lot_generique)."""
    _, idx = graph(extra)
    padded = f" {norm(text)} "
    found: list[str] = []
    for label in sorted(idx, key=len, reverse=True):
        if label and f" {label} " in padded:
            padded = padded.replace(f" {label} ", " ")
            found += [c for c in sorted(idx[label]) if c not in found]
    return found


def _label(g: Graph, node, lang="fr") -> str:
    ls = {str(o.language): str(o) for o in g.objects(node, RDFS.label)}
    return ls.get(lang) or next(iter(ls.values()), str(node).removeprefix(str(AFI)))


NOMS_LANGS = ("fr", "en", "ar")  # the languages the interface shows (Tunisian, Algerian and Libyan visitors read the Arabic)


def _noms(g: Graph, node) -> dict[str, str]:
    """A node's main label in each interface language, for cards the visitor reads in their own language."""
    ls = {str(o.language): str(o) for o in g.objects(node, RDFS.label)}
    return {lang: ls[lang] for lang in NOMS_LANGS if lang in ls}


def pourquoi(secteur: str, zone_id: str | None = None, extra=None) -> dict:
    """The path secteur -> organisme and useful commodités (BF20). `secteur` may be a secteur id or any label or project word.

    Never echoes its arguments: the guards trust what a tool returns, so a model-supplied zone_id must not come back in the result.
    """
    g, _ = graph(extra)
    sid = None
    for cid in ([secteur] if re.fullmatch(r"\w+", secteur) else []) + find_concepts(secteur, extra):  # free text is no node id
        if (AFI[cid], RDF.type, AFI.Secteur) in g:
            sid = cid
            break
        if (AFI[cid], RDF.type, AFI.Projet) in g:
            sid = str(next(g.objects(AFI[cid], AFI.pourSecteur))).removeprefix(str(AFI))
            break
    if sid is None:
        return {"data": {"secteur": None, "path": []}, "source": "ontologie:dalila"}
    path, organismes, commodites = [], [], []
    for o in g.query(PREFIX + "SELECT ?o WHERE { afi:%s afi:releveDe ?o }" % sid):
        organismes.append({"id": str(o[0]).removeprefix(str(AFI)), "label": _label(g, o[0])})
        path.append({"from": sid, "rel": "relève de", "to": organismes[-1]["id"]})
    for c in g.query(PREFIX + "SELECT ?c WHERE { afi:%s afi:aBesoinDe ?c }" % sid):
        commodites.append({"id": str(c[0]).removeprefix(str(AFI)), "label": _label(g, c[0])})
        path.append({"from": sid, "rel": "a besoin de", "to": commodites[-1]["id"]})
    labels = {sid: _label(g, AFI[sid]), **{x["id"]: x["label"] for x in organismes + commodites}}
    noms = {cid: _noms(g, AFI[cid]) for cid in labels}
    return {"data": {"secteur": sid, "label": _label(g, AFI[sid]), "organismes": organismes, "commodites": commodites, "path": path, "labels": labels,
                     "noms": noms},
            "source": "ontologie:dalila"}


def guide_projet(secteur: str, gouvernorat: str | None = None, extra=None) -> dict:
    """What a project in this secteur needs: organismes, commodités, incitations, démarches and the path (stories 86, 87).

    Each item is `{label, source}` (the incitation also carries its `condition`); never a price or a net amount. `gouvernorat` is accepted for the
    contract and does not change the answer yet: the organismes and démarches are national.
    """
    from dalila.ontology.data import CONDITION
    p = pourquoi(secteur, extra=extra)
    d, src = p["data"], p["source"]
    if not d.get("secteur"):
        return {"organismes": [], "commodites": [], "incitations": [], "demarches": [], "path": []}
    g, _ = graph(extra)
    sid = d["secteur"]
    item = lambda n, **more: {"id": str(n).removeprefix(str(AFI)), "label": _label(g, n), "source": src, **more}
    demarches = [item(o) for o in sorted(g.objects(AFI[sid], AFI.passeParDemarche))]
    incitations = []
    for o in sorted(g.objects(AFI[sid], AFI.peutBeneficierDe)):
        it = item(o)
        incitations.append({**it, "condition": CONDITION[it["id"]]} if it["id"] in CONDITION else it)
    path = d["path"] + [{"from": sid, "rel": "passe par", "to": x["id"]} for x in demarches] + [{"from": sid, "rel": "peut bénéficier de", "to": x["id"]} for x in incitations]
    return {"organismes": [{**x, "source": src} for x in d["organismes"]], "commodites": [{**x, "source": src} for x in d["commodites"]],
            "incitations": incitations, "demarches": demarches, "path": path}
