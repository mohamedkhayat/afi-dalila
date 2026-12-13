"""Read-only routes for the map: zones, a zone's lots drawn as polygons, one lot. No holder, no company, no person, no secteur."""
from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Request, Response

from .. import tools
from ..tools.lots import prix_total

router = APIRouter(prefix="/api")


@router.get("/comparer")
def comparer(lots: str) -> dict:
    """A comparison card opened from its link or QR code (« emporter sur mon téléphone »): the same data as the tool."""
    ids = [x.strip() for x in lots.split(",") if x.strip()][:4]
    if len(ids) < 2:
        raise HTTPException(422, "2 à 4 lots")
    return tools.comparer_lots(ids)["data"]


@router.get("/qr")
def qr(texte: str) -> Response:
    """A QR code (PNG) for a link of this service, so an investor takes a comparison or a study to their phone."""
    if len(texte) > 500 or not texte.startswith(("http://", "https://")):
        raise HTTPException(422, "un lien http(s) de 500 caractères au plus")
    import io

    import segno
    buf = io.BytesIO()
    segno.make(texte, error="m").save(buf, kind="png", scale=6, border=2)
    return Response(buf.getvalue(), media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


@router.get("/zones")
def zones(request: Request) -> list[dict]:
    c = tools.conn()
    return [dict(r) for r in c.execute(
        "SELECT z.zone_id, z.nom, z.gouvernorat, z.lat, z.lon, z.zdr, z.tuiles_demo, "
        "(SELECT COUNT(*) FROM lots l WHERE l.zone_id = z.zone_id AND l.statut = 'disponible') AS lots_disponibles, "
        "(SELECT COUNT(*) FROM lots l WHERE l.zone_id = z.zone_id) AS lots_total, "
        "(SELECT SUM(surface_m2) FROM lots l WHERE l.zone_id = z.zone_id AND l.statut = 'disponible') AS surface_disponible_m2, "
        "(SELECT MIN(prix_m2) FROM lots l WHERE l.zone_id = z.zone_id AND l.statut = 'disponible' AND prix_m2 > 0) AS prix_m2_min "
        "FROM zones z WHERE z.lat BETWEEN 30 AND 37.6 AND z.lon BETWEEN 7.4 AND 11.7 ORDER BY z.nom")]  # Tunisia only


@router.get("/zones/{zone_id}")
def zone(zone_id: str) -> dict:
    d = tools.get_zone(zone_id)["data"]
    if d.get("erreur"):
        raise HTTPException(404, "zone introuvable")
    lots = tools.conn().execute("SELECT lot_id, numero, sous_zone, surface_m2, prix_m2, statut, polygon FROM lots WHERE zone_id = ? ORDER BY statut != 'disponible', CAST(numero AS INTEGER)", (d["zone_id"],))
    d["lots"] = [{**{k: r[k] for k in ("lot_id", "numero", "sous_zone", "surface_m2", "prix_m2", "statut")}, "polygon": json.loads(r["polygon"]) if r["polygon"] else None} for r in lots]
    return d


@router.get("/lots/{lot_id}")
def lot(lot_id: str) -> dict:
    r = tools.conn().execute("SELECT l.lot_id, l.zone_id, l.numero, l.sous_zone, l.surface_m2, l.prix_m2, l.statut, l.polygon, z.nom AS zone, z.zdr FROM lots l JOIN zones z USING(zone_id) WHERE l.lot_id = ?", (lot_id,)).fetchone()
    if r is None:
        raise HTTPException(404, "lot introuvable")
    d = dict(r)
    d["polygon"] = json.loads(d["polygon"]) if d["polygon"] else None
    d["zdr"] = bool(d["zdr"])
    d["prix_total"] = prix_total(d["surface_m2"], d["prix_m2"])
    return d


@router.get("/langues")
def langues() -> list[str]:
    """The languages the administrator made active (the widget offers only these)."""
    from dalila import settings

    return settings.effective()["langs_active"]


@router.get("/contact")
def contact() -> dict:
    """The AFI contact for the widget's « agent indisponible » and « no lot » states. Empty when none is configured."""
    return tools.contact_afi()["data"]["contact"]



etudes = APIRouter()


@etudes.get("/etudes/{name}")
def etude_pdf(name: str):
    """A project study PDF (story 100), by its id only: no path ever reaches the file system."""
    import re

    from fastapi.responses import FileResponse

    from ..tools.projet import etudes_dir

    if not re.fullmatch(r"[0-9a-f]{16}\.pdf", name):
        raise HTTPException(404, "étude introuvable")
    path = etudes_dir() / name
    if not path.exists():
        raise HTTPException(404, "étude introuvable")
    return FileResponse(path, media_type="application/pdf", filename=f"etude-{name}")


# ---- the investor's tools on the map: search, recommendation, regions, a lot's full sheet, the national figures ----
# Every figure comes from the same tools Dalila calls (dalila.tools), so the map and her answers never disagree.

def _centroids(ids: list[str]) -> dict[str, tuple[float, float]]:
    if not ids:
        return {}
    rows = tools.conn().execute(f"SELECT lot_id, polygon FROM lots WHERE lot_id IN ({','.join('?' * len(ids))})", ids).fetchall()
    out = {}
    for r in rows:
        if r["polygon"]:
            pts = json.loads(r["polygon"])
            out[r["lot_id"]] = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    return out


def _placed(lots: list[dict]) -> list[dict]:
    """Each lot with the centre of its polygon (lat, lon), so the map can show the results; a lot without a polygon has none."""
    where = _centroids([str(l["lot_id"]) for l in lots])
    return [{**l, **({"lat": where[str(l["lot_id"])][0], "lon": where[str(l["lot_id"])][1]} if str(l["lot_id"]) in where else {})} for l in lots]


@router.get("/lots")
def lots_search(gouvernorat: str | None = None, zone: str | None = None, surface_min: float | None = None, surface_max: float | None = None,
                prix_max_m2: float | None = None, near: str | None = None, near_km: float | None = None, sort: str = "prix_m2_asc",
                zdr: bool = False, limit: int = 60) -> dict:
    """Free lots matching the explorer's filters (search_lots), each placed on the map; `zdr` keeps the zones de développement régional."""
    nr = {"type": near, "max_km": near_km} if near and near_km else near
    n = max(1, min(int(limit), 200))
    d = tools.search_lots(gouvernorat=gouvernorat, zone=zone, surface_min=surface_min, surface_max=surface_max, prix_max_m2=prix_max_m2,
                          near=nr, sort=sort, limit=100000 if zdr else n)["data"]
    if zdr:
        kept = [l for l in d["lots"] if l["zdr"]]
        d = {**d, "total": len(kept), "lots": kept[:n]}
    return {**d, "lots": _placed(d["lots"])}


@router.get("/recommander")
def recommander(activite: str | None = None, surface_m2: float | None = None, gouvernorat: str | None = None, near: str | None = None,
                prix_max_m2: float | None = None, limit: int = 5) -> dict:
    """« Trouver mon lot »: the best lot per zone for a project, each with its reasons (cahier, surface, price, commodités, ZDR)."""
    nr = [n for n in (near or "").split(",") if n.strip()] or None
    d = tools.recommander_lots(activite=activite, surface_m2=surface_m2, gouvernorat=gouvernorat, near=nr, prix_max_m2=prix_max_m2,
                               limit=max(1, min(int(limit), 5)))["data"]
    return {**d, "lots": _placed(d["lots"])}


@router.get("/regions")
def regions(activite: str | None = None) -> dict:
    """The gouvernorats side by side (comparer_regions): free lots, price per m², ZDR."""
    return tools.comparer_regions(activite=activite)["data"]


@router.get("/lots/{lot_id}/fiche")
def fiche(lot_id: str) -> dict:
    """A lot's full sheet: the lot, its gouvernorat, the distances to a port, a highway, an airport and a station, and free lots of a
    similar surface in the same gouvernorat. No secteur, no holder (the neighbourhood's secteurs stay with Dalila's own tool)."""
    d = lot(lot_id)
    cmp = tools.comparer_lots([lot_id])["data"]["lots"]
    gouv = cmp[0]["gouvernorat"] if cmp else None
    S = d.get("surface_m2") or 0
    sim = tools.search_lots(gouvernorat=gouv, surface_min=S * 0.6 if S else None, surface_max=S * 1.6 if S else None, sort="prix_total_asc", limit=7)["data"]["lots"]
    return {**d, "gouvernorat": gouv, "distances_km": cmp[0]["distances_km"] if cmp else {},
            "similaires": _placed([x for x in sim if str(x["lot_id"]) != str(d["lot_id"])][:6])}


@router.get("/stats")
def stats() -> dict:
    """The national figures the explorer opens on: zones, free lots, free surface, price per m² range, ZDR zones."""
    c = tools.conn()
    z = c.execute("SELECT COUNT(*) n, SUM(zdr) zdr, COUNT(DISTINCT gouvernorat) g FROM zones WHERE lat BETWEEN 30 AND 37.6 AND lon BETWEEN 7.4 AND 11.7").fetchone()
    l = c.execute("SELECT COUNT(*) n, SUM(surface_m2) s, MIN(NULLIF(prix_m2, 0)) pmin, MAX(prix_m2) pmax FROM lots WHERE statut = 'disponible'").fetchone()
    t = c.execute("SELECT COUNT(*) n FROM lots").fetchone()
    return {"zones": z["n"], "zones_zdr": z["zdr"] or 0, "gouvernorats": z["g"], "lots_disponibles": l["n"], "lots_total": t["n"],
            "surface_disponible_m2": l["s"] or 0, "prix_m2_min": l["pmin"], "prix_m2_max": l["pmax"]}
