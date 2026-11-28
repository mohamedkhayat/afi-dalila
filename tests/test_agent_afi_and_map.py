"""Seam 2 (Product side): the agent de l'AFI routes call the Brain's learning functions; sources; and the map's read-only routes."""
from types import SimpleNamespace

from dalila.fixtures import KORBA, SIDI_BOUZID


def learning_spy():
    calls = []
    return calls, SimpleNamespace(
        journal=lambda: calls.append("journal") or [{"version": 2, "quoi": "x"}],
        undo=lambda v: calls.append(("undo", v)) or {"annule": v},
        candidates=lambda: calls.append("candidates") or [{"id": 3, "statut": "rejeté", "check_echoue": "sans chiffre"}],
        needs=lambda: calls.append("needs") or [{"besoin": "permis"}],
        misunderstood=lambda: calls.append("misunderstood") or [{"question": "q"}],
    )


def test_each_route_calls_its_learning_function(make_client):
    calls, spy = learning_spy()
    c = make_client(learning=spy)
    assert c.get("/agent/journal").json()[0]["version"] == 2
    assert c.post("/agent/undo/2").json() == {"annule": 2}
    assert c.get("/agent/candidates").json()[0]["check_echoue"] == "sans chiffre"
    assert c.get("/agent/needs").json() == [{"besoin": "permis"}]
    assert c.get("/agent/misunderstood").json() == [{"question": "q"}]
    assert calls == ["journal", ("undo", 2), "candidates", "needs", "misunderstood"]


def test_scaffolding_has_the_contract_shapes_until_the_real_learning_is_merged(make_client):
    c = make_client()
    assert {"version", "quoi", "pourquoi", "support", "source", "date", "checks"} <= set(c.get("/agent/journal").json()[0])
    assert c.get("/agent/candidates").json()[1]["check_echoue"]
    assert c.get("/agent/misunderstood").json()[0]["lang"]
    assert c.post("/agent/undo/1").status_code == 200


def test_needs_scaffolding_reads_what_contact_afi_recorded(make_client, conn):
    from dalila import tools

    tools.contact_afi("permis de construire", "fr")
    tools.contact_afi("permis de construire", "ar")
    rows = make_client().get("/agent/needs").json()
    assert rows[0]["besoin"] == "permis de construire" and rows[0]["demandes"] == 2


def test_agent_routes_need_the_token_when_one_is_configured(make_client, monkeypatch):
    monkeypatch.setenv("AFI_AGENT_TOKEN", "s3cret")
    c = make_client()
    assert c.get("/agent/journal").status_code == 401
    assert c.get("/agent/journal", headers={"X-Agent-Token": "nope"}).status_code == 401
    assert c.get("/agent/journal", headers={"X-Agent-Token": "s3cret"}).status_code == 200


def test_manage_sources_from_the_page(make_client):
    c = make_client()
    assert len(c.get("/agent/sources").json()) == 6
    assert c.post("/agent/sources", json={"url": "https://more.example/", "nom": "Plus"}).status_code == 201
    assert c.post("/agent/sources", json={"url": "ftp://bad"}).status_code == 422
    assert c.delete("/agent/sources", params={"url": "https://more.example/"}).json() == {"retiree": "https://more.example/"}
    assert c.delete("/agent/sources", params={"url": "https://never.example/"}).status_code == 404
    assert [j["action"] for j in c.get("/agent/sources/journal").json()[:2]] == ["retrait", "ajout"]


def test_reread_route_uses_the_cache_when_offline(make_client, monkeypatch):
    from dalila import sources

    def down(url):
        raise OSError

    monkeypatch.setattr(sources, "http_fetch", down)
    res = make_client().post("/agent/sources/relire").json()
    assert set(res.values()) == {"echec"}


def test_map_zones_for_markers(make_client):
    zones = make_client().get("/api/zones").json()
    assert len(zones) == 5
    z = next(z for z in zones if z["zone_id"] == SIDI_BOUZID)
    assert z["zdr"] == 1 and z["lots_disponibles"] == 2 and z["lat"] and z["lon"]


def test_zone_panel_has_polygons_colored_by_status_and_no_holder(make_client):
    d = make_client().get(f"/api/zones/{KORBA}").json()
    assert {l["statut"] for l in d["lots"]} == {"disponible", "non disponible"}
    assert all(len(l["polygon"]) == 4 for l in d["lots"])
    flat = str(d).lower()
    assert "promoteur" not in flat and "secteur" not in " ".join(d["lots"][0])
    assert make_client().get("/api/zones/nope").status_code == 404


def test_one_lot_for_the_ask_dalila_about_it_button(make_client):
    r = make_client().get(f"/api/lots/{KORBA}-02").json()
    assert r["prix_total"] == 3000 * 98 and r["zone"].startswith("ZI Korba") and "promoteur" not in str(r).lower()
    assert make_client().get("/api/lots/zzz").status_code == 404


def test_contact_route_serves_the_configured_contact(make_client):
    assert make_client().get("/api/contact").json()["email"] == "contact@afi.example"


def test_the_front_page_is_never_served_stale(make_client):
    from dalila import api

    if not api.FRONT_DIST.exists():
        import pytest

        pytest.skip("front not built")
    r = make_client().get("/")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"


def test_a_zone_with_coordinates_outside_tunisia_is_not_placed_on_the_map(make_client, conn):
    conn.execute("INSERT INTO zones(zone_id, nom, gouvernorat, lat, lon) VALUES ('990099', 'Zone mal placée', 'Sfax', 0.0, 0.0)")
    ids = [z["zone_id"] for z in make_client().get("/api/zones").json()]
    assert "990099" not in ids and len(ids) == 5
