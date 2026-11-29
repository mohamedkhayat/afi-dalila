"""recommander_lots, comparer_regions: the advice of DALILA.pptx pillar 1 (« comprendre pourquoi un lot m'est recommandé », slides 7
and 10) and the incentives question of slide 5 (« Which region gives me the best incentives? »).

Both are deterministic and explainable: every reason is a fact from the database or the cahier des charges, with its figure; the
model only writes the sentence around the card. Neither tool returns its arguments (the guards trust what a tool returns).
"""
from __future__ import annotations

from ._ctx import conn
from ._text import norm
from .lots import NEAR_ALIASES, NEAR_MAX_KM, prix_total

STATUT = {"autorisée": "autorisee", "sous_conditions": "sous_conditions", "interdite": "interdite"}
POINTS = {"autorisee": 3.0, "sous_conditions": 1.5}


def _secteur(activite):
    """The secteur and the commodités it usually needs, from the ontology's path (Brain's `pourquoi`)."""
    if not activite:
        return None, []
    from dalila.ontology import pourquoi
    d = pourquoi(str(activite))["data"]
    return d.get("label"), [c["id"] for c in d.get("commodites") or []]


def _near_list(near) -> list[str]:
    items = near if isinstance(near, list) else [near] if near else []
    out = []
    for n in items:
        t = n.get("type") if isinstance(n, dict) else n
        t = NEAR_ALIASES.get(norm(t), norm(t))
        if t and t not in out:
            out.append(t)
    return out


def _matches(zone_id, activite) -> list[dict] | None:
    """What the zone's cahier says about the activité, rule by rule (each with its sous-zone); None without an activité."""
    if not activite:
        return None
    from .rules import zone_rules
    return [m for m in zone_rules(zone_id, str(activite))["data"].get("matches") or [] if m.get("statut") in STATUT]


def _regle(matches: list[dict] | None, sous_zone) -> dict | None:
    """The rule for one lot: a rule of its own sous-zone, or one for the whole zone (no sous-zone). A forbidding rule wins."""
    if matches is None:
        return None
    mine = [m for m in matches if not m.get("sous_zone") or not sous_zone or norm(m["sous_zone"]) == norm(sous_zone)]
    m = next((x for x in mine if x["statut"] == "interdite"), None) or next((x for x in mine if x["statut"] == "autorisée"), None) or \
        next((x for x in mine if x["statut"] == "sous_conditions"), None)
    if m is None:
        return {"critere": "regle", "etat": "inconnu"}
    return {"critere": "regle", "etat": STATUT[m["statut"]], "sous_zone": m.get("sous_zone"), "article": m.get("article"), "page": m.get("page"),
            "verifie": bool(m.get("verifie"))}


