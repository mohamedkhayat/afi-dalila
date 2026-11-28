"""Build the OWL 2 ontology (RDF graph, Turtle export). `python -m dalila.ontology.build [out.ttl]`."""
from __future__ import annotations

import re
import sys
import unicodedata
from itertools import combinations

from rdflib import OWL, RDF, RDFS, SKOS, Graph, Literal, Namespace

from dalila.ontology import data as D
from dalila.ontology.secteurs_data import SECTEURS

AFI = Namespace("http://afi.tn/dalila#")
FAMILIES = ["Lieu", "Lot", "Secteur", "Commodite", "Demarche", "Incitation", "Organisme", "Projet", "Service"]
LANGS = ["fr", "en", "ar", "aeb", "aeb-Latn", "de", "tr"]


def norm(s: str) -> str:
    """Lowercase, strip accents, tashkeel and alef variants, collapse spaces: the key labels are matched on."""
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.translate(str.maketrans("أإآٱىة", "ااااية"))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


def _add(g: Graph, cid: str, family: str, labels: dict[str, list[str]]):
    node = AFI[cid]
    g.add((node, RDF.type, OWL.NamedIndividual))
    g.add((node, RDF.type, AFI[family]))
    for lang, ls in labels.items():
        for i, label in enumerate(ls):
            g.add((node, RDFS.label if i == 0 else SKOS.altLabel, Literal(label, lang=lang)))
    return node


def build_graph(extra_labels: dict[str, list[tuple[str, str]]] | None = None) -> Graph:
    """extra_labels: concept id -> [(label, lang)], what the learning cycle has published (synonyms)."""
    g = Graph()
    g.bind("afi", AFI), g.bind("owl", OWL), g.bind("skos", SKOS)
    g.add((AFI.Dalila, RDF.type, OWL.Ontology))
    for f in FAMILIES:
        g.add((AFI[f], RDF.type, OWL.Class))
    for a, b in combinations(FAMILIES, 2):
        g.add((AFI[a], OWL.disjointWith, AFI[b]))
    for prop, dom, rng in [("releveDe", "Secteur", "Organisme"), ("aBesoinDe", "Secteur", "Commodite"), ("pourSecteur", "Projet", "Secteur"),
                           ("estDans", "Lieu", "Lieu"), ("adresseA", "Service", "Organisme"), ("concerne", "Incitation", "Organisme"),
                           ("passeParDemarche", "Secteur", "Demarche"), ("peutBeneficierDe", "Secteur", "Incitation")]:
        g.add((AFI[prop], RDF.type, OWL.ObjectProperty))
        g.add((AFI[prop], RDFS.domain, AFI[dom]))
        g.add((AFI[prop], RDFS.range, AFI[rng]))

    for table, family in [(D.COMMODITES, "Commodite"), (D.ORGANISMES, "Organisme"), (D.SERVICES, "Service"), (D.DEMARCHES, "Demarche"),
                          (D.INCITATIONS, "Incitation"), (D.LOTS, "Lot")]:
        for cid, labels in table.items():
            _add(g, cid, family, labels)
    for gid, fr, ar in D.GOUVERNORATS:
        _add(g, gid, "Lieu", {"fr": [fr], "ar": [ar], "aeb": [ar], "aeb-Latn": [fr.lower()], "en": [fr], "de": [fr], "tr": [fr]})
    for did, fr, ar, parent in D.DELEGATIONS:
        _add(g, did, "Lieu", {"fr": [fr], "ar": [ar], "aeb": [ar], "aeb-Latn": [fr.lower()], "en": [fr], "de": [fr], "tr": [fr]})
        g.add((AFI[did], AFI.estDans, AFI[parent]))
    for sid, fr, ar, _kw in SECTEURS:
        labels = {"fr": [fr], "ar": [ar], "aeb": [ar]}
        if sid in D.SECTEURS_EN:
            labels["en"] = [D.SECTEURS_EN[sid]]
        _add(g, sid, "Secteur", labels)
        g.add((AFI[sid], AFI.releveDe, AFI.apia if sid in D.APIA_SECTEURS else AFI.apii))
        for c in D.BESOINS.get(sid, D.DEFAULT_BESOIN):
            g.add((AFI[sid], AFI.aBesoinDe, AFI[c]))
        for d in D.DEMARCHES:
            g.add((AFI[sid], AFI.passeParDemarche, AFI[d]))
        for i in D.INCITATIONS:
            g.add((AFI[sid], AFI.peutBeneficierDe, AFI[i]))
    for pid, (sid, labels) in D.PROJETS.items():
        _add(g, pid, "Projet", labels)
        g.add((AFI[pid], AFI.pourSecteur, AFI[sid]))
    for svc in D.SERVICES:
        g.add((AFI[svc], AFI.adresseA, AFI.afi))
    g.add((AFI.aide_zdr, AFI.concerne, AFI.apii))
    for cid, labels in (extra_labels or {}).items():
        if (AFI[cid], RDF.type, None) in g:
            for label, lang in labels:
                g.add((AFI[cid], SKOS.altLabel, Literal(label, lang=lang)))
    return g


def label_index(g: Graph) -> dict[str, set[str]]:
    """normalised label -> concept ids."""
    idx: dict[str, set[str]] = {}
    for p in (RDFS.label, SKOS.altLabel):
        for s, _, o in g.triples((None, p, None)):
            idx.setdefault(norm(str(o)), set()).add(str(s).removeprefix(str(AFI)))
    return idx


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "dalila/ontology/dalila.ttl"
    build_graph().serialize(out, format="turtle", encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
