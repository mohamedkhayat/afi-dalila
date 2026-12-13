"""The investor's explorer on the map: search, « trouver mon lot », regions, a lot's sheet, national figures. Same tools as Dalila."""
from dalila.fixtures import KORBA


def test_search_places_each_free_lot_and_filters(make_client):
    c = make_client()
    d = c.get("/api/lots", params={"limit": 50}).json()
    assert d["total"] >= len(d["lots"]) > 0
    assert all("lat" in l and "lon" in l for l in d["lots"] if l["zone_id"] == KORBA)
    small = c.get("/api/lots", params={"surface_max": 1000}).json()["lots"]
    assert all(l["surface_m2"] <= 1000 for l in small)
    assert c.get("/api/lots", params={"limit": 9999}).status_code == 200  # capped, never refused
    z = c.get("/api/lots", params={"zdr": True}).json()
    assert all(l["zdr"] for l in z["lots"]) and z["total"] == len([l for l in c.get("/api/lots", params={"limit": 200}).json()["lots"] if l["zdr"]])


def test_recommendation_gives_reasons_and_places(make_client):
    d = make_client().get("/api/recommander", params={"surface_m2": 1500, "limit": 3}).json()
    assert d["lots"] and all(l["raisons"] for l in d["lots"])


def test_regions_and_stats(make_client):
    c = make_client()
    assert c.get("/api/regions").json()["regions"]
    s = c.get("/api/stats").json()
    assert s["lots_disponibles"] <= s["lots_total"] and s["zones"] > 0


def test_lot_sheet_has_distances_and_similar_lots_without_holder_or_secteur(make_client):
    c = make_client()
    lot = c.get(f"/api/zones/{KORBA}").json()["lots"][0]["lot_id"]
    d = c.get(f"/api/lots/{lot}/fiche").json()
    assert d["lot_id"] == lot and "distances_km" in d and isinstance(d["similaires"], list)
    assert all(s["lot_id"] != lot for s in d["similaires"])
    text = str(d).lower()
    assert "promoteur" not in text and "secteur" not in text
    assert c.get("/api/lots/zzz/fiche").status_code == 404
