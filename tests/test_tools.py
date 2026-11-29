"""The tools are the contract between the tracks: `{data, source}`, figures straight from the data, no holder."""
import json

import pytest

from dalila import tools
from dalila.fixtures import KORBA, SFAX, SIDI_BOUZID, SOLIMAN, SOUSSE


def shape(out):
    assert set(out) == {"data", "source"} and out["source"]
    return out["data"]


def test_search_lots_returns_only_available_lots_with_figures(conn):
    d = shape(tools.search_lots(sort="prix_m2_asc", limit=50))
    assert d["total"] == 14 and all(l["lot_id"] for l in d["lots"])
    assert {"surface_m2", "prix_m2", "prix_total", "sous_zone", "zdr"} <= set(d["lots"][0])
    l = next(l for l in d["lots"] if l["lot_id"] == f"{KORBA}-02")
    assert l["prix_total"] == 3000 * 98


def test_search_lots_by_gouvernorat_surface_and_price(conn):
    d = shape(tools.search_lots(gouvernorat="nabeul", surface_min=3000, prix_max_m2=90))
    assert [l["lot_id"] for l in d["lots"]] == [f"{SOLIMAN}-02", f"{SOLIMAN}-01"]  # 82, 85 per m²
    assert all(l["surface_m2"] >= 3000 and l["prix_m2"] <= 90 for l in d["lots"])


def test_one_sentence_is_enough_for_a_lot_near_a_port_the_cheapest(conn):
    d = shape(tools.search_lots(surface_min=3000, near="port", sort="prix_m2_asc"))
    assert d["lots"][0]["lot_id"] == f"{KORBA}-02" and d["lots"][0]["distance_km"] == 6  # cheapest within 30 km of a port
    near = shape(tools.search_lots(surface_min=3000, near={"type": "port", "max_km": 10}, sort="prix_m2_asc"))
    assert {l["zone_id"] for l in near["lots"]} == {SFAX, SOUSSE, KORBA}

def test_search_lots_sorts_and_understands_arabic_and_accents(conn):
    d = shape(tools.search_lots(near="ميناء", sort="distance_asc"))
    assert d["lots"][0]["distance_km"] == min(l["distance_km"] for l in d["lots"])
    assert shape(tools.search_lots(gouvernorat="SIDI BOUZID"))["total"] == 2
    assert [l["surface_m2"] for l in shape(tools.search_lots(sort="surface_desc"))["lots"]][:2] == [6000, 5000]


def test_zone_filter_by_name_or_id(conn):
    assert shape(tools.search_lots(zone=SFAX))["total"] == 3
    assert shape(tools.search_lots(zone="Soliman"))["total"] == 3


def test_get_zone(conn):
    d = shape(tools.get_zone(SOUSSE))
    assert d["gouvernorat"] == "Sousse" and not d["zdr"] and d["lat"] and d["cahier_des_charges"]
    assert {"type": "port", "nom": "Port de Sousse (fixture)", "distance_km": 8.0} in d["commodites"]
    assert {"categorie": "centre_de_vie", "nom": "Centre de vie", "distance_km": 0.0} in d["services"] and d["lots_disponibles"] == 3
    assert shape(tools.get_zone(SIDI_BOUZID))["zdr"] is True
    assert shape(tools.get_zone("Korba"))["zone_id"] == KORBA
    assert shape(tools.get_zone("nope"))["erreur"] == "zone_introuvable"


def test_voisinage_is_by_secteur_only(conn):
    d = shape(tools.voisinage(f"{SOLIMAN}-01"))
    assert {s["secteur"] for s in d["secteurs"]} == {"huiles", "froid_stockage"}
    flat = json.dumps(d, ensure_ascii=False)
    assert "-0" not in flat.replace(d["lot_id"], "")  # no neighbour lot id
    assert shape(tools.voisinage("zzz"))["erreur"] == "lot_introuvable"


def test_zone_rules_forbidden_with_article_and_page_verbatim_when_checked(conn):
    d = shape(tools.zone_rules(KORBA, "huileries"))
    assert d["statut"] == "interdite"
    m = d["matches"][0]
    assert (m["sous_zone"], m["page"], m["texte_verbatim"], m["verifie"]) == ("UIb", 24, "les huileries", True)
    assert "Article 1" in m["article"]


