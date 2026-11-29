"""search_lots, get_zone, voisinage: facts about land, straight from the local database. Never a holder, never a company."""
from __future__ import annotations

import json
import math

from ._ctx import conn
from ._text import norm

SORTS = {
    "prix_m2_asc": lambda r: (r["prix_m2"] is None, r["prix_m2"] or 0),
    "prix_m2_desc": lambda r: (r["prix_m2"] is None, -(r["prix_m2"] or 0)),
    "prix_total_asc": lambda r: (r["prix_total"] is None, r["prix_total"] or 0),
    "surface_asc": lambda r: (r["surface_m2"] is None, r["surface_m2"] or 0),
    "surface_desc": lambda r: (r["surface_m2"] is None, -(r["surface_m2"] or 0)),
    "distance_asc": lambda r: (r.get("distance_km") is None, r.get("distance_km") or 0),
}
SORT_ALIASES = {"prix_asc": "prix_m2_asc", "prix_desc": "prix_m2_desc", "price_asc": "prix_m2_asc", "distance": "distance_asc"}  # the names the Brain shows the model
NEAR_MAX_KM = 30.0  # « près d'un port » without a distance: a port 129 km away is not near
NEAR_ALIASES = {
    "port": "port", "ports": "port", "ميناء": "port", "aeroport": "aeroport", "airport": "aeroport", "مطار": "aeroport",
    "autoroute": "autoroute", "highway": "autoroute", "طريق سيارة": "autoroute", "gare": "gare", "station": "gare", "محطة": "gare",
    "gaz": "gaz", "gas": "gaz", "fibre": "fibre", "fiber": "fibre", "assainissement": "assainissement",
}


def prix_total(surface_m2, prix_m2):
    """The lot's total price, from the two figures the dump gives; None when one is missing."""
    return round(surface_m2 * prix_m2, 2) if surface_m2 and prix_m2 else None


def _zone_match(z, needle: str) -> bool:
    n = norm(needle)
    return n == norm(z["zone_id"]) or n in norm(z["nom"])


def _near(near) -> tuple[str | None, float | None]:
    """`near` is a commodité type (« port »), or `{"type": "port", "max_km": 20}`."""
    if not near:
        return None, None
    if isinstance(near, dict):
        t, mx = near.get("type"), near.get("max_km")
    else:
        t, mx = near, None
    t = NEAR_ALIASES.get(norm(t), norm(t))
    return t, float(mx) if mx is not None else NEAR_MAX_KM


def search_lots(gouvernorat=None, zone=None, surface_min=None, surface_max=None, secteur=None, near=None,
                prix_max_m2=None, sort="prix_m2_asc", limit=10) -> dict:
    """Available lots, with surface, price per m² and total, sous-zone and ZDR flag. `secteur` keeps lots whose
    neighbours (same zone) belong to that secteur, so a visitor can look for synergies; it never names anyone."""
    c = conn()
    zones = {r["zone_id"]: r for r in c.execute("SELECT * FROM zones")}
    near_type, near_max = _near(near)
    dist: dict[str, float] = {}
    if near_type:
        for r in c.execute("SELECT zone_id, MIN(distance_km) d FROM commodites WHERE type = ? GROUP BY zone_id", (near_type,)):
            dist[r["zone_id"]] = r["d"]
    rows = []
    for l in c.execute("SELECT * FROM lots WHERE statut = 'disponible'"):
        z = zones.get(l["zone_id"])
        if z is None:
            continue
        if gouvernorat and norm(gouvernorat) not in norm(z["gouvernorat"]):
            continue
        if zone and not _zone_match(z, zone):
            continue
        if surface_min is not None and (l["surface_m2"] or 0) < surface_min:
            continue
        if surface_max is not None and (l["surface_m2"] or 0) > surface_max:
            continue
        if prix_max_m2 is not None and (l["prix_m2"] is None or l["prix_m2"] > prix_max_m2):
            continue
        if near_type:
            d = dist.get(l["zone_id"])
            if d is None or (near_max is not None and d > near_max):
                continue
        rows.append({
            "lot_id": l["lot_id"], "zone_id": l["zone_id"], "zone": z["nom"], "gouvernorat": z["gouvernorat"], "numero": l["numero"],
            "sous_zone": l["sous_zone"], "surface_m2": l["surface_m2"], "prix_m2": l["prix_m2"],
            "prix_total": prix_total(l["surface_m2"], l["prix_m2"]),
            "zdr": bool(z["zdr"]), **({"distance_km": dist[l["zone_id"]], "proximite": near_type} if near_type else {}),
        })
    if secteur:
        wanted = norm(secteur)
        keep = {r["zone_id"] for r in c.execute("SELECT DISTINCT zone_id FROM lots WHERE lower(secteur) = ?", (wanted,))}
        rows = [r for r in rows if r["zone_id"] in keep]
    sort = SORT_ALIASES.get(sort, sort) if sort in SORTS or sort in SORT_ALIASES else "prix_m2_asc"
    rows.sort(key=SORTS[sort])
    return {"data": {"total": len(rows), "lots": rows[: max(1, int(limit))], "tri": sort},
            "source": "dump: lots, zones, commodites"}


