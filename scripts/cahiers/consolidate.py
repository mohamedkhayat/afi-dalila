"""Turn the page extractions into zone rules: one row per passage, keyed by zone id (the PDF's prefix, as in lots_kml) and sous-zone.

Usage: python -I scripts/cahiers/consolidate.py data/afi/cahiers_extraits.jsonl data/afi/zone_rules.json data/afi/zone_rules_review.md
Output text is the model's reading of the scans: `verifie: false` until a person checks it against the page.
"""
import json, re, sys
from collections import defaultdict

STATUS = {"interdites": "interdite", "sous_conditions": "sous_conditions", "autorisees": "autorisée", "autre_activite": "autorisée", "vocation": "vocation"}
# Urban-planning codes (UIa, UIb, UVa, Ucv, UBa, NAs); OCR reads "UIa" as "Ula". Older cahiers say « ZONE A » … « ZONE D ».
SOUS_ZONE = re.compile(r"\b(U[IilL1|][a-z]|UV[a-z]|UB[a-z]|U[Cc][Vv]|NA[sS]?)\b|\b[Zz][Oo][Nn][Ee]\s*«?\s*([A-DV])\s*»?(?![\w’'])")
OFF_TOPIC = re.compile(r"morcel|remembr|hauteur|implant|stationn|eau potable|assainiss|voirie|clôture|cloture|aspect|emprise|plantation|réseau|reseau|pièces graphiques|hygiène", re.I)
ON_TOPIC = re.compile(r"activit|établissement|etablissement|industri|usage|vocation|zoning|catégorie|categorie|commerc|habitation|huiler|نشاط|أنشطة|الأنشطة|مؤسسات|المؤسسات|صناع|ممنوع|محجر", re.I)


def norm_sz(s):
    m = SOUS_ZONE.search(s or "")
    if not m: return None
    if m.group(2): return m.group(2)
    return re.sub(r"^U[ilL1|]", "UI", m.group(1)).replace("UCv", "Ucv").replace("UCV", "Ucv").replace("NAS", "NAs")


RULE_TYPES = {"interdites", "sous_conditions", "autorisees"}


def is_continuation(article):
    """The page starts mid-list: the model had no article heading to copy."""
    return not article or article.strip().lower().startswith("(suite")


def continuation_targets(pages):
    """Pages that follow a page with rule passages. A list that runs over the page break is read as nothing at the top of the next page
    (Beni Khalled p.27: the end of Article 1's forbidden list, « … tannerie et huileries », was missed), so these are the pages to read again."""
    out = []
    for (pdf, page) in pages:
        prev = (pages.get((pdf, page - 1)) or {}).get("data") or {}
        if any(e.get("type") in RULE_TYPES for e in prev.get("extraits", [])):
            out.append((pdf, page))
    return sorted(out)


def consolidate(pages):
    rows, current, last_article = [], {}, {}
    for (pdf, page) in sorted(pages):
        d = pages[(pdf, page)].get("data") or {}
        sz = norm_sz(d.get("zone")) or norm_sz(d.get("titre_courant"))
        if sz: current[pdf] = sz
        for e in d.get("extraits", []):
            if e.get("type") not in STATUS: continue
            art, txt = e.get("article") or "", re.sub(r"\s+", " ", e.get("texte") or "").strip()
            if is_continuation(art) and last_article.get(pdf):
                art = last_article[pdf] + " (suite)"  # the list goes on from the page before
            elif art:
                last_article[pdf] = re.sub(r"\s*\(suite\)$", "", art)
            if not txt or (OFF_TOPIC.search(art) and not ON_TOPIC.search(art)) or not ON_TOPIC.search(art + " " + txt): continue
            rows.append({"zone_id": pdf.split("__")[0], "pdf": pdf, "page": page, "page_imprimee": d.get("numero_imprime"),
                         "sous_zone": norm_sz(e.get("article")) or current.get(pdf), "article": art or None,
                         "statut": STATUS[e["type"]], "texte": txt, "verifie": False})
    return rows


if __name__ == "__main__":
    pages = {}
    for l in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(l); pages[(r["pdf"], r["page"])] = r  # later runs win
    rows = consolidate(pages)
    with open(sys.argv[2], "w", encoding="utf-8") as out: json.dump(rows, out, ensure_ascii=False, indent=1)
    by = defaultdict(list)
    for r in rows: by[r["pdf"]].append(r)
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        f.write("# Zone rules from the cahiers des charges\n\nRead by gemma4-31b from the scans. Not checked yet: tick `verifie` in zone_rules.json once a passage matches its page.\n")
        for pdf, rs in by.items():
            f.write(f"\n## {pdf} (zone {rs[0]['zone_id']})\n\n")
            for r in rs:
                f.write(f"- p.{r['page']} (imprimé {r['page_imprimee']}) · {r['sous_zone'] or '—'} · {r['article'] or '?'} · **{r['statut']}**: {r['texte']}\n")
    print(len(rows), "rules,", len(by), "zones,", sum(1 for r in rows if r["sous_zone"]), "with a sous-zone")