def test_zone_rules_understands_singular_and_allowed_elsewhere(conn):
    assert shape(tools.zone_rules(KORBA, "huilerie"))["statut"] == "interdite"
    assert shape(tools.zone_rules(SOLIMAN, "huileries"))["statut"] == "autorisée"


def test_unverified_rule_is_never_quoted_verbatim(conn):
    d = shape(tools.zone_rules(SOUSSE, "abattoirs"))
    assert d["statut"] == "interdite" and d["matches"][0]["texte_verbatim"] is None and d["note"]


def test_unknown_activity_is_inconnu_with_the_contact_never_a_guess(conn):
    d = shape(tools.zone_rules(KORBA, "piscine olympique"))
    assert d["statut"] == "inconnu" and d["matches"] == [] and d["contact"]["email"]
    assert shape(tools.zone_rules("no-zone", "huileries"))["statut"] == "inconnu"


def test_zone_rules_filtered_by_sous_zone(conn):
    assert shape(tools.zone_rules(KORBA, "huileries", sous_zone="UIa"))["statut"] == "inconnu"
    assert shape(tools.zone_rules(KORBA, "huileries", sous_zone="UIb"))["statut"] == "interdite"


def test_every_tool_is_registered_with_the_contract_names():
    assert set(tools.REGISTRY) == {"search_lots", "get_zone", "zone_rules", "voisinage", "guide_service", "fiche_service", "search_sources", "contact_afi",
                                   "qualifier_projet", "etude_projet", "preparer_demande", "zones_autorisant", "comparer_lots", "proposer_alerte",
                                   "recommander_lots", "comparer_regions", "demander_conseiller"}


@pytest.mark.parametrize("name,args", [("search_lots", {}), ("get_zone", {"zone_id": KORBA}), ("zone_rules", {"zone_id": KORBA, "activite": "x"}),
                                       ("voisinage", {"lot_id": f"{KORBA}-01"}), ("guide_service", {"faits": {}}), ("fiche_service", {"service": "mainlevee"}),
                                       ("search_sources", {"query": "apii"}), ("contact_afi", {})])
def test_every_tool_returns_data_and_source(conn, name, args):
    shape(tools.REGISTRY[name](**args))


def test_no_holder_anywhere_in_the_database(conn):
    from dalila import db

    for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
        assert not any("promoteur" in c.lower() or "projet" in c.lower() for c in db.table_columns(conn, t)), t


def test_inconnu_carries_the_afi_contact(conn):
    d = shape(tools.zone_rules(KORBA, "piscine olympique"))
    assert d["statut"] == "inconnu" and d["contact"]["email"] == "contact@afi.example"


def test_near_a_port_means_near_by_default_and_the_brains_sort_names_work(conn):
    d = shape(tools.search_lots(surface_min=3000, near="port", sort="prix_asc"))
    assert d["lots"] and all(l["distance_km"] <= 30 for l in d["lots"])  # Soliman's port at 38 km is not « près d'un port »
    assert d["tri"] == "prix_m2_asc"
    assert shape(tools.search_lots(sort="prix_desc"))["tri"] == "prix_m2_desc"
    assert shape(tools.search_lots(near={"type": "port", "max_km": 50}, surface_min=3000))["total"] > d["total"]


def test_zones_autorisant_lists_zones_whose_cahier_allows_the_activite(conn):
    d = shape(tools.zones_autorisant("huilerie"))
    assert [z["zone_id"] for z in d["zones"]] == [SOLIMAN]  # Korba forbids it in UIb: never listed
    z = d["zones"][0]
    assert z["statut"] == "autorisée" and z["nom"] and z["gouvernorat"] and "lots_disponibles" in z
    assert d["contact"]  # zones whose cahier says nothing are not « interdites »: the AFI decides
    assert shape(tools.zones_autorisant("huilerie", gouvernorat="Sfax"))["zones"] == []
    assert shape(tools.zones_autorisant("piscine olympique"))["zones"] == []


def test_zones_autorisant_lists_silent_cahiers_apart_never_as_allowed(conn):
    d = shape(tools.zones_autorisant("abattoir"))  # Sousse forbids it; Soliman allows the agro-food branch; Korba, Sfax say nothing
    assert [z["zone_id"] for z in d["zones"]] == [SOLIMAN]
    assert SOUSSE not in {z["zone_id"] for z in d["sans_mention"] + d["zones"]}
    assert {KORBA, SFAX} <= {z["zone_id"] for z in d["sans_mention"]}
    assert all(z["statut"] == "inconnu" for z in d["sans_mention"])
