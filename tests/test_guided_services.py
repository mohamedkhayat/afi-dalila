"""Guided services (BF22–BF24): from a cold start, in at most one question, to the right fiche; guardrails on the fiche."""
import pytest

from dalila import tools
from dalila.fixtures import KORBA, SIDI_BOUZID

ALL = ["acquisition", "enchere", "attestation_insertion_hypotheque", "mainlevee", "acte_de_precision", "autorisation_de_vente",
       "attestation_situation_fonciere", "copie_conforme"]
BUT = {"attestation_insertion_hypotheque": "pret_bancaire", "mainlevee": "pret_rembourse", "acte_de_precision": "titre_foncier_separe",
       "autorisation_de_vente": "revente_leasing", "attestation_situation_fonciere": "statut_terrain", "copie_conforme": "copie"}


def g(faits):
    return tools.guide_service(faits)["data"]


def test_cold_start_asks_one_question_with_choice_tags(conn):
    d = g({})
    assert len(d["services"]) == 8 and d["service_trouve"] is None
    q = d["question_suggeree"]
    assert q["fait"] == "objet" and len(q["options"]) == 3
    assert all(o["tag"] == f"[[CHOIX:{o['label']}]]" for o in q["options"])


@pytest.mark.parametrize("service", ALL)
def test_each_of_the_8_services_is_reached_from_a_cold_start_in_at_most_two_questions(conn, service):
    faits = {}
    for _ in range(3):
        d = g(faits)
        if d["service_trouve"]:
            break
        q = d["question_suggeree"]
        assert q, "no way forward"
        # the visitor picks the option that leads to the service
        wanted = {"acquisition": {"objet": "acheter", "region": "zdr"}, "enchere": {"objet": "enchere"}}.get(service, {"objet": "document", "but": BUT.get(service)})
        faits[q["fait"]] = wanted[q["fait"]]
    assert d["service_trouve"] == service


def test_a_bank_loan_goes_straight_to_hypotheque_with_no_question(conn):
    d = g({"but": "pret_bancaire"})
    assert d["service_trouve"] == "attestation_insertion_hypotheque" and d["question_suggeree"] is None


def test_document_asks_the_purpose_next(conn):
    d = g({"objet": "document"})
    assert d["question_suggeree"]["fait"] == "but" and len(d["services"]) == 6


def test_a_zdr_lot_answers_the_region_question_through_the_zone(conn):
    d = g({"objet": "acheter", "zone_id": SIDI_BOUZID})
    assert d["service_trouve"] == "acquisition" and d["faits_infere"] == {"region": "zdr"}
    d = g({"objet": "acheter", "zone_id": KORBA})
    assert d["faits_infere"] == {"region": "littoral_grand_tunis"}


def test_acquisition_without_region_still_asks_zdr_or_littoral(conn):
    d = g({"objet": "acheter"})
    assert d["manquants"] == ["region"] and {o["valeur"] for o in d["question_suggeree"]["options"]} == {"zdr", "littoral_grand_tunis"}


def test_questions_follow_the_visitors_language(conn):
    assert g({"lang": "en"})["question_suggeree"]["texte"] == "What do you want to do?"
    assert "ماذا" in g({"lang": "tn"})["question_suggeree"]["texte"]


def test_fiche_refuses_until_the_distinguishing_fact_is_known(conn):
    d = tools.fiche_service("acquisition", {})["data"]
    assert d["refus"] and d["manquants"] == ["region"] and d["question_suggeree"]["options"]


def test_two_variants_of_the_acquisition_fiche(conn):
    zdr = tools.fiche_service("acquisition", {"region": "zdr"})
    lit = tools.fiche_service("acquisition", {"zone_id": KORBA})
    assert zdr["source"] == "connaissance#13" and lit["source"] == "connaissance#15"
    assert zdr["data"]["variante"] == "zdr" and lit["data"]["variante"] == "littoral_grand_tunis"
    assert zdr["data"]["frais"] != lit["data"]["frais"]


@pytest.mark.parametrize("service", ALL[1:])
def test_every_other_fiche_is_quoted_with_its_fields_and_pdf_tag(conn, service):
    d = tools.fiche_service(service, {})["data"]
    assert not d["refus"]
    assert all(d[k] for k in ("conditions", "etapes", "pieces", "frais", "lieu", "lien"))
    assert d["tag_pdf"] == f"[[PDF:{d['lien']}]]"


