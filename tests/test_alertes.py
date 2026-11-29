"""Promoteur alerts: « préviens-moi si un lot de 3000 m² se libère à Sousse ». Dalila proposes the alert; the promoteur's own button
creates it; « mes alertes » shows the lots that match now and were not there when the alert was made."""
from dalila import tools
from dalila.agent import respond
from dalila.agent.client import FakeClient, Reply


def test_proposer_alerte_returns_the_criteria_and_what_matches_today(conn):
    d = tools.proposer_alerte({"gouvernorat": "Nabeul", "surface_min": 2000})["data"]
    assert d["criteres"] == {"gouvernorat": "Nabeul", "surface_min": 2000} and d["correspondent_aujourdhui"] >= 1
    assert tools.proposer_alerte({"couleur": "rouge"})["data"]["criteres"] == {}  # unknown criteria are dropped, never stored


def test_an_alert_proposal_comes_back_as_a_card(conn):
    client = FakeClient([Reply("", [{"id": "1", "name": "proposer_alerte", "arguments": {"criteres": {"gouvernorat": "Nabeul"}}}]),
                         Reply("Je peux vous prévenir.")])
    r = respond("préviens-moi si un lot se libère à Nabeul", [], "fr", {}, client=client, tools=tools.REGISTRY)
    assert r["action"]["type"] == "alerte" and r["action"]["criteres"] == {"gouvernorat": "Nabeul"}


def test_the_promoteur_creates_an_alert_and_sees_only_new_lots(make_client, conn):
    c = make_client()
    assert c.post("/carte/promoteur/alertes", json={"criteres": {"gouvernorat": "Nabeul"}}).status_code == 401
    c.post("/carte/promoteur/login", json={"identifiant": "demo"})
    a = c.post("/carte/promoteur/alertes", json={"criteres": {"gouvernorat": "Nabeul", "couleur": "x"}}).json()
    assert a["criteres"] == {"gouvernorat": "Nabeul"} and a["nouveaux"] == []
    lot = conn.execute("SELECT l.lot_id FROM lots l JOIN zones z USING(zone_id) WHERE z.gouvernorat = 'Nabeul' AND l.statut != 'disponible' LIMIT 1").fetchone()
    if lot is None:  # every Nabeul lot of the fixture is free: free one more by adding a lot
        zid = conn.execute("SELECT zone_id FROM zones WHERE gouvernorat = 'Nabeul' LIMIT 1").fetchone()[0]
        conn.execute("INSERT INTO lots(lot_id, zone_id, numero, surface_m2, prix_m2, statut) VALUES ('NEW-1', ?, '99', 2500, 90, 'disponible')", (zid,))
        new_id = "NEW-1"
    else:
        conn.execute("UPDATE lots SET statut = 'disponible' WHERE lot_id = ?", (lot[0],))
        new_id = lot[0]
    mine = c.get("/carte/promoteur/alertes").json()
    assert len(mine) == 1 and [x["lot_id"] for x in mine[0]["nouveaux"]] == [new_id]
    c.request("DELETE", f"/carte/promoteur/alertes/{mine[0]['n']}")
    assert c.get("/carte/promoteur/alertes").json() == []
