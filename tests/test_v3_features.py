"""Round 3 features from DALILA.pptx: lots recommended with their reasons (slides 7, 10), regions compared (slide 5), the adviser
hand-off (slide 12), the dossier check and « comment la déposer » (slides 4, 13), and the degraded mode without the model (slide 12)."""
import pytest

from dalila import tools
from dalila.agent import respond
from dalila.agent.client import FakeClient, Reply, Unavailable
from dalila.fixtures import KORBA, SFAX, SIDI_BOUZID, SOLIMAN, SOUSSE

H = {"X-Agent-Token": "test-token"}


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    from dalila.routers import depot
    depot._hits.clear()


# 1. recommander_lots
def test_a_huilerie_is_never_recommended_where_the_cahier_forbids_it(conn):
    d = tools.recommander_lots(activite="huilerie", surface_m2=3000)["data"]
    zones = [r["zone_id"] for r in d["lots"]]
    assert KORBA not in zones                       # « les huileries » interdites en UIb
    assert zones[0] == SOLIMAN                      # the one cahier that allows them comes first
    regle = next(x for x in d["lots"][0]["raisons"] if x["critere"] == "regle")
    assert regle["etat"] == "autorisee" and regle["page"] == 18 and regle["sous_zone"] == "UIb"
    assert len(d["lots"]) <= 3 and len(set(zones)) == len(zones)  # one lot per zone: zones to choose between


def test_each_recommended_lot_says_why_with_the_data(conn):
    d = tools.recommander_lots(activite="pêche", surface_m2=3000, near=["port"])["data"]
    best = d["lots"][0]
    kinds = {x["critere"] for x in best["raisons"]}
    assert {"surface", "commodite", "prix"} <= kinds
    port = next(x for x in best["raisons"] if x["critere"] == "commodite" and x["type"] == "port")
    assert port["distance_km"] in (6.0, 7.0, 8.0)   # Korba, Sfax or Sousse: the fixture's ports
    assert d["secteur"] and d["commodites_utiles"]


def test_a_recommendation_comes_back_as_a_card(conn):
    client = FakeClient([Reply("", [{"id": "1", "name": "recommander_lots", "arguments": {"activite": "huilerie", "surface_m2": 3000}}]),
                         Reply("Voici les zones adaptées.")])
    r = respond("Je veux une huilerie, 3000 m²", [], "fr", {}, client=client)
    assert r["action"]["type"] == "recommandation" and r["action"]["lots"][0]["zone_id"] == SOLIMAN


# 5. comparer_regions
def test_regions_are_compared_on_the_afi_data(conn):
    d = tools.comparer_regions(gouvernorats=["Nabeul", "Sfax", "Sidi Bouzid"])["data"]
    by = {r["gouvernorat"]: r for r in d["regions"]}
    assert by["Nabeul"]["lots_disponibles"] == 6 and by["Nabeul"]["prix_m2_min"] == 82 and by["Nabeul"]["prix_m2_max"] == 120
    assert by["Sidi Bouzid"]["zdr"] is True and by["Sfax"]["zdr"] is False
    assert d["regions"][0]["gouvernorat"] == "Sidi Bouzid"  # a ZDR region first: the State's aid lowers the land price


def test_regions_can_be_compared_for_an_activity(conn):
    by = {r["gouvernorat"]: r for r in tools.comparer_regions(gouvernorats=["Nabeul", "Sfax"], activite="huilerie")["data"]["regions"]}
    assert by["Nabeul"]["zones_autorisant"] == 1 and by["Sfax"]["zones_autorisant"] == 0


def test_a_region_comparison_comes_back_as_a_card(conn):
    client = FakeClient([Reply("", [{"id": "1", "name": "comparer_regions", "arguments": {"gouvernorats": ["Nabeul", "Sfax"]}}]), Reply("Voici.")])
    assert respond("Which region gives me the best incentives?", [], "en", {}, client=client)["action"]["type"] == "regions"


# 2. adviser hand-off
def test_dalila_proposes_a_call_back_and_never_sends_it_herself(conn):
    client = FakeClient([Reply("", [{"id": "1", "name": "demander_conseiller", "arguments": {
        "resume": "Projet d'huilerie, 3000 m², cherche une zone près de Sfax.", "questions": ["délai d'affectation"]}}]), Reply("Un conseiller peut vous rappeler.")])
    card = respond("je veux parler à quelqu'un de l'AFI", [], "fr", {}, client=client)["action"]
    assert card["type"] == "rappel" and card["envoye"] is False and "huilerie" in card["resume"]


