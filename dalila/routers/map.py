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
        "(SELECT COUNT(*) FROM lots l WHERE l.zone_id = z.zone_id AND l.statut = 'disponible') AS lots_disponibles "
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
