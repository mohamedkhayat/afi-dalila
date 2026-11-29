"""The project study as a PDF (story 100). Every figure printed here comes from a tool result (lots, fiche, rules); the
visitor's answers are shown as the tree's labels; at most one analysis paragraph from the Brain's figure-guarded `analyse`."""
from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

FONTS = Path(__file__).parent / "fonts"  # DejaVu Sans, bundled: the PDF looks the same on every OS (licence beside the files)
HEAD = {
    "fr": {"title": "Étude de projet", "by": "Préparée par Dalila, l'assistante de l'AFI", "projet": "Votre projet", "orgs": "Organismes et commodités utiles",
           "lots": "Lots disponibles proposés", "regles": "Ce que dit le cahier des charges", "acq": "Acquisition d'un lot", "analyse": "Analyse",
           "none": "Aucun lot disponible ne correspond pour le moment : contactez l'AFI.", "check": "texte en cours de vérification",
           "cols": ["Zone", "Lot", "Surface (m²)", "Prix au m² (DT)", "Prix total (DT)", "ZDR", "Distance (km)"], "yes": "oui", "no": "non",
           "labels": {"activite": "Activité", "secteur": "Secteur", "region": "Région", "superficie": "Superficie", "emplois": "Emplois",
                      "investissement": "Investissement", "proximite": "Proximité", "demarrage": "Démarrage", "financement": "Financement", "export": "Export"},
           "pieces": "Pièces", "conditions": "Conditions", "banned": "Les zones dont le cahier interdit votre activité ne sont pas proposées ci-dessus.", "note": "Les surfaces et les prix viennent des données de l'AFI. Rien n'est déposé en votre nom."},
}
HEAD["en"] = {**HEAD["fr"], "title": "Project study", "by": "Prepared by Dalila, the AFI assistant", "projet": "Your project", "orgs": "Useful bodies and amenities",
              "lots": "Available lots", "regles": "What the zone's specifications say", "acq": "Buying a lot", "analyse": "Analysis",
              "none": "No available lot matches yet: contact the AFI.", "check": "text being checked",
              "cols": ["Zone", "Lot", "Area (m²)", "Price per m² (DT)", "Total (DT)", "ZDR", "Distance (km)"], "yes": "yes", "no": "no",
              "pieces": "Documents", "conditions": "Conditions", "banned": "Zones whose specifications forbid your activity are not proposed above.", "note": "Areas and prices come from AFI data. Nothing is submitted on your behalf."}


def _n(x) -> str:
    if x is None:
        return "—"
    return f"{x:,.0f}".replace(",", " ") if float(x) == int(x) else f"{x:,.2f}".replace(",", " ")


def _option_label(fait: str, value: str, lang: str) -> str:
    from .projet import tree

    for section in ("qualification", "etude"):
        for o in tree()[section]["questions"].get(fait, {}).get("options", []):
            if o["valeur"] == value:
                return o.get(lang) or o["fr"]
    return value


QR_CAPTION = {"fr": "Scannez pour retrouver cette étude sur votre téléphone", "en": "Scan to open this study on your phone",
              "ar": "امسح الرمز لفتح هذه الدراسة على هاتفك"}


