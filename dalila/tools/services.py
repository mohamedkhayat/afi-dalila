"""guide_service, fiche_service, contact_afi: walk an investeur to the right service de l'AFI and quote its fiche.

The tree (`data/services_tree.json`) guides Dalila, it does not script her: she passes the facts she already has,
and gets back the services still possible, the facts still missing and one suggested question. To add a service:
one node in the tree and one fiche.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ._ctx import conn
from ._text import DIALECTS, norm

TREE_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "services_tree.json"
LANGS = ("fr", "en", "ar", "de", "tr")  # tn, dz, ly are answered with the Arabic labels


@lru_cache(maxsize=1)
def tree() -> dict:
    return json.loads(TREE_PATH.read_text(encoding="utf-8"))


def _label(d: dict, lang: str) -> str:
    return d.get(lang) or d["fr"]


def _lang(faits: dict) -> str:
    lg = str(faits.get("lang") or "fr")[:2]
    return lg if lg in LANGS else ("ar" if lg in DIALECTS else "fr")


def _infer_region(faits: dict) -> tuple[dict, dict]:
    """A zone (or a lot) gives the region: ZDR, otherwise littoral / Grand Tunis. Returns (facts, what was inferred)."""
    faits, infere = dict(faits), {}
    if "region" not in faits:
        zid = faits.get("zone_id")
        if zid is None and faits.get("lot_id"):
            r = conn().execute("SELECT zone_id FROM lots WHERE lot_id = ?", (str(faits["lot_id"]),)).fetchone()
            zid = r["zone_id"] if r else None
        if zid is not None:
            z = conn().execute("SELECT zdr FROM zones WHERE zone_id = ?", (str(zid),)).fetchone()
            if z is not None:
                faits["region"] = infere["region"] = "zdr" if z["zdr"] else "littoral_grand_tunis"
    return faits, infere


def _resolve(faits: dict) -> dict:
    """Facts as the tree knows them. A value already in the tree is kept; anything else (the visitor's own words, as the model
    passes them) is matched against each option's `mots`, over all the free text given. `zdr: true/false` gives the region."""
    t = tree()
    out = dict(faits)
    text = " " + norm(" ".join(str(v) for v in faits.values() if isinstance(v, str))) + " "
    if isinstance(faits.get("zdr"), bool) and "region" not in faits:
        out["region"] = "zdr" if faits["zdr"] else "littoral_grand_tunis"
    for fait, q in t["questions"].items():
        values = {o["valeur"] for o in q["options"]} | {s["quand"][fait] for s in t["services"] if fait in s["quand"]}
        if out.get(fait) in values:
            continue
        out.pop(fait, None)
        scores = [(sum(1 for m in o.get("mots", []) if norm(m) in text), o["valeur"]) for o in q["options"]]
        best = max(scores, default=(0, None))
        if best[0]:
            out[fait] = best[1]
    if out.get("but") and "objet" not in out:
        out["objet"] = "document"  # a purpose is only asked for a document
    return out


def _compatible(service: dict, faits: dict) -> bool:
    # a known fact the service does not depend on rules it out too: « prêt bancaire » is never an acquisition or an enchère
    return all(faits.get(k) is None or service["quand"].get(k) == faits[k] for k in ("objet", "but"))


def _choix(fait: str, lang: str, candidates: list[dict]) -> dict:
    q = tree()["questions"][fait]
    valid = {v for s in candidates for k, v in s["quand"].items() if k == fait}
    opts = [o for o in q["options"] if not valid or o["valeur"] in valid or fait == "region"]
    labels = [_label(o, lang) for o in opts]
    return {"fait": fait, "texte": _label(q, lang),
            "options": [{"valeur": o["valeur"], "label": lab, "tag": f"[[CHOIX:{lab}]]"} for o, lab in zip(opts, labels)],
            "choix": "|".join(labels)}  # write it as [[CHOIX:…]] with exactly this content: one button per label


