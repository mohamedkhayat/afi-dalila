import shutil

import pytest
from rdflib import RDF

from dalila.ontology import FAMILY_QUERIES, PREFIX, find_concepts, graph, pourquoi
from dalila.ontology.build import AFI, FAMILIES, build_graph
from dalila.ontology.check import check


@pytest.mark.parametrize("family", sorted(FAMILY_QUERIES))
def test_one_sparql_query_per_family_answers(family):
    g, _ = graph()
    assert len(list(g.query(PREFIX + FAMILY_QUERIES[family]))) >= 1


def test_nine_families_each_populated():
    g, _ = graph()
    for f in FAMILIES:
        assert (None, RDF.type, AFI[f]) in g
    assert len(FAMILIES) == 9


def test_labels_in_many_languages():
    g, _ = graph()
    langs = {o.language for _, _, o in g.triples((AFI.port, None, None)) if hasattr(o, "language") and o.language}
    assert {"fr", "en", "ar", "aeb", "aeb-Latn", "de", "tr"} <= langs


@pytest.mark.parametrize("word", ["terrain", "plot", "أرض", "9at3a", "Grundstück", "arsa"])
def test_terrain_in_every_wording_is_one_concept(word):
    assert "lot_generique" in find_concepts(f"n7eb {word} f sfax")


@pytest.mark.parametrize("text,secteur", [("3andi projet sardine", "mer"), ("عندي مشروع سردين", "mer"), ("نحب نحل معصرة زيت", "huiles")])
def test_pourquoi_reaches_secteur_from_any_wording(text, secteur):
    assert pourquoi(text)["data"]["secteur"] == secteur


def test_pourquoi_fishing_points_to_apia_and_port():
    d = pourquoi("mer", "z1")["data"]
    assert "apia" in {o["id"] for o in d["organismes"]} and "port" in {c["id"] for c in d["commodites"]}
    assert d["path"] and pourquoi("mer")["source"]


def test_pourquoi_does_not_echo_model_arguments():
    assert "FAKE-ZONE-99" not in str(pourquoi("mer", "FAKE-ZONE-99"))


def test_pourquoi_unknown_is_empty_not_a_guess():
    assert pourquoi("zzz qqq")["data"]["secteur"] is None


def test_published_synonym_is_understood():
    assert find_concepts("n7eb 5edma") == []
    assert "mer" in find_concepts("n7eb 5edma", [("mer", "5edma", "aeb-Latn")])


def test_consistent_ontology_passes():
    assert check(build_graph())["consistent"]


def test_individual_in_two_families_is_inconsistent():
    g = build_graph()
    g.add((AFI.port, RDF.type, AFI.Organisme))
    assert not check(g)["consistent"]


@pytest.mark.skipif(not shutil.which("java"), reason="HermiT needs a JRE")
def test_hermit_runs():
    assert check(build_graph())["engine"] == "hermit"


def test_the_turtle_export_loads_without_error():
    """BNF19: « l'export Turtle se charge sans erreur »."""
    from pathlib import Path
    from rdflib import Graph
    g = Graph().parse(Path(__file__).resolve().parents[2] / "dalila" / "ontology" / "dalila.ttl", format="turtle")
    assert len(g) > 500