def recommander_lots(activite=None, surface_m2=None, gouvernorat=None, near=None, prix_max_m2=None, limit=3) -> dict:
    """The best free lot in each of the zones that suit the project, best zones first, each with its reasons: what the cahier says
    about the activité, the surface, the price, the distance to each useful commodité, the ZDR aid. A zone whose cahier forbids the
    activité is never recommended."""
    c = conn()
    secteur, utiles = _secteur(activite)
    asked = _near_list(near)
    utiles = list(dict.fromkeys(asked + utiles))
    zones = {r["zone_id"]: r for r in c.execute("SELECT * FROM zones")}
    dist: dict[tuple[str, str], tuple[str, float]] = {}
    for r in c.execute("SELECT zone_id, type, nom, MIN(distance_km) d FROM commodites GROUP BY zone_id, type"):
        dist[(r["zone_id"], r["type"])] = (r["nom"], r["d"])
    try:
        S = float(surface_m2) if surface_m2 else None
    except (TypeError, ValueError):
        S = None
    try:
        budget = float(prix_max_m2) if prix_max_m2 else None
    except (TypeError, ValueError):
        budget = None

    def candidates(in_gouv: bool):
        for l in c.execute("SELECT * FROM lots WHERE statut = 'disponible'"):
            z = zones.get(l["zone_id"])
            if z is None or (in_gouv and gouvernorat and norm(gouvernorat) not in norm(z["gouvernorat"])):
                continue
            if S and not (0.6 * S <= (l["surface_m2"] or 0) <= 2 * S):
                continue
            yield l, z

    found = list(candidates(True))
    hors_gouvernorat = bool(gouvernorat) and not found
    if hors_gouvernorat:
        found = list(candidates(False))
    prices = [l["prix_m2"] for l, _ in found if l["prix_m2"]]
    lo, hi = (min(prices), max(prices)) if prices else (0, 0)
    regles: dict[str, list[dict] | None] = {}
    exclues: set[str] = set()
    best: dict[str, tuple[float, dict]] = {}
    for l, z in found:
        if l["zone_id"] not in regles:
            regles[l["zone_id"]] = _matches(l["zone_id"], activite)
        regle = _regle(regles[l["zone_id"]], l["sous_zone"])
        if regle and regle["etat"] == "interdite":  # per lot: a sous-zone that forbids it is never proposed, even if another allows it
            exclues.add(l["zone_id"])
            continue
        score, raisons = 0.0, []
        if regle:
            score += POINTS.get(regle["etat"], 0.0)
            raisons.append(regle)
        if S:
            gap = abs((l["surface_m2"] or 0) - S) / S
            score += 2 * (1 - min(gap, 1))
            raisons.append({"critere": "surface", "etat": "ok" if gap <= 0.15 else "partiel", "surface_m2": l["surface_m2"]})
        if l["prix_m2"]:
            score += 1.5 * (1 - (l["prix_m2"] - lo) / (hi - lo)) if hi > lo else 1.5
            raisons.append({"critere": "prix", "etat": "ok" if not budget or l["prix_m2"] <= budget else "partiel",
                            "prix_m2": l["prix_m2"], "prix_total": prix_total(l["surface_m2"], l["prix_m2"])})
        for t in utiles:
            nom, d = dist.get((l["zone_id"], t), (None, None))
            if d is not None:
                score += max(0.0, 1 - d / 50)
                raisons.append({"critere": "commodite", "type": t, "nom": nom, "distance_km": d, "etat": "ok" if d <= NEAR_MAX_KM else "partiel"})
            elif t in asked:  # a commodité the visitor asked for and the data does not place: said; the secteur's usual ones are not
                raisons.append({"critere": "commodite", "type": t, "etat": "inconnu"})
        if z["zdr"]:
            score += 1.0
            raisons.append({"critere": "zdr", "etat": "ok"})
        lot = {"lot_id": l["lot_id"], "zone_id": l["zone_id"], "zone": z["nom"], "gouvernorat": z["gouvernorat"], "numero": l["numero"],
               "sous_zone": l["sous_zone"], "surface_m2": l["surface_m2"], "prix_m2": l["prix_m2"], "prix_total": prix_total(l["surface_m2"], l["prix_m2"]),
               "zdr": bool(z["zdr"]), "raisons": raisons}
        if l["zone_id"] not in best or score > best[l["zone_id"]][0]:
            best[l["zone_id"]] = (score, lot)
    ranked = [lot for _, lot in sorted(best.values(), key=lambda x: -x[0])]
    n = max(1, min(int(limit or 3), 5))
    return {"data": {"secteur": secteur, "commodites_utiles": utiles, "lots": ranked[:n], "zones_interdites_ecartees": len(exclues - set(best)),
                     "hors_gouvernorat": hors_gouvernorat},
            "source": "dump: lots, zones, commodites; cahiers des charges (zone_rules); ontologie:dalila"}


def comparer_regions(gouvernorats=None, activite=None) -> dict:
    """Gouvernorats side by side: free lots, price per m² (lowest, highest), largest free lot, how many zones and how many are in a
    zone de développement régional (where the State's aid lowers the land price), and, for an activité, how many zones' cahiers
    allow it. ZDR regions first, then the most free lots. The aid's amount is never here: it comes from the APII."""
    c = conn()
    wanted = [norm(g) for g in (gouvernorats if isinstance(gouvernorats, list) else [gouvernorats] if gouvernorats else [])]
    autorisant: dict[str, int] = {}
    if activite:
        from .rules import zones_autorisant
        for z in zones_autorisant(str(activite))["data"].get("zones", []):
            autorisant[z["gouvernorat"]] = autorisant.get(z["gouvernorat"], 0) + 1
    regions = []
    for g in [r[0] for r in c.execute("SELECT DISTINCT gouvernorat FROM zones WHERE gouvernorat IS NOT NULL ORDER BY gouvernorat")]:
        if wanted and not any(w and w in norm(g) for w in wanted):
            continue
        zs = c.execute("SELECT zone_id, zdr FROM zones WHERE gouvernorat = ?", (g,)).fetchall()
        ids = [z["zone_id"] for z in zs]
        lots = c.execute(f"SELECT surface_m2, prix_m2 FROM lots WHERE statut = 'disponible' AND zone_id IN ({','.join('?' * len(ids))})", ids).fetchall()
        prix = [l["prix_m2"] for l in lots if l["prix_m2"]]
        row = {"gouvernorat": g, "zones": len(zs), "zones_zdr": sum(1 for z in zs if z["zdr"]), "zdr": any(z["zdr"] for z in zs),
               "lots_disponibles": len(lots), "prix_m2_min": min(prix) if prix else None, "prix_m2_max": max(prix) if prix else None,
               "plus_grand_lot_m2": max((l["surface_m2"] or 0 for l in lots), default=None) or None}
        if activite:
            row["zones_autorisant"] = autorisant.get(g, 0)
        if wanted or row["lots_disponibles"]:
            regions.append(row)
    regions.sort(key=lambda r: (not r["zdr"], -r["lots_disponibles"]))
    return {"data": {"regions": regions[:12], "aide_zdr": "En zone de développement régional, l'aide de l'État (APII) est déduite du prix du terrain ; son montant se confirme auprès de l'APII."},
            "source": "dump: zones, lots" + ("; cahiers des charges (zone_rules)" if activite else "")}
