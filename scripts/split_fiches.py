"""Split connaissances 13–26 into fiches de service, once, verbatim (SPEC « Guided services »).

    uv run python scripts/split_fiches.py dalila.db data/afi/fiches.json data/afi/fiches_review.md

For each connaissance listed in FICHES, the answer text is cut at its own headings (Conditions, Étapes, Pièces, Frais, Lieu de
dépôt, Lien) into `{conditions, etapes, pieces, frais, lieu, lien, source: "connaissance#<id>", verifie: false}`. Nothing is
reworded: a field is exactly the text between two headings. A person reads `fiches_review.md` against the connaissance and sets
`verifie` to true in fiches.json; the seed imports the file. Output stays in data/afi/ (gitignored: derived from AFI's dump).

The service ↔ connaissance mapping below is from the SPEC (acquisition: ZDR 13, 14; littoral / Grand Tunis 15–17); the
others are placeholders to confirm against the real connaissances.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys

# service, variante, connaissance ids (joined in order, the first heading wins). CONFIRM the ids 18-26 against the dump.
FICHES = [
    ("acquisition", "zdr", [13, 14]), ("acquisition", "littoral_grand_tunis", [15, 16, 17]), ("enchere", "", [18]),
    ("attestation_insertion_hypotheque", "", [19]), ("mainlevee", "", [20]), ("acte_de_precision", "", [21]),
    ("autorisation_de_vente", "", [22]), ("attestation_situation_fonciere", "", [25]), ("copie_conforme", "", [26]),
]
HEADINGS = {
    "conditions": r"conditions?|شروط",
    "etapes": r"[ée]tapes?|proc[ée]dure|d[ée]marches?|مراحل",
    "pieces": r"pi[èe]ces?(?: à fournir| justificatives)?|documents?(?: à fournir)?|وثائق|الوثائق",
    "frais": r"frais|tarifs?|co[uû]t|redevances?|معلوم|مصاريف",
    "lieu": r"lieu(?: de d[ée]p[ôo]t)?|d[ée]p[ôo]t|où d[ée]poser|مكان",
    "lien": r"lien|plus d'informations?|site|رابط",
}
_HEAD = re.compile(r"^\s*(?:[-*#\d.)]*\s*)?(?P<h>" + "|".join(f"(?P<{k}>{v})" for k, v in HEADINGS.items()) + r")\s*(?:[:：]|\n)", re.I | re.M)


def split(text: str) -> dict[str, str | None]:
    out: dict[str, str | None] = {k: None for k in HEADINGS}
    marks = [(m.start(), m.end(), next(k for k in HEADINGS if m.group(k))) for m in _HEAD.finditer(text)]
    for i, (_, end, key) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        chunk = text[end:stop].strip()
        if chunk and not out[key]:
            out[key] = chunk
    url = re.search(r"https?://\S+", text)
    if url and not out["lien"]:
        out["lien"] = url.group(0).rstrip(".,)")
    return out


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
        fiches.append(f)
        md.append(f"\n## {service} {variante or ''} (connaissance#{', #'.join(map(str, ids))})\n")
        md += [f"- **{k}**: {f[k] or '— NOT FOUND, read the connaissance'}" for k in HEADINGS]
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(fiches, fh, ensure_ascii=False, indent=1)
    with open(out_md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print(len(fiches), "fiches written")


if __name__ == "__main__":
    main(*sys.argv[1:4])