ALERT_KEYS = ("gouvernorat", "zone", "surface_min", "surface_max", "prix_max_m2", "near")


def alert_criteria(criteres) -> dict:
    """The search criteria an alert may keep (the ones search_lots understands); anything else is dropped."""
    c = criteres if isinstance(criteres, dict) else {}
    return {k: c[k] for k in ALERT_KEYS if c.get(k) not in (None, "")}


def matching_lots(criteres: dict) -> list[str]:
    """Ids of the free lots matching an alert's criteria, today."""
    return [l["lot_id"] for l in search_lots(**alert_criteria(criteres), limit=500)["data"]["lots"]]


def proposer_alerte(criteres) -> dict:
    """An alert the promoteur can create (« préviens-moi si un lot de 3000 m² se libère à Sousse »): the criteria kept and how many
    free lots match today. Dalila never creates it herself: the promoteur's own button does."""
    crit = alert_criteria(criteres)
    return {"data": {"criteres": crit, "correspondent_aujourdhui": len(matching_lots(crit)) if crit else 0},
            "source": "dump: lots, zones"}


COMPARE_COMMODITES = ("port", "autoroute", "aeroport", "gare")


def comparer_lots(lot_ids) -> dict:
    """Two to four lots side by side (« compare ces lots »): surface, price per m² and total, zone, gouvernorat, sous-zone, ZDR, and
    the distance to a port, a highway, an airport and a station. Ids no lot has are listed apart, never guessed."""
    c = conn()
    ids = [str(i) for i in (lot_ids if isinstance(lot_ids, list) else [lot_ids])][:4]
    lots, missing = [], []
    for lid in ids:
        l = c.execute("SELECT l.*, z.nom AS zone, z.gouvernorat, z.zdr FROM lots l JOIN zones z USING(zone_id) WHERE l.lot_id = ?", (lid,)).fetchone()
        if l is None:
            missing.append(lid)
            continue
        dist = {r["type"]: r["d"] for r in c.execute(
            "SELECT type, MIN(distance_km) d FROM commodites WHERE zone_id = ? AND type IN (%s) GROUP BY type" % ",".join("?" * len(COMPARE_COMMODITES)),
            (l["zone_id"], *COMPARE_COMMODITES))}
        lots.append({"lot_id": l["lot_id"], "numero": l["numero"], "zone_id": l["zone_id"], "zone": l["zone"], "gouvernorat": l["gouvernorat"],
                     "sous_zone": l["sous_zone"], "statut": l["statut"], "surface_m2": l["surface_m2"], "prix_m2": l["prix_m2"],
                     "prix_total": prix_total(l["surface_m2"], l["prix_m2"]), "zdr": bool(l["zdr"]), "distances_km": dist})
    priced = [x for x in lots if x["prix_total"] is not None]
    return {"data": {"lots": lots, "introuvables": missing,
                     "moins_cher": min(priced, key=lambda x: x["prix_total"])["lot_id"] if priced else None,
                     "plus_grand": max(lots, key=lambda x: x["surface_m2"] or 0)["lot_id"] if lots else None,
                     "aide_zdr": "aide de l'État au développement régional, si le lot est en ZDR (source: ontologie, incitation aide_zdr)"},
            "source": "dump: lots, zones, commodites"}


