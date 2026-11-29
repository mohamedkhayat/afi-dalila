"""Zone rules matcher, on an invented fixture (the real cahiers stay out of git)."""
import pytest

from dalila.ontology import zone_rules as zr


def row(zone, sz, statut, texte, verifie=False, page=7):
    return {"zone_id": zone, "pdf": f"{zone}__cc.pdf", "page": page, "page_imprimee": page - 1, "sous_zone": sz, "article": "Article 1", "statut": statut, "texte": texte, "verifie": verifie}


ROWS = [
    row("Z1", "UIb", "interdite", "Les huileries, les tanneries et les centrales à béton.", verifie=True),
    row("Z1", "UIa", "autorisée", "Les petits métiers et l'artisanat."),
    row("Z2", "UIb", "interdite", "Toutes les activités industrielles."),
    row("Z3", "UIb", "autorisée", "Les huileries sont autorisées."),
    row("Z3", "UIa", "interdite", "Les huileries."),
    row("Z4", "UIb", "vocation", "Zone d'activités industrielles et de services, huilerie comprise."),
    row("Z5", "UIb", "sous_conditions", "Les stations de service sous réserve d'une étude d'impact."),
]


def test_olive_oil_mill_is_forbidden_in_uib_with_article_and_page():
    r = zr.lookup("Z1", "huilerie", ROWS)
    assert r["data"]["statut"] == "interdite" and r["data"]["matches"][0]["sous_zone"] == "UIb"
    m = r["data"]["matches"][0]
    assert m["article"] == "Article 1" and m["page"] == 7 and m["texte_verbatim"].startswith("Les huileries")
    assert "Z1__cc.pdf p.7" in r["source"]


@pytest.mark.parametrize("wording", ["huilerie", "huileries", "معصرة زيت", "ma3sra", "moulin à huile", "olive oil mill"])
def test_every_wording_reaches_the_same_passage(wording):
    assert zr.lookup("Z1", wording, ROWS)["data"]["statut"] == "interdite"


def test_unverified_passage_is_never_offered_as_verbatim():
    m = zr.lookup("Z3", "huilerie", ROWS)["data"]
    assert all(x["texte_verbatim"] is None for x in m["matches"] if not x["verifie"]) and m["note"]


def test_all_industrial_activities_forbidden_covers_an_industrial_project():
    r = zr.lookup("Z2", "huilerie", ROWS)["data"]
    assert r["statut"] == "interdite" and r["matches"][0]["via"] == "catégorie"


def test_mixed_sous_zones_say_which_one():
    r = zr.lookup("Z3", "huilerie", ROWS)["data"]
    assert r["statut"] == "sous_conditions" and {m["sous_zone"]: m["statut"] for m in r["matches"]} == {"UIb": "autorisée", "UIa": "interdite"}


def test_not_mentioned_is_inconnu_never_a_guess():
    r = zr.lookup("Z1", "sardine", ROWS)
    assert r["data"]["statut"] == "inconnu" and r["data"]["matches"] == []


def test_unknown_zone_is_inconnu():
    assert zr.lookup("NOPE", "huilerie", ROWS)["data"]["statut"] == "inconnu"


def test_all_three_categories_allowed_under_conditions_covers_an_industrial_project():
    rows = [row("Z6", "UIb", "sous_conditions", "Les types d'activités autorisées sous conditions dans la zone UIb: - les établissements industriels de 1ère, 2ème et de 3ème catégorie et non classés.")]
    r = zr.lookup("Z6", "huilerie", rows)["data"]
    assert r["statut"] == "sous_conditions" and r["matches"][0]["via"] == "catégorie"
    assert zr.lookup("Z6", "station de service", rows)["data"]["statut"] == "inconnu"  # not an industrial project


def test_a_forbidden_word_beats_a_category_permission_in_the_same_sous_zone():
    rows = [row("Z7", "UIb", "interdite", "Les centrales à béton, tannerie et huileries."),
            row("Z7", "UIb", "sous_conditions", "Sont autorisés: les établissements industriels de 1ère, 2ème et de 3ème catégorie.", page=8)]
    r = zr.lookup("Z7", "huilerie", rows)["data"]
    assert r["statut"] == "interdite" and [m["via"] for m in r["matches"]] == ["mot"]


def test_vocation_match_counts_as_allowed():
    assert zr.lookup("Z4", "huilerie", ROWS)["data"]["matches"][0]["via"] == "vocation"


def test_zones_allowing_proposes_a_way_forward():
    assert zr.zones_allowing("huilerie", ROWS) == ["Z4"]  # Z1 forbids, Z2 forbids, Z3 mixed with a ban
    assert zr.zones_allowing("station de service", ROWS) == ["Z5"]


def test_a_published_synonym_reaches_the_cahier_and_an_undo_takes_it_away(tmp_path, monkeypatch):
    """The learning demo: « maasra zit » is unknown, three sessions use it, it is published, the zone rule is found; undone, it is not."""
    from dalila import learning
    from dalila.learning import store
    monkeypatch.setenv("AFI_LEARNING_DB", str(tmp_path / "l.db"))
    for i in range(3):
        store.log_turn(f"t{i}", f"s{i}", "tn", "arabizi", "n7eb na3mel maasra zit f korba", False)
    assert zr.lookup("Z1", "maasra zit", ROWS)["data"]["statut"] == "inconnu"
    r = learning.submit(learning.Candidate("synonym", "projet_huilerie", "maasra zit", "aeb-Latn", source="ontologie:projet_huilerie"))
    assert r["status"] == "publiée"
    assert zr.lookup("Z1", "maasra zit", ROWS)["data"]["statut"] == "interdite"
    learning.undo(r["version"])
    assert zr.lookup("Z1", "maasra zit", ROWS)["data"]["statut"] == "inconnu"


def test_an_agro_food_project_matches_its_branch_unless_named_and_banned():
    rows = [
        {"zone_id": "K", "pdf": "k.pdf", "page": 81, "page_imprimee": "79", "sous_zone": "UIb", "article": "Nomenclature", "statut": "autorisée",
         "texte": "Industries agro-alimentaires", "verifie": False},
        {"zone_id": "B", "pdf": "b.pdf", "page": 5, "page_imprimee": "3", "sous_zone": "UIb", "article": "Art. 1", "statut": "autorisée",
         "texte": "les industries agro-alimentaires", "verifie": True},
        {"zone_id": "B", "pdf": "b.pdf", "page": 4, "page_imprimee": "2", "sous_zone": "UIb", "article": "Art. 2", "statut": "interdite",
         "texte": "les tanneries et huileries", "verifie": True},
    ]
    assert zr.zones_allowing("huilerie", rows) == ["K"]
    m = zr.matches("K", "huilerie", rows)
    assert m and m[0]["via"] == "branche"
    assert zr.zones_allowing("menuiserie", rows) == []  # not an agro-food project: the branch does not apply
