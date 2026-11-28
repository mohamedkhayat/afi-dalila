"""Split connaissances 13–26 into fiches de service, once, verbatim (SPEC « Guided services »).

    uv run python scripts/split_fiches.py dalila.db data/afi/fiches.json data/afi/fiches_review.md

For each connaissance listed in FICHES, the answer text is cut at its own headings (Conditions, Étapes, Pièces, Frais, Lieu de
dépôt, Lien) into `{conditions, etapes, pieces, frais, lieu, lien, source: "connaissance#<id>", verifie: false}`. Nothing is
reworded: a field is exactly the text between two headings. A person reads `fiches_review.md` against the connaissance and sets
`verifie` to true in fiches.json; the seed imports the file. Output stays in data/afi/ (gitignored: derived from AFI's dump).

The service ↔ connaissance mapping below follows the questions of connaissances 13–26 in the dump.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys

# service, variante, connaissance ids, from the dump's own questions 13–26 (26 is the AFI contact, used by the seed).
# 16 is « Étapes d'acquisition (zones littorales / Grand Tunis) »: the ZDR fiche has no steps of its own in the dump.
FICHES = [
    ("acquisition", "zdr", [13, 14]), ("acquisition", "littoral_grand_tunis", [15, 17, 16]),
    ("attestation_situation_fonciere", "", [18]), ("attestation_insertion_hypotheque", "", [19]), ("acte_de_precision", "", [20]),
    ("autorisation_de_vente", "", [21]), ("copie_conforme", "", [22]), ("mainlevee", "", [23]), ("enchere", "", [24, 25]),
]
HEADINGS = {
    "conditions": r"conditions?|شروط",
    "etapes": r"[ée]tapes?|proc[ée]dure|d[ée]marches?|d[ée]roulement|مراحل",
    "pieces": r"pi[èe]ces?(?: à fournir| justificatives)?|documents?(?: à fournir| requis)?|وثائق|الوثائق",
    "frais": r"frais|tarifs?|co[uû]t|redevances?|معلوم|مصاريف",
    "lieu": r"lieu(?: de d[ée]p[ôo]t)?|où d[ée]poser|مكان",
    "lien": r"lien|plus d'informations?|site|رابط",
}
# A heading starts a line (not a numbered list item: « 1) Dépôt de la demande : » is a step, not a heading), or follows
# the dash of a title line (« Attestation X — frais : 50 DT. »). It may carry a qualifier before its colon
# (« Documents requis — zones de développement régional : », « Étapes d'acquisition d'un lot (zones littorales) : »).
_HEAD = re.compile(r"(?:^[ \t]*(?:[-*#•][ \t]*)?|(?P<dash>[—–])[ \t]*)(?P<h>" + "|".join(f"(?P<{k}>{v})" for k, v in HEADINGS.items())
                   + r")\b(?:[ \t]+[^:\n]{0,100}?)?[ \t]*[:：]", re.I | re.M)


_SOURCE = re.compile(r"\(Source\b[^)]*\)", re.I)  # « (Source : site officiel… — www…) » closes each connaissance
_LINK = re.compile(r"(?:https?://|www\.)[^\s)]+")


def split(text: str) -> dict[str, str | None]:
    out: dict[str, str | None] = {k: None for k in HEADINGS}
    tail = " ".join(m.group(0) for m in _SOURCE.finditer(text))
    text = _SOURCE.sub(lambda m: " " * len(m.group(0)), text)  # blanked, not removed: fields stay exact substrings
    body = text
    marks = [(m.start(), m.end(), next(k for k in HEADINGS if m.group(k)), bool(m.group("dash"))) for m in _HEAD.finditer(text)]
    for i, (_, end, key, inline) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        eol = text.find("\n", end)
        eol = eol if eol >= 0 else len(text)
        if inline and text[end:eol].strip():  # « Titre — frais : 50 DT. » ends with its line; « Titre — conditions : » then a list does not
            stop = min(stop, eol)
        chunk = text[end:stop].strip()
        if chunk and not out[key]:
            out[key] = chunk
    url = _LINK.search(tail) or _LINK.search(body)
    if url and not out["lien"]:
        out["lien"] = url.group(0).rstrip(".,)")
    return out


def not_verbatim(fiche: dict, text: str) -> list[str]:
    """Fields that are not an exact substring of the connaissance text: they must be empty before anyone ticks `verifie`."""
    return [k for k in HEADINGS if fiche.get(k) and fiche[k] not in text]


def main(db_path: str, out_json: str, out_md: str) -> None:
    c = sqlite3.connect(db_path)
    rows = {r[0]: r[1] for r in c.execute("SELECT id, reponse FROM connaissances")}
    fiches, md = [], ["# Fiches de service: to check against the connaissance\n\nSet `verifie` to true in fiches.json once a field matches.\n"]
    for service, variante, ids in FICHES:
        text = "\n\n".join(rows[i] for i in ids if i in rows)
        if not text:
            print(f"missing connaissance(s) {ids} for {service} {variante}", file=sys.stderr)
            continue
        f = {"service": service, "variante": variante, **split(text), "source": f"connaissance#{ids[0]}", "verifie": False}
        bad = not_verbatim(f, text)
        if bad:
            raise SystemExit(f"{service} {variante}: not verbatim: {bad}")
        fiches.append(f)
        md.append(f"\n## {service} {variante or ''} (connaissance#{', #'.join(map(str, ids))})\n")
        md.append("Champs découpés (copiés mot pour mot, contrôle automatique passé) :\n")
        md += [f"- **{k}**: {f[k] or '— absent du texte AFI'}" for k in HEADINGS]
        md.append("\n<details><summary>Texte complet de la connaissance</summary>\n\n" + text + "\n\n</details>\n")
        md.append(f"- [ ] Relu : le découpage correspond au texte (puis `python scripts/split_fiches.py --verifie {service} {variante or '-'}`)\n")
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(fiches, fh, ensure_ascii=False, indent=1)
    with open(out_md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print(len(fiches), "fiches written")


def mark_verified(fiches_json: str, service: str, variante: str, par: str = "une personne de l'équipe") -> None:
    """Tick one fiche (or all with service « --tous ») after reading it against the connaissance; who read it is recorded."""
    fiches = json.load(open(fiches_json, encoding="utf-8"))
    hit = fiches if service == "--tous" else [f for f in fiches if f["service"] == service and f["variante"] == ("" if variante == "-" else variante)]
    if not hit:
        raise SystemExit(f"no fiche {service} {variante}")
    for f in hit:
        f["verifie"], f["verifie_par"] = True, par
    json.dump(fiches, open(fiches_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{service} {variante}: verifie")


if __name__ == "__main__":
    if sys.argv[1] == "--verifie":
        mark_verified("data/afi/fiches.json", sys.argv[2], sys.argv[3], *sys.argv[4:5])
    else:
        main(*sys.argv[1:4])
