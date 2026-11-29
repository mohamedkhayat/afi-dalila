"""The degraded mode (DALILA.pptx slide 12: « mode dégradé si l'IA ne répond pas »): when the model does not answer, a plain lot
search is still answered from the database, with real lots and their figures, and says so. Anything else gets the usual « agent
indisponible » answer with the AFI contact. No model, no network: words and numbers read from the message.
"""
from __future__ import annotations

import re

from ._text import norm
from .lots import search_lots

NEAR = [("port", ("port", "ميناء", "mina", "harbour", "harbor")), ("aeroport", ("aeroport", "airport", "مطار", "matar")),
        ("autoroute", ("autoroute", "highway", "motorway", "طريق سيارة", "otoroute")), ("gare", ("gare", "railway", "train station", "محطة"))]
CHEAP = ("moins cher", "pas cher", "cheapest", "cheap", "ارخص", "rkhis", "rkhes")
# one number right before its unit: « 3000 m² », « 3 000 m² », « 3.000 m2 »; never two numbers glued (« lot 12, 3000 m2 »)
_SURFACE = re.compile(r"(?<![\d.,])(\d{1,3}(?:[ .\u202f\u00a0]\d{3})+|\d+)(?:,\d+)?\s*(?:m²|m2|mètres? carrés?|metres? carres?|sqm|square met|متر|م²|م2)", re.I)
LAND = ("lot", "lots", "terrain", "terrains", "parcelle", "plot", "plots", "land", "site", "ارض", "قطعه", "قطع", "لوط", "9at3a", "ard", "cherche", "search", "looking", "need")
NOT_SEARCH = ("document", "documents", "piece", "pieces", "papier", "papiers", "dossier", "procedure", "demarche", "delai", "combien de temps", "incitation",
              "avantage", "subvention", "how long", "procedure", "paper", "وثائق", "وثيقه", "اجراءات", "ملف", "منحه", "امتيازات")


def _has(m: str, word: str) -> bool:
    """A whole word (« airport » is not « port »); an Arabic word may carry « ال », « ب », « بال », « في » or « و » before it."""
    return re.search(rf"(?<!\w)(?:ال|بال|ب|في|و)?{re.escape(norm(word))}(?!\w)", m) is not None


def _gouvernorats():
    from dalila.ontology.data import GOUVERNORATS
    return [(fr, ar) for _, fr, ar in GOUVERNORATS]


def parse(message: str) -> dict | None:
    """The lot-search criteria a message states (gouvernorat, surface, nearby commodité, cheapest first), or None if it states none."""
    m = f" {norm(message)} "
    if any(_has(m, w) for w in NOT_SEARCH):  # documents, procedures, incentives: a question for the full assistant or the AFI
        return None
    out: dict = {}
    for fr, ar in _gouvernorats():
        if _has(m, fr) or (fr != "Tunis" and _has(m, ar)):  # « تونس » is also the country
            out["gouvernorat"] = fr
            break
    s = _SURFACE.search(message)
    if s:
        n = float(re.sub(r"[\s.\u202f\u00a0]", "", s.group(1)))
        if n >= 50:
            out["surface_min"], out["surface_max"] = int(round(0.8 * n)), int(round(1.2 * n))
    for t, words in NEAR:
        if any(_has(m, w) for w in words):
            out["near"] = t
            break
    if any(_has(m, w) for w in CHEAP):
        out["sort"] = "prix_asc"
    if not out or not (any(_has(m, w) for w in LAND) or "surface_min" in out):  # a lot search says so: a lot, a plot, a surface
        return None
    return out


T = {
    "fr": {"note": "Dalila répond en mode simplifié : l'assistant intelligent est momentanément indisponible. Voici les lots disponibles qui correspondent à votre recherche",
           "none": "Dalila répond en mode simplifié : l'assistant intelligent est momentanément indisponible, et aucun lot disponible ne correspond à ces critères. Essayez une autre surface ou une autre région, ou contactez l'AFI.",
           "lot": "Lot", "per": "DT/m²", "more": "Pour une réponse complète (règles de la zone, démarches, avantages), réessayez dans un instant."},
    "en": {"note": "Dalila is answering in simplified mode: the smart assistant is briefly unavailable. Here are the available plots matching your search",
           "none": "Dalila is answering in simplified mode: the smart assistant is briefly unavailable, and no available plot matches these criteria. Try another area or region, or contact the AFI.",
           "lot": "Plot", "per": "TND/m²", "more": "For a complete answer (zone rules, procedures, incentives), try again in a moment."},
    "ar": {"note": "تجيب دليلة بشكل مبسّط: المساعد الذكي غير متاح مؤقتًا. هذه القطع المتاحة التي تطابق بحثك",
           "none": "تجيب دليلة بشكل مبسّط: المساعد الذكي غير متاح مؤقتًا، ولا توجد قطعة متاحة تطابق هذه المعايير. جرّب مساحة أو جهة أخرى، أو اتصل بالوكالة.",
           "lot": "قطعة", "per": "د/م²", "more": "لإجابة كاملة (قواعد المنطقة، الإجراءات، الامتيازات) أعد المحاولة بعد قليل."},
}
_nf = lambda v: f"{v:,.0f}".replace(",", " ") if v is not None else "—"


def answer(message: str, lang: str | None = "fr", script: str | None = None) -> str | None:
    """A lot-search answer built from the database alone, in the visitor's language (French, English or Arabic), or None.
    Arabizi gets None: the usual « indisponible » answer has an arabizi version, this one does not."""
    if script == "arabizi":
        return None
    crit = parse(message)
    if not crit:
        return None
    s = T["ar" if lang in ("ar", "tn", "dz", "ly") else "en" if lang in ("en", "de", "tr") else "fr"]
    lots = search_lots(**crit, limit=3)["data"]["lots"]
    if not lots:
        return s["none"]
    lines = [f"- [[LOT:{l['lot_id']}:{s['lot']} {l['numero']} · {l['zone']}]] ({l['gouvernorat']}) : {_nf(l['surface_m2'])} m², "
             f"{_nf(l['prix_m2'])} {s['per']}" for l in lots]
    return f"{s['note']} :\n" + "\n".join(lines) + f"\n\n{s['more']}"
