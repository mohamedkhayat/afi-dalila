"""Zone rules from the cahiers des charges: match an activité to the passages, by the ontology's synonyms.

Data: data/afi/zone_rules.json (gitignored, copied by hand). Rows are `{zone_id, pdf, page, page_imprimee, sous_zone, article, statut, texte, verifie}`.
Product's `zone_rules` tool calls `lookup`; Brain owns this module and the data.

A passage is quoted as verbatim (`texte_verbatim`) only when `verifie` is true; until then the model gets `extrait` and must say it is still being checked.
"""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path

from rdflib import RDF, RDFS, SKOS

from dalila.ontology import find_concepts, graph
from dalila.ontology.build import AFI, norm

DEFAULT_PATH = "data/afi/zone_rules.json"
ALL_INDUSTRY = re.compile(r"\btoutes? les activites industrielles\b")
PERMISSIVE = {"autorisée", "sous_conditions"}
# « établissements industriels de 1ère, 2ème et 3ème catégorie »: every établissement classé, so any industrial activité
ALL_CATEGORIES = re.compile(r"etablissements? industriels? de 1\w* 2\w* et (?:de )?3\w* categorie")


@lru_cache(maxsize=2)
def load(path: str | None = None) -> list[dict]:
    p = Path(path or os.environ.get("AFI_ZONE_RULES", DEFAULT_PATH))
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def _published():
    """Synonyms the learning cycle published, read on every call so an undo takes effect at once."""
    try:
        from dalila.learning import store
        return store.extra_labels()
    except Exception:  # no learning store: the built ontology alone
        return None


def terms(activite: str) -> list[str]:
    """What to look for in the cahiers: the wording itself plus every label of the projet concepts it reaches."""
    out = [norm(activite)]
    extra = _published()
    g, _ = graph(extra)
    for cid in find_concepts(activite, extra):
        if (AFI[cid], RDF.type, AFI.Projet) in g:
            for p in (RDFS.label, SKOS.altLabel):
                out += [norm(str(o)) for o in g.objects(AFI[cid], p) if o.language in ("fr", "ar", "aeb")]
    return [t for t in dict.fromkeys(out) if len(t) >= 4]


def _stem(text: str) -> str:
    """Light plural folding on each word (« stations » = « station »), applied to both sides."""
    return " ".join(w[:-1] if len(w) > 4 and w.endswith("s") else w for w in text.split())


def _hit(text: str, term: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(_stem(term))}(?!\w)", _stem(text)) is not None


def _industrial(activite: str) -> bool:
    """A secteur or projet concept means an industrial activity (the cahiers often forbid « toutes les activités industrielles »)."""
    extra = _published()
    g, _ = graph(extra)
    return any((AFI[c], RDF.type, AFI.Secteur) in g or (AFI[c], RDF.type, AFI.Projet) in g for c in find_concepts(activite, extra))


# A permissive passage naming the whole agro-food branch covers an agro-food project (an huilerie is an « industrie agro-alimentaire »).
AGRO = re.compile(r"agro\W?alimentaire|industries? alimentaires?")


def _agro(activite: str) -> bool:
    """The activité reaches a projet or secteur of the agro-food branch (the APIA secteurs: huiles, dattes, lait, mer…)."""
    from dalila.ontology.data import APIA_SECTEURS
    extra = _published()
    g, _ = graph(extra)
    for c in find_concepts(activite, extra):
        secteurs = {c} | {str(o).rsplit("#", 1)[-1].rsplit("/", 1)[-1] for o in g.objects(AFI[c], AFI.pourSecteur)}
        if secteurs & APIA_SECTEURS:
            return True
    return False


def matches(zone_id: str, activite: str, rows: list[dict] | None = None) -> list[dict]:
    rows = load() if rows is None else rows
    ts, industrial, agro = terms(activite), _industrial(activite), _agro(activite)
    out = []
    for r in rows:
        if str(r["zone_id"]) != str(zone_id):
            continue
        text = norm(r["texte"])
        via = "mot" if any(_hit(text, t) for t in ts) else (
            "catégorie" if industrial and ((r["statut"] == "interdite" and ALL_INDUSTRY.search(text)) or (r["statut"] in PERMISSIVE and ALL_CATEGORIES.search(text))) else (
                "branche" if agro and r["statut"] in PERMISSIVE and AGRO.search(text) else None))
        if via:  # a vocation passage can only match by word
            out.append({"sous_zone": r["sous_zone"], "article": r["article"], "page": r["page"], "page_imprimee": r.get("page_imprimee"), "pdf": r["pdf"],
                        "statut": "autorisée" if r["statut"] == "vocation" else r["statut"], "via": via if r["statut"] != "vocation" else "vocation",
                        "verifie": bool(r["verifie"]), "extrait": r["texte"], "texte_verbatim": r["texte"] if r["verifie"] else None})
    # a forbidden word beats a permission by category in the same sous-zone (« huileries » interdites, établissements de 1ère à 3ème catégorie autorisés)
    banned = {m["sous_zone"] for m in out if m["via"] == "mot" and m["statut"] == "interdite"}
    return [m for m in out if not (m["via"] in ("catégorie", "branche") and m["statut"] in PERMISSIVE and m["sous_zone"] in banned)]


def lookup(zone_id: str, activite: str, rows: list[dict] | None = None) -> dict:
    """{data, source}: statut `autorisée | sous_conditions | interdite | inconnu`, with each matching passage (sous-zone, article, page)."""
    ms = matches(zone_id, activite, rows)
    statuts = {m["statut"] for m in ms}
    statut = "inconnu" if not ms else (statuts.pop() if len(statuts) == 1 else "sous_conditions")  # mixed: depends on the sous-zone, each match says which
    src = "; ".join(dict.fromkeys(f"{m['pdf']} p.{m['page']}" for m in ms)) or f"cahier des charges de la zone {zone_id}"
    return {"data": {"statut": statut, "matches": ms, "note": None if all(m["verifie"] for m in ms) else "passages pas encore vérifiés par une personne: ne pas citer mot pour mot"},
            "source": src}


def zones_allowing(activite: str, rows: list[dict] | None = None) -> list[str]:
    """Zones where the activité is allowed (story 24): a permissive match and no forbidding one."""
    rows = load() if rows is None else rows
    ok = []
    for z in dict.fromkeys(str(r["zone_id"]) for r in rows):
        st = {m["statut"] for m in matches(z, activite, rows)}
        if st & PERMISSIVE and "interdite" not in st:
            ok.append(z)
    return ok
