"""Answer cards: a lot comparison (« compare ces 3 lots », BF10 « comparer », grid « adaptation de la réponse ») and the reasoning
path behind a « pourquoi » answer (BF20, the ontology made visible). Every figure in a card comes from a tool."""
from dalila import tools
from dalila.agent import respond
from dalila.agent.client import FakeClient, Reply
from dalila.fixtures import KORBA, SFAX


def test_comparer_lots_puts_the_lots_side_by_side_with_their_distances(conn):
    d = tools.comparer_lots([f"{KORBA}-01", f"{SFAX}-02", "nope"])["data"]
    assert [x["lot_id"] for x in d["lots"]] == [f"{KORBA}-01", f"{SFAX}-02"] and d["introuvables"] == ["nope"]
    k = d["lots"][0]
    assert {"surface_m2", "prix_m2", "prix_total", "zone", "gouvernorat", "zdr", "distances_km"} <= set(k)
    assert k["distances_km"]["port"] == 6.0 and k["distances_km"]["autoroute"] == 25.0  # Korba fixture commodités
    assert d["moins_cher"] in (f"{KORBA}-01", f"{SFAX}-02") and d["plus_grand"] in (f"{KORBA}-01", f"{SFAX}-02")


def test_a_comparison_needs_two_to_four_lots(conn):
    assert tools.comparer_lots([f"{KORBA}-01"])["data"]["lots"] == [] or len(tools.comparer_lots([f"{KORBA}-01"])["data"]["lots"]) == 1
    assert len(tools.comparer_lots([f"{KORBA}-0{i}" for i in range(1, 7)])["data"]["lots"]) == 4


def test_a_comparison_comes_back_as_a_card(conn):
    client = FakeClient([Reply("", [{"id": "1", "name": "comparer_lots", "arguments": {"lot_ids": [f"{KORBA}-01", f"{KORBA}-02"]}}]),
                         Reply("Voici la comparaison des deux lots.")])
    r = respond("compare ces deux lots", [], "fr", {}, client=client, tools=tools.REGISTRY)
    assert r["action"]["type"] == "comparaison" and len(r["action"]["lots"]) == 2


def test_a_pourquoi_answer_carries_its_reasoning_path(conn):
    path = [{"from": "mer", "rel": "relève de", "to": "apia"}, {"from": "mer", "rel": "a besoin de", "to": "port"}]
    fake = {"pourquoi": lambda **kw: {"data": {"secteur": "mer", "path": path, "labels": {"mer": "Pêche", "apia": "APIA", "port": "Port"}}, "source": "ontologie"}}
    client = FakeClient([Reply("", [{"id": "1", "name": "pourquoi", "arguments": {"secteur": "pêche"}}]), Reply("Adressez-vous à l'APIA.")])
    r = respond("j'ai un projet de pêche, à qui m'adresser ?", [], "fr", {}, client=client, tools=fake)
    assert r["action"]["type"] == "raisonnement" and r["action"]["chemin"][0] == {"de": "Pêche", "lien": "relève de", "vers": "APIA"}


def test_pourquoi_names_every_step_in_english_and_arabic():
    from dalila.ontology import pourquoi
    noms = pourquoi("pêche")["data"]["noms"]
    assert noms["mer"] == {"fr": "Produits de la mer", "en": "Seafood and fishing", "ar": "منتوجات البحر"}
    assert noms["apia"]["ar"] == "وكالة النهوض بالاستثمارات الفلاحية"
    assert noms["port"]["en"] == "port" and noms["port"]["ar"] == "ميناء"


def test_the_reasoning_card_carries_the_names_in_the_visitors_languages(conn):
    path = [{"from": "mer", "rel": "relève de", "to": "apia"}]
    noms = {"mer": {"fr": "Pêche", "ar": "منتوجات البحر"}, "apia": {"fr": "APIA", "ar": "وكالة النهوض بالاستثمارات الفلاحية"}}
    fake = {"pourquoi": lambda **kw: {"data": {"secteur": "mer", "path": path, "labels": {"mer": "Pêche", "apia": "APIA"}, "noms": noms}, "source": "ontologie"}}
    client = FakeClient([Reply("", [{"id": "1", "name": "pourquoi", "arguments": {"secteur": "pêche"}}]), Reply("Adressez-vous à l'APIA.")])
    card = respond("j'ai un projet de pêche, à qui m'adresser ?", [], "fr", {}, client=client, tools=fake)["action"]
    assert card["chemin"][0] == {"de": "Pêche", "lien": "relève de", "vers": "APIA"}  # the steps keep their shape
    assert card["noms"]["Pêche"]["ar"] == "منتوجات البحر" and card["noms"]["APIA"]["ar"] == "وكالة النهوض بالاستثمارات الفلاحية"


def test_a_demande_wins_over_the_other_cards(conn):
    form = {"lot_id": f"{KORBA}-01"}
    fake = {"preparer_demande": lambda **kw: {"data": {"formulaire": form, "submitted": False, "manque": []}, "source": "afi"},
            "comparer_lots": tools.comparer_lots}
    client = FakeClient([Reply("", [{"id": "1", "name": "comparer_lots", "arguments": {"lot_ids": [f"{KORBA}-01", f"{KORBA}-02"]}},
                                    {"id": "2", "name": "preparer_demande", "arguments": {"faits": form}}]), Reply("Voici.")])
    assert respond("prépare la demande pour le moins cher", [], "fr", {}, client=client, tools=fake)["action"]["type"] == "demande"


def test_a_comparison_and_its_qr_code_are_served(make_client):
    c = make_client()
    d = c.get("/api/comparer", params={"lots": f"{KORBA}-01,{KORBA}-02"}).json()
    assert len(d["lots"]) == 2
    assert c.get("/api/comparer", params={"lots": f"{KORBA}-01"}).status_code == 422
    r = c.get("/api/qr", params={"texte": "https://dalila.example/#/comparer?lots=1,2"})
    assert r.status_code == 200 and r.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert c.get("/api/qr", params={"texte": "javascript:alert(1)"}).status_code == 422