def guide_service(faits: dict | None = None) -> dict:
    """Services still possible, facts still missing, and a suggested next question with `[[CHOIX:…]]` options (BF22)."""
    faits = dict(faits or {})
    lang = _lang(faits)
    faits, infere = _infer_region(_resolve(faits))
    t = tree()
    valid = {k: {o["valeur"] for o in q["options"]} | {s["quand"][k] for s in t["services"] if k in s["quand"]} for k, q in t["questions"].items()}
    known = {k: faits[k] for k in t["ordre"] if faits.get(k) in valid[k]}  # only the tree's own values: nothing invented is echoed
    cands = [s for s in t["services"] if _compatible(s, known)]
    manquants: list[str] = []
    question = None
    if len(cands) != 1:
        # the first fact in the tree's order that still separates the candidates
        for fait in t["ordre"]:
            if fait in known or fait == "region":
                continue
            if len({s["quand"].get(fait) for s in cands}) > 1 or any(fait not in s["quand"] for s in cands):
                manquants.append(fait)
                question = _choix(fait, lang, cands)
                break  # one question at a time: later facts may stop mattering once this one is answered
    elif cands[0].get("variante") and cands[0]["variante"]["fait"] not in known:
        fait = cands[0]["variante"]["fait"]
        manquants.append(fait)
        question = _choix(fait, lang, cands)
    return {"data": {
        "services": [{"id": s["id"], "nom": _label(s["nom"], lang)} for s in cands],
        "service_trouve": cands[0]["id"] if len(cands) == 1 and not manquants else None,
        "faits": known, "faits_infere": infere, "manquants": manquants, "question_suggeree": question,
    }, "source": "arbre des services (data/services_tree.json)"}


def fiche_service(service: str, faits: dict | None = None) -> dict:
    """The fiche of a service, quoted verbatim (conditions, étapes, pièces, frais, lieu, lien). Refuses until the tree's distinguishing facts are known."""
    faits = dict(faits or {})
    lang = _lang(faits)
    faits, infere = _infer_region(_resolve(faits))
    node = next((s for s in tree()["services"] if s["id"] == service), None)
    if node is None:
        return {"data": {"refus": True, "raison": "service_inconnu", "services": [s["id"] for s in tree()["services"]]}, "source": "arbre des services"}
    variante = ""
    if node.get("variante"):
        fait = node["variante"]["fait"]
        if faits.get(fait) not in node["variante"]["valeurs"]:
            return {"data": {"refus": True, "raison": "fait_manquant", "manquants": [fait], "question_suggeree": _choix(fait, lang, [node]),
                             "faits_infere": infere}, "source": "arbre des services"}
        variante = node["variante"]["valeurs"][faits[fait]]
    f = conn().execute("SELECT * FROM fiches WHERE service = ? AND variante = ?", (service, variante)).fetchone()
    if f is None:
        return {"data": {"refus": True, "raison": "fiche_absente", "service": service}, "source": "arbre des services"}
    return {"data": {
        "refus": False, "service": service, "nom": _label(node["nom"], lang), "variante": variante or None, "faits_infere": infere,
        "conditions": f["conditions"], "etapes": f["etapes"], "pieces": f["pieces"], "frais": f["frais"], "lieu": f["lieu"],
        "lien": href(f["lien"]), "tag_pdf": f"[[PDF:{href(f['lien'])}]]" if f["lien"] else None, "verifie": bool(f["verifie"]),
    }, "source": f["source"]}


def href(lien: str | None) -> str | None:
    """A link the visitor can click: the fiche's own address, with https:// added when it starts with www."""
    if not lien:
        return None
    return f"https://{lien}" if lien.startswith("www.") else lien


def contact_afi(besoin: str | None = None, lang: str | None = None) -> dict:
    """The AFI contact. With a `besoin` (a request no service or data answers), the need is recorded for the needs analysis (BF24)."""
    c = conn()
    if besoin and besoin.strip():
        from dalila.learning import record_need  # the Brain's needs analysis (BF24), anonymised there

        record_need(besoin.strip(), lang or "")
    row = c.execute("SELECT valeur FROM config WHERE cle = 'contact'").fetchone()
    contact = json.loads(row["valeur"]) if row else {}
    return {"data": {"contact": contact, "contact_configure": bool(contact), "besoin_enregistre": bool(besoin and besoin.strip())},
            "source": "configuration AFI (contact)"}


def demander_conseiller(resume, questions=None) -> dict:
    """The hand-off to an AFI adviser (DALILA.pptx slide 12, « relais humain »): Dalila writes the summary, the visitor reads it,
    may correct it, adds how to reach them and sends it with their own button. Dalila never sends it herself."""
    qs = [str(q)[:200] for q in (questions if isinstance(questions, list) else [questions] if questions else [])][:8]
    return {"data": {"resume": str(resume or "")[:1500], "questions": qs, "envoye": False,
                     "note": "Brouillon pour le visiteur : il le relit, ajoute ses coordonnées et l'envoie lui-même."},
            "source": "dalila (résumé de la conversation)"}