def zones_proches(commodite: str, limit: int = 2) -> list[dict]:
    """The zones with free lots nearest to a commodité (port, autoroute…), for the reasoning card. Empty when the type is unknown."""
    rows = conn().execute(
        "SELECT z.zone_id, z.nom, MIN(c.distance_km) d FROM commodites c JOIN zones z USING(zone_id) "
        "WHERE c.type = ? AND EXISTS (SELECT 1 FROM lots l WHERE l.zone_id = z.zone_id AND l.statut = 'disponible') "
        "GROUP BY z.zone_id ORDER BY d LIMIT ?", (commodite, limit)).fetchall()
    return [{"zone_id": r["zone_id"], "nom": r["nom"], "distance_km": r["d"]} for r in rows]


def get_zone(zone_id) -> dict:
    """A zone by id or name: gouvernorat, coordinates, commodités with distances, services, ZDR, cahier link, and the sous-zones of its free lots."""
    c = conn()
    z = c.execute("SELECT * FROM zones WHERE zone_id = ?", (str(zone_id),)).fetchone()
    if z is None:
        z = next((r for r in c.execute("SELECT * FROM zones") if _zone_match(r, str(zone_id))), None)
    if z is None:
        return {"data": {"erreur": "zone_introuvable"}, "source": "dump: zones"}
    zid = z["zone_id"]
    lots = c.execute("SELECT sous_zone, COUNT(*) n FROM lots WHERE zone_id = ? AND statut = 'disponible' GROUP BY sous_zone", (zid,)).fetchall()
    return {"data": {
        "zone_id": zid, "nom": z["nom"], "gouvernorat": z["gouvernorat"], "lat": z["lat"], "lon": z["lon"], "zdr": bool(z["zdr"]),
        "commodites": [dict(type=r["type"], nom=r["nom"], distance_km=r["distance_km"]) for r in c.execute(
            "SELECT type, nom, distance_km FROM commodites WHERE zone_id = ? ORDER BY type, distance_km", (zid,))],
        "services": [dict(categorie=r["categorie"], nom=r["nom"], distance_km=r["distance_km"]) for r in c.execute(
            "SELECT categorie, nom, distance_km FROM zone_services WHERE zone_id = ? ORDER BY distance_km", (zid,))],
        "prix_m2": z["prix_m2"], "nom_ar": z["nom_ar"], "plan_de_lotissement": z["plan_url"],
        "cahier_des_charges": z["cahier_url"],
        "lots_disponibles": sum(r["n"] for r in lots),
        "sous_zones_lots_disponibles": {r["sous_zone"] or "?": r["n"] for r in lots},
    }, "source": "dump: zones, commodites, zone_services, lots"}


def _centroid(poly_json: str | None):
    if not poly_json:
        return None
    pts = json.loads(poly_json)
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def _km(a, b) -> float:
    dlat, dlon = (a[0] - b[0]) * 111.0, (a[1] - b[1]) * 111.0 * math.cos(math.radians(a[0]))
    return math.hypot(dlat, dlon)


def voisinage(lot_id, k: int = 6) -> dict:
    """The secteurs of the lots around a lot (the `k` nearest in its zone), as counts. Secteur only: no lot id, company or person."""
    c = conn()
    lot = c.execute("SELECT * FROM lots WHERE lot_id = ?", (str(lot_id),)).fetchone()
    if lot is None:
        return {"data": {"erreur": "lot_introuvable"}, "source": "dump: lots"}
    here = _centroid(lot["polygon"])
    others = c.execute("SELECT lot_id, secteur, polygon FROM lots WHERE zone_id = ? AND lot_id != ?", (lot["zone_id"], lot["lot_id"])).fetchall()
    if here is not None:
        scored = sorted(((_km(here, cc), o) for o in others if (cc := _centroid(o["polygon"]))), key=lambda t: t[0])
        near = [o for _, o in scored[:k]]
    else:
        near = others[:k]
    labels = {r["secteur_id"]: r for r in c.execute("SELECT * FROM secteurs")}
    counts: dict[str, int] = {}
    unknown = 0
    for o in near:
        if o["secteur"]:
            counts[o["secteur"]] = counts.get(o["secteur"], 0) + 1
        else:
            unknown += 1
    return {"data": {
        "lot_id": lot["lot_id"], "zone_id": lot["zone_id"],
        "secteurs": [{"secteur": s, "label_fr": labels[s]["label_fr"] if s in labels else s, "label_ar": labels[s]["label_ar"] if s in labels else s, "lots": n}
                     for s, n in sorted(counts.items(), key=lambda kv: -kv[1])],
        "lots_sans_projet_connu": unknown,
    }, "source": "dump: lots, lots_kml (secteur only)"}