def test_a_call_back_reaches_the_agent_de_l_afi_only_with_consent(make_client):
    c = make_client()
    assert c.post("/carte/rappels", json={"resume": "Projet textile", "contact": "+216 20 000 000", "consentement": False}).status_code == 422
    r = c.post("/carte/rappels", json={"resume": "Projet textile", "contact": "+216 20 000 000", "consentement": True, "questions": ["prix"]})
    assert r.status_code == 200 and r.json()["statut"] == "a_traiter"
    listed = c.get("/agent-afi/rappels", headers=H).json()
    assert listed[0]["resume"] == "Projet textile" and listed[0]["statut"] == "a_traiter"
    assert c.post(f"/agent-afi/rappels/{listed[0]['n']}/traite", headers=H).json()["statut"] == "traite"
    assert c.get("/agent-afi/rappels", headers={"X-Agent-Token": "wrong"}).status_code == 401


# 3. dossier check and « comment la déposer »
def test_comment_la_deposer_gives_the_fiche_of_the_lot_s_case(make_client):
    c = make_client()
    zdr = c.get("/carte/depot", params={"zone_id": SIDI_BOUZID}).json()
    assert zdr["variante"] == "zdr" and "4 mois" in zdr["etapes"] and zdr["lieu"] == "Bureau régional de l'AFI"
    assert [p["texte"] for p in zdr["pieces"]] == ["Demande", "registre de commerce", "étude du projet"]
    assert c.get("/carte/depot", params={"zone_id": SOUSSE}).json()["variante"] == "littoral_grand_tunis"
    assert c.get("/carte/depot", params={"lot_id": f"{SIDI_BOUZID}-01"}).json()["variante"] == "zdr"  # a confirmed demande knows its lot


def test_the_dossier_check_says_which_pieces_are_there_and_which_are_missing(make_client):
    c = make_client()
    files = [("fichiers", ("rc.txt", "Registre de commerce n° B123 - Société Olea".encode(), "text/plain")),
             ("fichiers", ("etude.txt", "Étude technico-économique du projet d'huilerie".encode(), "text/plain"))]
    r = c.post("/carte/dossier/verifier", params={"zone_id": SOUSSE}, files=files).json()
    state = {p["texte"]: p["etat"] for p in r["pieces"]}
    assert state["registre de commerce"] == "fourni" and state["étude technico-économique"] == "fourni"
    assert state["Demande"] == "manquant" and state["attestation fiscale"] == "manquant"
    assert r["manquants"] == 2


def test_the_real_fiche_s_phases_are_read_as_pieces_and_payments():
    from dalila.tools.dossier import pieces
    txt = ("I. Phase de réservation : demande d'acquisition d'un lot industriel ; étude économique et technique du projet.\n"
           "II. Phase de paiement : prix du lot industriel ; frais de rédaction du contrat de vente")
    items = pieces(txt)
    assert [(p["phase"], p["texte"]) for p in items if p["type"] == "piece"] == [
        ("Phase de réservation", "demande d'acquisition d'un lot industriel"), ("Phase de réservation", "étude économique et technique du projet")]
    assert [p["texte"] for p in items if p["type"] == "paiement"] == ["prix du lot industriel", "frais de rédaction du contrat de vente"]


# 4. degraded mode
def test_without_the_model_a_lot_search_still_gets_real_lots(conn):
    r = respond("Je cherche un lot de 3000 m² à Sousse", [], "fr", {}, client=FakeClient([Unavailable("timeout")]))
    assert r["source"] == "mode_degrade"
    assert "[[LOT:" in r["message"] and "Sousse" in r["message"]
    assert "mode simplifié" in r["message"]


def test_without_the_model_another_question_gets_the_unavailable_answer(conn):
    r = respond("Quelles sont les incitations fiscales ?", [], "fr", {}, client=FakeClient([Unavailable("timeout")]))
    assert r["source"] == "agent_indisponible"


def test_the_degraded_mode_reads_arabic_and_english(conn):
    from dalila.tools.fallback import parse
    assert parse("نحب أرض 3000 متر في صفاقس قريب من الميناء") == {"gouvernorat": "Sfax", "surface_min": 2400, "surface_max": 3600, "near": "port"}
    assert parse("I need a plot near the airport in Sousse, cheapest") == {"gouvernorat": "Sousse", "near": "aeroport", "sort": "prix_asc"}
    assert parse("Bonjour") is None