def test_fees_are_the_fiches_own_words(conn):
    assert tools.fiche_service("mainlevee", {})["data"]["frais"] == "Frais : 30 dinars"


def test_unknown_service_refused(conn):
    assert tools.fiche_service("remboursement_tva", {})["data"]["raison"] == "service_inconnu"


def test_unlisted_request_gives_contact_and_is_recorded_in_the_needs_analysis(conn):
    from dalila import learning

    d = tools.contact_afi("Je veux un permis de construire pour mon usine", "fr")["data"]
    assert d["contact"]["email"] and d["besoin_enregistre"]
    assert [(n["besoin"], n["count"]) for n in learning.needs()] == [("Je veux un permis de construire pour mon usine", 1)]
    tools.contact_afi()  # a plain contact request records nothing
    assert learning.needs()[0]["count"] == 1


def test_a_detour_mid_flow_still_ends_at_the_right_fiche(conn):
    faits = {"objet": "document"}
    assert g(faits)["question_suggeree"]["fait"] == "but"
    tools.get_zone(KORBA)  # the detour: a question about a zone
    tools.search_lots(near="port")
    faits["but"] = "pret_rembourse"
    assert g(faits)["service_trouve"] == "mainlevee"
    assert tools.fiche_service("mainlevee", faits)["source"] == "connaissance#20"


def test_a_new_service_is_one_tree_node_and_one_fiche(conn, monkeypatch):
    import copy

    from dalila.tools import services

    t = copy.deepcopy(services.tree())
    t["services"].append({"id": "certificat_x", "nom": {"fr": "Certificat X"}, "quand": {"objet": "document", "but": "certificat_x"}})
    monkeypatch.setattr(services, "tree", lambda: t)
    conn.execute("INSERT INTO fiches(service, variante, conditions, source) VALUES ('certificat_x', '', 'c', 'connaissance#99')")
    assert g({"objet": "document", "but": "certificat_x"})["service_trouve"] == "certificat_x"
    assert tools.fiche_service("certificat_x")["data"]["conditions"] == "c"


@pytest.mark.parametrize("lang,question", [("de", "Was möchten Sie tun?"), ("tr", "Ne yapmak istiyorsunuz?")])
def test_german_and_turkish_visitors_get_the_question_in_their_language(conn, lang, question):
    d = g({"lang": lang})
    assert d["question_suggeree"]["texte"] == question
    assert all(o["label"] != o["valeur"] for o in d["question_suggeree"]["options"])


@pytest.mark.parametrize("lang", ["de", "tr"])
def test_every_question_option_and_service_name_exists_in_german_and_turkish(lang):
    from dalila.tools.services import tree

    t = tree()
    for q in t["questions"].values():
        assert q[lang] and all(o[lang] for o in q["options"])
    assert all(s["nom"][lang] for s in t["services"])


def test_a_link_without_scheme_becomes_a_clickable_pdf_tag(conn):
    conn.execute("UPDATE fiches SET lien = 'www.afi.example/fr/nos-services/' WHERE service = 'mainlevee'")
    d = tools.fiche_service("mainlevee")["data"]
    assert d["lien"] == "https://www.afi.example/fr/nos-services/"  # the guard keeps a PDF tag only for an https link a tool returned
    assert d["tag_pdf"] == "[[PDF:https://www.afi.example/fr/nos-services/]]"


@pytest.mark.parametrize("faits,service", [
    ({"objet": "document pour prêt bancaire"}, "attestation_insertion_hypotheque"),
    ({"but": "la banque me demande un papier pour mon crédit"}, "attestation_insertion_hypotheque"),
    ({"objet": "وثيقة للقرض من البنك"}, "attestation_insertion_hypotheque"),
    ({"objet": "wra9a lel kridi mta3 el bank"}, "attestation_insertion_hypotheque"),
    ({"objet": "j'ai remboursé mon prêt, mainlevée"}, "mainlevee"),
    ({"objet": "participer à une enchère"}, "enchere"),
    ({"objet": "acheter un lot", "zdr": True}, "acquisition"),
])
def test_facts_in_the_visitors_own_words_reach_the_service(conn, faits, service):
    assert g(faits)["service_trouve"] == service


def test_the_question_hands_the_model_ready_choice_labels(conn):
    q = g({})["question_suggeree"]
    assert q["choix"] == "Acheter un lot|Obtenir un document pour un lot que je détiens|Participer à une vente aux enchères"
