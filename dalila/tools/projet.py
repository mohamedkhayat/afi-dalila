"""Project flows (SPEC v2, stories 99, 100, 105): qualifier_projet, etude_projet, preparer_demande.

Data-driven like the services tree (data/projet_tree.json). The facts come in the visitor's own words and are resolved to
the tree's values (a secteur id, a gouvernorat, a range); nothing the visitor typed is handed back, because the guards
trust tool results. The guide's links (organismes, commodités) are the Brain's ontology (`pourquoi`, and `guide_projet`
once it is on main); lots and rules come from Product's tools; no tool here submits anything for the visitor.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path

from ._ctx import conn
from ._text import DIALECTS, norm

TREE = Path(__file__).resolve().parent.parent.parent / "data" / "projet_tree.json"
LANGS = ("fr", "en", "ar")
SURFACES = {"<2000": (None, 2000), "2000-5000": (2000, 5000), "5000+": (5000, None)}


@lru_cache(maxsize=1)
def tree() -> dict:
    return json.loads(TREE.read_text(encoding="utf-8"))


def _lang(faits: dict) -> str:
    lg = str(faits.get("lang") or "fr")[:2]
    return lg if lg in LANGS else ("ar" if lg in DIALECTS else "fr")


def _label(d: dict, lang: str) -> str:
    return d.get(lang) or d["fr"]


# ---- facts in the visitor's words → the tree's values --------------------------------------------------------------

def _secteur(text: str) -> str | None:
    from dalila.ontology import pourquoi

    sid = pourquoi(text)["data"].get("secteur")
    if sid:
        return sid
    t = " " + norm(text) + " "
    hits = [(sum(1 for m in mots if norm(m) in t), s) for s, mots in tree()["secteur_mots"].items()]
    best = max(hits, default=(0, None))
    return best[1] if best[0] else None


def _region(text: str) -> str | None:
    t = norm(text)
    for (g,) in conn().execute("SELECT DISTINCT gouvernorat FROM zones WHERE gouvernorat != ''"):
        if norm(g) and norm(g) in t:
            return g
    return None


def _number(text: str) -> float | None:
    s = norm(text).replace(",", ".")
    m = re.search(r"(\d[\d\s.]*)", s)
    if not m:
        return None
    n = float(re.sub(r"[\s]", "", m.group(1)).rstrip("."))
    if re.search(r"\bmill?ions?\b|\bm\b|مليون|ملايين", s) and n < 1000:
        n *= 1_000_000
    elif re.search(r"\bmille\b|\bk\b|ألف", s) and n < 1000:
        n *= 1000
    return n


def _bucket(fait: str, value) -> str | None:
    opts = [o["valeur"] for o in tree()["qualification"]["questions"].get(fait, {}).get("options", [])] or \
           [o["valeur"] for o in tree()["etude"]["questions"].get(fait, {}).get("options", [])]
    v = str(value).strip()
    if v in opts:
        return v
    t = norm(v)
    if fait in ("proximite", "demarrage", "financement", "export"):
        q = tree()["etude"]["questions"][fait]
        for o in q["options"]:
            if any(norm(o[k]) in t or t in norm(o[k]) for k in ("fr", "en", "ar")) or norm(o["valeur"]) in t:
                return o["valeur"]
        return None
    n = _number(v)
    if n is None:
        return None
    if fait == "emplois":
        return "1-10" if n <= 10 else "11-50" if n <= 50 else "51-200" if n <= 200 else "200+"
    if fait == "investissement":
        return "<1M" if n < 1_000_000 else "1-5M" if n <= 5_000_000 else "5M+"
    if fait == "superficie":
        return "<2000" if n < 2000 else "2000-5000" if n <= 5000 else "5000+"
    return None


def resolve(faits: dict) -> dict:
    """Only the facts the tree understands, as its own values."""
    out = {}
    for fait, raw in faits.items():
        if raw is None or str(raw).strip() == "":
            continue
        if fait == "secteur":
            v = _secteur(str(raw))
        elif fait == "region":
            v = _region(str(raw))
        elif fait == "activite":
            v = str(raw).strip()[:200]  # the visitor's own description: kept for the study, never handed to the model
        else:
            v = _bucket(fait, raw)
        if v:
            out[fait] = v
    return out


def _question(fait: str, lang: str, section: str = "qualification") -> dict:
    q = tree()[section]["questions"][fait]
    opts = q.get("options", [])
    labels = [_label(o, lang) for o in opts]
    return {"fait": fait, "texte": _label(q, lang), "options": [{"valeur": o["valeur"], "label": lab} for o, lab in zip(opts, labels)],
            "choix": "|".join(labels) or None}  # write it as [[CHOIX:…]] with exactly this content


# ---- the guide ---------------------------------------------------------------------------------------------------

def _lots(f: dict, limit: int = 5) -> list[dict]:
    from .lots import search_lots

    lo, hi = SURFACES.get(f.get("superficie"), (None, None))
    near = f.get("proximite")
    near = None if near in (None, "aucune") else near
    rows = search_lots(gouvernorat=f.get("region"), surface_min=lo, surface_max=hi, near=near, sort="prix_m2_asc", limit=limit)["data"]["lots"]
    if not rows and near:  # nothing near that commodité in the region: say so through the empty `near` list, still show lots
        rows = search_lots(gouvernorat=f.get("region"), surface_min=lo, surface_max=hi, sort="prix_m2_asc", limit=limit)["data"]["lots"]
    return rows


def guide(f: dict, limit: int = 5) -> dict:
    from dalila.ontology import pourquoi

    try:  # the Brain's richer guide (incitations, démarches) when it is on main
        from dalila.ontology import guide_projet  # type: ignore[attr-defined]

        res = guide_projet(f.get("secteur"), f.get("region")) if f.get("secteur") else {}
        g = res.get("data", res)  # the contract row is the plain dict; accept a {data, source} wrapper too
    except Exception:
        g = {}
    p = pourquoi(f["secteur"])["data"] if f.get("secteur") else {}
    near = next((c["id"] for c in p.get("commodites", []) if c["id"] in ("port", "aeroport", "autoroute", "gare")), None)
    lots = _lots({**f, "proximite": f.get("proximite") or near}, limit)
    return {"secteur": {"id": p.get("secteur"), "label": p.get("label")}, "organismes": g.get("organismes") or p.get("organismes", []),
            "commodites": p.get("commodites") or [{"id": c["label"], **c} for c in g.get("commodites", [])],
            "incitations": g.get("incitations", []), "demarches": g.get("demarches", []), "lots": lots}


def qualifier_projet(faits: dict | None = None) -> dict:
    """{missing, question, complete, guide?}: the next fact among secteur, région, emplois, investissement, superficie; then the guide."""
    faits = dict(faits or {})
    lang = _lang(faits)
    f = resolve(faits)
    ordre = tree()["qualification"]["ordre"]
    missing = [x for x in ordre if x not in f]
    data = {"missing": missing, "question": _question(missing[0], lang) if missing else None, "complete": not missing,
            "faits": {k: f[k] for k in ordre if k in f}}
    src = ["arbre de qualification (data/projet_tree.json)"]
    if not missing:
        data["guide"] = guide(f)
        src += ["ontologie:dalila", "dump: lots, zones, commodites"]
    return {"data": data, "source": "; ".join(src)}


# ---- the study ---------------------------------------------------------------------------------------------------

def _public_url() -> str:
    from dalila import settings

    return str(settings.get("public_url", os.environ.get("AFI_PUBLIC_URL", "https://localhost:8000"))).rstrip("/")


def etudes_dir() -> Path:
    d = Path(os.environ.get("AFI_ETUDES_DIR", "data/cache/etudes"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def etude_projet(faits: dict | None = None, etape: int = 0) -> dict:
    """The guided 10-question study: the next question, or {pdf, resume} once the 10 facts are known."""
    faits = dict(faits or {})
    lang = _lang(faits)
    f = resolve(faits)
    ordre = tree()["etude"]["ordre"]
    total = tree()["etude"]["total"]
    missing = [x for x in ordre if x not in f]
    if missing:
        return {"data": {"etape": ordre.index(missing[0]), "total": total, "question": _question(missing[0], lang, "etude"), "manque": missing},
                "source": "étude de projet (data/projet_tree.json)"}
    from .rules import zone_rules
    from .services import fiche_service

    g = guide(f, limit=30)
    regles = []
    for zid in dict.fromkeys(l["zone_id"] for l in g["lots"]):
        r = zone_rules(zid, f["activite"])["data"]
        regles.append({"zone_id": zid, "zone": next(l["zone"] for l in g["lots"] if l["zone_id"] == zid), "statut": r["statut"],
                       "passages": [{k: m.get(k) for k in ("sous_zone", "article", "page", "texte_verbatim")} for m in r.get("matches", [])][:3]})
    # never propose a lot where the zone's cahier forbids the activité; those zones are listed, with the article, as « écartées »
    banned = {r["zone_id"] for r in regles if r["statut"] == "interdite"}
    g["lots"] = [l for l in g["lots"] if l["zone_id"] not in banned][:5]
    fiche = fiche_service("acquisition", {"zone_id": g["lots"][0]["zone_id"]})["data"] if g["lots"] else {}
    analyse = ""
    try:  # one paragraph at most, written by the Brain's model and figure-guarded there
        from dalila.agent.etude import analyse as brain_analyse  # type: ignore[import-not-found]

        analyse = brain_analyse(f, {"guide": g, "regles": regles, "fiche": fiche}) or ""
    except Exception:
        analyse = ""
    sid = hashlib.sha256(json.dumps(f, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    from .etude_pdf import write

    url = f"{_public_url()}/etudes/{sid}.pdf"
    write(etudes_dir() / f"{sid}.pdf", f, g, regles, fiche, analyse, lang, lien=url)
    resume = {"lots": [{"lot_id": l["lot_id"], "zone_id": l["zone_id"]} for l in g["lots"]],
              "organismes": [o["label"] for o in g["organismes"]], "regles": [{"zone_id": r["zone_id"], "statut": r["statut"]} for r in regles],
              "ecartees": [{"zone_id": r["zone_id"], "statut": r["statut"]} for r in regles if r["zone_id"] in banned]}
    return {"data": {"etape": total, "total": total, "pdf": url, "lien": url, "resume": resume},
            "source": "étude de projet; dump: lots, zones; cahiers des charges; ontologie:dalila; " + (fiche and "fiche acquisition" or "")}


# ---- the acquisition request --------------------------------------------------------------------------------------

def preparer_demande(faits: dict | None = None) -> dict:
    """A pre-filled acquisition request. It never submits: only the promoteur's own confirm button, in the front, does."""
    faits = dict(faits or {})
    formulaire, manque = {}, []
    lot_id = faits.get("lot_id")
    if not lot_id and str(faits.get("lot") or "").strip():  # the number the visitor gives (« lot 1957 »): one lot, or ask the zone
        q, args = "SELECT lot_id FROM lots WHERE numero = ?", [str(faits["lot"]).strip()]
        if faits.get("zone_id"):
            q, args = q + " AND zone_id = ?", args + [str(faits["zone_id"])]
        found = [r["lot_id"] for r in conn().execute(q, args).fetchall()]
        if len(found) == 1:
            lot_id = found[0]
        elif len(found) > 1:
            manque.append("zone")
    if lot_id:
        r = conn().execute("SELECT l.lot_id, l.numero, l.surface_m2, z.nom AS zone, z.gouvernorat FROM lots l JOIN zones z USING(zone_id) WHERE l.lot_id = ?",
                           (str(lot_id),)).fetchone()
        if r:
            formulaire.update(lot_id=r["lot_id"], lot=r["numero"], zone=r["zone"], gouvernorat=r["gouvernorat"], surface_m2=r["surface_m2"])
    if not formulaire:
        manque.append("lot")
    f = resolve({k: faits.get(k) for k in ("emplois", "investissement")})
    for k in ("societe", "activite"):
        if str(faits.get(k) or "").strip():
            formulaire[k] = str(faits[k]).strip()[:200]
        else:
            manque.append(k)
    for k in ("emplois", "investissement"):
        if k in f:
            formulaire[k] = f[k]
        else:
            manque.append(k)
    return {"data": {"formulaire": formulaire, "submitted": False, "manque": manque}, "source": "dump: lots, zones; faits de la conversation"}