# review fixes
def test_a_commodite_without_a_distance_does_not_break_a_recommendation(conn):
    conn.execute("INSERT INTO commodites(zone_id, type, nom, distance_km) VALUES (?, 'gaz', 'Réseau sans distance', NULL)", (SFAX,))
    d = tools.recommander_lots(activite="pêche", surface_m2=3000, near=["gaz"])["data"]
    assert d["lots"]  # no TypeError; the gaz of that zone is « inconnu »


def test_a_lot_in_a_forbidding_sous_zone_is_never_recommended_even_if_another_sous_zone_allows(conn):
    conn.execute("INSERT INTO zone_rules(zone_id, pdf, page, page_imprimee, sous_zone, article, statut, texte, verifie) VALUES (?,?,?,?,?,?,?,?,?)",
                 (KORBA, "990001__korba.pdf", 31, "19", "UIa", "Article 6", "autorisée", "les huileries artisanales", 1))
    d = tools.recommander_lots(activite="huilerie")["data"]
    korba = [l for l in d["lots"] if l["zone_id"] == KORBA]
    assert all(l["sous_zone"] == "UIa" for l in korba)  # UIb forbids huileries: none of its lots
    if korba:
        regle = next(r for r in korba[0]["raisons"] if r["critere"] == "regle")
        assert regle["sous_zone"] == "UIa" and regle["etat"] == "autorisee"


def test_the_degraded_mode_reads_one_surface_not_two_numbers_glued():
    from dalila.tools.fallback import parse
    assert parse("lot 12, 3000 m2 à Sfax")["surface_min"] == 2400
    assert parse("un lot de 3 000 m² à Sfax")["surface_max"] == 3600


def test_the_degraded_mode_answers_only_a_lot_search(conn):
    from dalila.tools.fallback import answer, parse
    assert parse("Quels documents pour un lot à Sfax ?") is None      # a procedure question: the AFI contact, not a lot list
    assert parse("نحب أرض بصفاقس")["gouvernorat"] == "Sfax"           # the prefix ب
    assert parse("الاستثمار في تونس") is None                          # Tunisia the country, and no lot asked
    assert answer("n7eb ard fi Sousse", "tn", "arabizi") is None       # arabizi: the arabizi « indisponible » answer, not Arabic script


def test_figures_the_model_invents_in_a_call_back_summary_are_blanked(conn):
    client = FakeClient([Reply("", [{"id": "1", "name": "demander_conseiller", "arguments": {"resume": "Projet textile, budget annoncé 777 DT le m²."}}]), Reply("D'accord.")])
    card = respond("je veux parler à un conseiller", [], "fr", {}, client=client)["action"]
    assert "777" not in card["resume"]


def test_one_document_counts_for_one_piece_only(make_client):
    c = make_client()
    files = [("fichiers", ("rc.txt", "Registre de commerce et attestation fiscale".encode(), "text/plain"))]
    r = c.post("/carte/dossier/verifier", params={"zone_id": SOUSSE}, files=files).json()
    assert r["fournis"] == 1


def test_a_document_to_provide_listed_with_the_payments_is_still_a_piece():
    from dalila.tools.dossier import pieces
    items = pieces("I. Phase de réservation : demande d'acquisition.\nII. Phase de paiement : prix du lot industriel ; validation de l'étude d'impact environnemental par l'ANPE")
    kinds = {p["texte"]: p["type"] for p in items}
    assert kinds["prix du lot industriel"] == "paiement" and kinds["validation de l'étude d'impact environnemental par l'ANPE"] == "piece"


def test_a_handled_call_back_forgets_the_contact_and_the_route_is_rate_limited(make_client):
    c = make_client()
    n = c.post("/carte/rappels", json={"resume": "Projet", "contact": "+216 20 000 000", "consentement": True}).json()["n"]
    assert c.post(f"/agent-afi/rappels/{n}/traite", headers=H).json()["contact"] == ""
    codes = [c.post("/carte/rappels", json={"resume": "x", "contact": "abc", "consentement": True}).status_code for _ in range(12)]
    assert 429 in codes


def test_the_dossier_can_be_prepared_before_any_demande_by_choosing_the_case(make_client):
    c = make_client()
    assert c.get("/carte/depot", params={"variante": "zdr"}).json()["lieu"] == "Bureau régional de l'AFI"
    files = [("fichiers", ("rc.txt", "Registre de commerce".encode(), "text/plain"))]
    assert c.post("/carte/dossier/verifier", params={"variante": "littoral_grand_tunis"}, files=files).json()["fournis"] == 1
    assert c.get("/carte/depot", params={"variante": "autre"}).status_code == 422