def write(path: Path, f: dict, g: dict, regles: list[dict], fiche: dict, analyse: str, lang: str = "fr", lien: str | None = None) -> Path:
    h = HEAD.get(lang, HEAD["fr"])
    pdf = FPDF()
    pdf.set_auto_page_break(True, margin=15)
    if (FONTS / "DejaVuSans.ttf").exists():
        pdf.add_font("dv", "", str(FONTS / "DejaVuSans.ttf"))
        pdf.add_font("dv", "B", str(FONTS / "DejaVuSans-Bold.ttf"))
        font = "dv"
        pdf.set_text_shaping(True)  # Arabic answers are shaped and laid out right to left
    else:
        font = "helvetica"
    pdf.add_page()
    pdf.set_font(font, "B", 18)
    pdf.set_text_color(23, 89, 139)
    pdf.cell(0, 10, h["title"], new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(font, "", 10)
    pdf.set_text_color(85, 101, 111)
    pdf.cell(0, 6, h["by"], new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    def section(title):
        pdf.ln(3)
        pdf.set_font(font, "B", 13)
        pdf.set_text_color(23, 89, 139)
        pdf.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(22, 35, 43)
        pdf.set_font(font, "", 10)

    section(h["projet"])
    for fait in ("activite", "secteur", "region", "superficie", "emplois", "investissement", "proximite", "demarrage", "financement", "export"):
        v = f.get(fait)
        if fait == "secteur":
            v = (g.get("secteur") or {}).get("label") or v
        elif fait not in ("activite", "region"):
            v = _option_label(fait, v, lang)
        pdf.set_font(font, "B", 10)
        pdf.cell(45, 6, h["labels"][fait])
        pdf.set_font(font, "", 10)
        pdf.multi_cell(0, 6, str(v or "—"), new_x="LMARGIN", new_y="NEXT")

    section(h["orgs"])
    orgs = ", ".join(o["label"] for o in g.get("organismes", [])) or "—"
    comms = ", ".join(c["label"] for c in g.get("commodites", [])) or "—"
    pdf.multi_cell(0, 6, f"{orgs}\n{comms}", new_x="LMARGIN", new_y="NEXT")
    for item in g.get("incitations", []) + g.get("demarches", []):
        pdf.multi_cell(0, 6, f"• {item.get('label', '')} ({item.get('source', '')})", new_x="LMARGIN", new_y="NEXT")

    section(h["lots"])
    if g.get("lots"):
        widths = [40, 14, 24, 28, 30, 12, 24]
        pdf.set_font(font, "B", 8)
        for w, c in zip(widths, h["cols"]):
            pdf.cell(w, 7, c, border=1)
        pdf.ln()
        pdf.set_font(font, "", 8)
        for l in g["lots"]:
            row = [l["zone"], str(l.get("numero") or ""), _n(l["surface_m2"]), _n(l["prix_m2"]), _n(l["prix_total"]), h["yes"] if l["zdr"] else h["no"],
                   _n(l.get("distance_km"))]
            for w, c in zip(widths, row):
                pdf.cell(w, 7, c[:30], border=1)
            pdf.ln()
    else:
        pdf.multi_cell(0, 6, h["none"], new_x="LMARGIN", new_y="NEXT")

    section(h["regles"])
    if any(r["statut"] == "interdite" for r in regles):
        pdf.multi_cell(0, 6, h["banned"], new_x="LMARGIN", new_y="NEXT")
    for r in regles:
        pdf.set_font(font, "B", 10)
        pdf.multi_cell(0, 6, f"{r['zone']} : {r['statut']}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font, "", 9)
        for p in r["passages"]:
            ref = " · ".join(str(x) for x in (p.get("sous_zone"), p.get("article"), p.get("page") and f"p. {p['page']}") if x)
            pdf.multi_cell(0, 5, f"{ref} — {p.get('texte_verbatim') or h['check']}", new_x="LMARGIN", new_y="NEXT")

    if fiche and not fiche.get("refus"):
        variante = {"zdr": "ZDR", "littoral_grand_tunis": "littoral / Grand Tunis"}.get(fiche.get("variante") or "", "")
        section(h["acq"] + (f" ({variante})" if variante else ""))
        for k in ("conditions", "pieces"):
            if fiche.get(k):
                pdf.set_font(font, "B", 10)
                pdf.cell(0, 6, h[k], new_x="LMARGIN", new_y="NEXT")
                pdf.set_font(font, "", 9)
                pdf.multi_cell(0, 5, fiche[k], new_x="LMARGIN", new_y="NEXT")

    if analyse:
        section(h["analyse"])
        pdf.multi_cell(0, 6, analyse, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_font(font, "", 8)
    pdf.set_text_color(85, 101, 111)
    pdf.multi_cell(0, 5, h["note"], new_x="LMARGIN", new_y="NEXT")
    if lien:  # the study's own link as a QR code: the investor leaves with it on their phone
        try:
            import io

            import segno
            buf = io.BytesIO()
            segno.make(lien, error="m").save(buf, kind="png", scale=5, border=1)
            buf.seek(0)
            pdf.ln(3)
            pdf.image(buf, w=32)
            pdf.cell(0, 5, QR_CAPTION.get(lang, QR_CAPTION["fr"]), new_x="LMARGIN", new_y="NEXT")
        except Exception:  # noqa: BLE001 - the study without its QR code is still the study
            pass
    pdf.output(str(path))
    return path
