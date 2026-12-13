import pytest

from dalila.agent.guards import bad_figures, guard_tags, strip_tags

RES = [{"data": {"lots": [{"id": "L7", "surface": 3000, "prix_m2": 85.5, "total": 256500, "zone": "Z1"}]}, "source": "dump:lots"}]


@pytest.mark.parametrize("reply", [
    "Lot de 3000 m² à 85,5 DT/m².",
    "Lot de 3 000 m² à 85.5 DT/m², soit 256 500 DT.",
    "Lot de ٣٠٠٠ م² بسعر 256.500 د.ت",
    "3000m² pour 256500 DT",
    "Soit 256 500 DT.",
])
def test_figures_from_tools_pass(reply):
    assert bad_figures(reply, RES) == []


@pytest.mark.parametrize("reply,bad", [
    ("Le prix est de 90 DT/m².", ["90"]),
    ("Total 300 000 DT", ["300 000"]),
    ("Surface 3001 m²", ["3001"]),
])
def test_invented_figures_caught(reply, bad):
    assert bad_figures(reply, RES) == bad


def test_visitor_figures_may_be_repeated():
    assert bad_figures("Je relance avec 5000 m².", [], ["non, 5000 m²"]) == []


def test_list_markers_and_tag_ids_ignored():
    assert bad_figures("1. Lot [[LOT:L7]]\n2) Zone [[ZONE:Z1]]", RES) == []


def test_tags_only_for_returned_ids():
    out = guard_tags("[[LOT:L7]] [[LOT:FAKE]] [[ZONE:Z1]] [[ZONE:Z9]] [[CHOIX:a|b]]", RES)
    assert out == "[[LOT:L7]]  [[ZONE:Z1]]  [[CHOIX:a|b]]"


def test_pdf_tag_needs_a_tool_link():
    res = [{"data": {"lien": "https://afi.tn/f.pdf"}, "source": "x"}]
    assert guard_tags("[[PDF:https://afi.tn/f.pdf|Fiche]]", res) != ""
    assert guard_tags("[[PDF:https://evil.example/x.pdf|Fiche]]", res) == ""


def test_strip_tags():
    assert strip_tags("a [[ZONE:evil]] b") == "a  b"


def test_an_unverified_zone_tag_keeps_its_name_but_loses_its_link():
    """A follow-up names a zone from the history, not from this turn's tools: no link, but the sentence stays whole."""
    from dalila.agent.guards import guard_tags
    out = guard_tags("Une conserverie dans la zone de [[ZONE:930905:ZARZOUNA]] ? [[LOT:4041]] aussi.", [])
    assert out == "Une conserverie dans la zone de ZARZOUNA ?  aussi."
