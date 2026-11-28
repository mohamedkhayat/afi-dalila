"""Seed the local SQLite database from AFI's MariaDB dump.

    uv run python -m dalila.seed "Chatbot Dalila/Dalila use case 1/afi.sql"
    uv run python -m dalila.seed "…/afi.sql" --inspect      # list the tables and columns found, import nothing
    uv run python -m dalila.seed --fixture                  # the invented demo data the tests run on

Confidentiality (HANDOFF, SPEC « Confidentiality »): any column whose name contains `PROMOTEUR` or `INV_ID` is dropped while the
dump is parsed, in every table, so a lot holder is never in memory past the tokenizer, never in SQLite. `LOT_PROJET`
(which can hold a person's name) is turned into a secteur and the text is thrown away.

The mapping below is written for the AFI dump's own schema (`--inspect` lists it). Codes without a lookup table
(`gouv_id`, `com_id`, `LOT_ETAT`) are decoded from the data itself; see the constants.
"""
from __future__ import annotations

import ast
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import db
from .tools.services import href

HOLDER = re.compile(r"promoteur|inv_id|investisseur", re.I)  # lot holders, by name or by id
ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------------------------- dump parsing


def _unescape(ch: str) -> str:
    return {"0": "\0", "n": "\n", "r": "\r", "t": "\t", "b": "\b", "Z": "\x1a"}.get(ch, ch)


def _parse_tuple(s: str, i: int) -> tuple[list, int]:
    """Parse `( v, v, … )` starting at s[i] == '('. Returns the values and the index after ')'."""
    assert s[i] == "(", s[i : i + 40]
    i += 1
    vals: list = []
    n = len(s)
    while True:
        while s[i] in " \n\r\t":
            i += 1
        c = s[i]
        if c == "'":
            i += 1
            buf = []
            while True:
                c = s[i]
                if c == "\\":
                    buf.append(_unescape(s[i + 1]))
                    i += 2
                elif c == "'":
                    if i + 1 < n and s[i + 1] == "'":
                        buf.append("'")
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    buf.append(c)
                    i += 1
            vals.append("".join(buf))
        else:
            j = i
            while s[j] not in ",)":
                j += 1
            tok = s[i:j].strip()
            i = j
            if tok.upper() == "NULL":
                vals.append(None)
            else:
                try:
                    vals.append(int(tok))
                except ValueError:
                    try:
                        vals.append(float(tok))
                    except ValueError:
                        vals.append(tok)
        while s[i] in " \n\r\t":
            i += 1
        if s[i] == ",":
            i += 1
            continue
        assert s[i] == ")", s[i : i + 40]
        return vals, i + 1


_CREATE = re.compile(r"CREATE TABLE (?:IF NOT EXISTS )?`(?P<t>[^`]+)`\s*\(")
_INSERT = re.compile(r"INSERT INTO `(?P<t>[^`]+)`\s*(?:\((?P<cols>[^)]*)\))?\s*VALUES\s*", re.S)


def parse_dump(sql: str) -> dict[str, tuple[list[str], list[list]]]:
    """`{table: (columns, rows)}`. Columns named like a lot holder are removed from both."""
    declared: dict[str, list[str]] = {}
    for m in _CREATE.finditer(sql):
        depth, i = 1, m.end()
        while depth and i < len(sql):  # the table body ends at the matching parenthesis (types like int(11) nest)
            depth += {"(": 1, ")": -1}.get(sql[i], 0)
            i += 1
        body = sql[m.end() : i - 1]
        declared[m.group("t")] = re.findall(r"(?:^|,)\s*`([^`]+)`", re.sub(r"\([^()]*\)", "", body))
    tables: dict[str, tuple[list[str], list[list]]] = {}
    for m in _INSERT.finditer(sql):
        t = m.group("t")
        cols = [c.strip(" `\n") for c in m.group("cols").split(",")] if m.group("cols") else declared.get(t, [])
        keep = [k for k, c in enumerate(cols) if not HOLDER.search(c)]
        out_cols = [cols[k] for k in keep]
        i = m.end()
        rows = []
        while True:
            vals, i = _parse_tuple(sql, i)
            if len(vals) != len(cols):
                raise ValueError(f"{t}: {len(vals)} values for {len(cols)} columns near {sql[i - 60 : i]!r}")
            rows.append([vals[k] for k in keep])
            while sql[i] in " \n\r\t":
                i += 1
            if sql[i] == ",":
                i += 1
                while sql[i] in " \n\r\t":
                    i += 1
                continue
            break
        existing = tables.get(t)
        if existing:
            existing[1].extend(rows)
        else:
            tables[t] = (out_cols, rows)
    return tables


# --------------------------------------------------------------------------------------------- normalising
# The AFI dump's own codes, read from its data (no lookup table ships with it):
# gouv_id is the alphabetical French order of the 24 gouvernorats (zone names confirm every one);
# com_id: 1 aéroport, 2 port, 3 gare, 4 autoroute, 5 route nationale, 10 gazoduc, 12 OTC; the others are empty.
GOUVERNORATS = ["Tunis", "Ariana", "Ben Arous", "Manouba", "Béja", "Bizerte", "Gabès", "Gafsa", "Jendouba", "Kairouan", "Kasserine",
                "Kébili", "Le Kef", "Mahdia", "Médenine", "Monastir", "Nabeul", "Sidi Bouzid", "Siliana", "Sfax", "Sousse", "Tataouine",
                "Tozeur", "Zaghouan"]
COMMODITES = {1: "aeroport", 2: "port", 3: "gare", 4: "autoroute", 5: "route", 10: "gaz", 12: "otc"}
TUNISIA = ((30.0, 37.6), (7.4, 11.7))  # lat, lon bounds: two zones of the dump carry 0,0 or their latitude twice
LOT_LIBRE = 1  # LOT_ETAT 1 is « disponible » (it matches the old Dalila's counts); other codes are shown as « non disponible »


def load_secteurs() -> list[tuple[str, str, str, str]]:
    """The 26 curated secteurs `(id, label_fr, label_ar, keywords)` from scripts/secteurs.py, read as data (the file is a script)."""
    tree = ast.parse((ROOT / "scripts" / "secteurs.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "SECTEURS":
            return ast.literal_eval(node.value)
    raise RuntimeError("SECTEURS not found in scripts/secteurs.py")


def classify(projet: str | None, secteurs) -> str | None:
    """First keyword match wins, specific before general (same rule as scripts/secteurs.py). The text is not kept."""
    if not projet:
        return None
    for sid, _fr, _ar, kw in secteurs:
        if re.search(kw, projet, re.I):
            return sid
    return None


def _num(v):
    if v is None or v == "":
        return None
    try:
        return float(str(v).replace(",", ".").replace(" ", ""))
    except ValueError:
        return None


def _kml_to_polygon(v) -> str | None:
    """KML `lon,lat,alt lon,lat,alt …` to JSON `[[lat, lon], …]`."""
    pts = []
    for tok in str(v or "").split():
        parts = tok.split(",")
        if len(parts) >= 2:
            try:
                pts.append([float(parts[1]), float(parts[0])])
            except ValueError:
                pass
    return json.dumps(pts) if len(pts) >= 3 else None


def _rows(tables, name):
    """Rows of a dump table as dicts (empty when the table is absent)."""
    cols, rows = tables.get(name, ([], []))
    return [dict(zip(cols, r)) for r in rows]


def _contact(reponse: str) -> dict:
    """The AFI contact from connaissance 26, quoted; email, phone and site are picked out of the same text, never written."""
    email = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", reponse)
    url = re.search(r"(?:https?://|www\.)[^\s,;)]+", reponse)
    tel = re.search(r"(?:\+216\s*)?\d{2}(?:[\s.]?\d{3}){2}", reponse)
    return {"texte": reponse, "email": email.group(0) if email else None, "url": href(url.group(0).rstrip(".")) if url else None,
            "telephone": tel.group(0) if tel else None, "source": "connaissance#26"}


def apply_lots_sous_zones(conn: sqlite3.Connection, mapping: dict) -> int:
    """Sous-zone of each lot, from the cahier's own tables (« Les lots visés par les dispositions applicables dans la zone UIb
    sont : … »). A merged lot (« 9-10 ») gets a sous-zone only when all its parts share it."""
    n = 0
    for zid, entry in mapping.items():
        where = {str(num).strip(): sz for sz, nums in entry["lots"].items() for num in nums}
        for lot_id, numero in conn.execute("SELECT lot_id, numero FROM lots WHERE zone_id = ?", (str(zid),)).fetchall():
            parts = {where.get(p.strip()) for p in re.split(r"[-/,]", numero or "") if p.strip()}
            if len(parts) == 1 and None not in parts:
                conn.execute("UPDATE lots SET sous_zone = ? WHERE lot_id = ?", (parts.pop(), lot_id))
                n += 1
    return n


def import_tables(conn: sqlite3.Connection, tables, zone_rules_path: Path | None = None, demo_zones_path: Path | None = None,
                  lots_sous_zones_path: Path | None = None) -> dict[str, int]:
    """Fill the normalised tables from the parsed AFI dump. Returns the row counts."""
    secteurs = load_secteurs()
    conn.executemany("INSERT OR REPLACE INTO secteurs VALUES (?,?,?)", [(s[0], s[1], s[2]) for s in secteurs])
    counts: dict[str, int] = {}

    docs: dict[tuple[str, str], str] = {}
    for d in _rows(tables, "zone_documents"):
        docs.setdefault((str(d["zone_id"]), d["type"]), d["fichier"])
    zones = _rows(tables, "zones")
    def in_tunisia(lat, lon):
        return lat is not None and lon is not None and TUNISIA[0][0] <= lat <= TUNISIA[0][1] and TUNISIA[1][0] <= lon <= TUNISIA[1][1]

    for z in zones:
        zid, g = str(z["code_zone"]), z.get("gouv_id")
        lat, lon = _num(z.get("zone_lat")), _num(z.get("zone_long"))
        if not in_tunisia(lat, lon):
            lat = lon = None  # a wrong position is worse than none: the zone stays searchable, off the map
        prix = _num(z.get("prixunitaire"))
        conn.execute(
            "INSERT OR REPLACE INTO zones(zone_id, nom, nom_ar, gouvernorat, lat, lon, zdr, prix_m2, cahier_url, plan_url, affichee) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (zid, (z.get("zone_libelle_francais") or zid).strip(), (z.get("zone_libelle_arabe") or "").strip() or None,
             GOUVERNORATS[g - 1] if isinstance(g, int) and 1 <= g <= 24 else "", lat, lon,
             1 if z.get("zone_devReg") == 1 else 0, prix if prix else None, docs.get((zid, "cahier_charges")),
             docs.get((zid, "plan_lotissement")), 1 if z.get("zone_show") == 1 else 0),
        )
    counts["zones"] = len(zones)
    price = {r["zone_id"]: r["prix_m2"] for r in conn.execute("SELECT zone_id, prix_m2 FROM zones")}

    kml = {(str(k["ZONE_ID"]), str(k["LOT_NUM"]).strip()): p for k in _rows(tables, "lots_kml") if (p := _kml_to_polygon(k.get("LOT_COORDINATES")))}
    n = 0
    for l in _rows(tables, "lots"):
        zid, num = str(l["ZONE_ID"]), str(l.get("LOT_NUM") or "").strip()
        if zid not in price:
            continue  # a lot whose zone is not in the dump cannot be shown or priced
        conn.execute(
            "INSERT OR REPLACE INTO lots(lot_id, zone_id, numero, sous_zone, surface_m2, prix_m2, statut, secteur, polygon) VALUES (?,?,?,?,?,?,?,?,?)",
            (str(l["LOT_ID"]), zid, num, None, _num(l.get("LOT_SUP_LOTIS")), price[zid],
             "disponible" if l.get("LOT_ETAT") == LOT_LIBRE else "non disponible", classify(l.get("LOT_PROJET"), secteurs), kml.get((zid, num))),
        )
        n += 1
    counts["lots"] = n

    for c in _rows(tables, "zone_commodites"):
        t, nom = COMMODITES.get(c.get("com_id")), (c.get("zc_libelle_francais") or "").strip()
        d = _num(c.get("zc_distance"))
        if t and (nom or d is not None) and str(c["code_zone"]) in price:
            km = d / 1000 if d is not None and (c.get("zc_unite") or "").strip().lower() == "m" else d
            conn.execute("INSERT INTO commodites VALUES (?,?,?,?)", (str(c["code_zone"]), t, nom or None, km))
    for s in _rows(tables, "zone_services"):
        if s.get("nom") and str(s["code_zone"]) in price:
            conn.execute("INSERT INTO zone_services VALUES (?,?,?,?)", (str(s["code_zone"]), s.get("categorie"), s["nom"], _num(s.get("distance_km"))))

    for k in _rows(tables, "chatbot_connaissances"):
        conn.execute("INSERT OR REPLACE INTO connaissances(id, question, reponse) VALUES (?,?,?)", (k["id"], k.get("question"), k.get("reponse") or ""))
        if k["id"] == 26 and k.get("reponse"):
            conn.execute("INSERT OR REPLACE INTO config VALUES ('contact', ?)", (json.dumps(_contact(k["reponse"]), ensure_ascii=False),))
    counts["connaissances"] = len(_rows(tables, "chatbot_connaissances"))
    for s in _rows(tables, "chatbot_sources"):
        if s.get("url"):
            nom = ": ".join(x for x in (s.get("source"), s.get("titre")) if x)
            conn.execute("INSERT OR REPLACE INTO chatbot_sources(url, nom, texte) VALUES (?,?,?)", (s["url"], nom or None, s.get("contenu")))
    counts["chatbot_sources"] = len(_rows(tables, "chatbot_sources"))

    path = zone_rules_path or ROOT / "data" / "afi" / "zone_rules.json"
    if path.exists():
        checks_path = path.with_name("zone_rules_verifications.json")
        checks = json.loads(checks_path.read_text(encoding="utf-8")) if checks_path.exists() else None
        counts["zone_rules"] = import_zone_rules(conn, json.loads(path.read_text(encoding="utf-8")), checks)
        counts["regles_verifiees"] = conn.execute("SELECT COUNT(*) FROM zone_rules WHERE verifie = 1").fetchone()[0]
    lsz = lots_sous_zones_path or ROOT / "data" / "afi" / "lots_sous_zones.json"
    if lsz.exists():
        counts["lots_avec_sous_zone"] = apply_lots_sous_zones(conn, json.loads(lsz.read_text(encoding="utf-8")))
    demo = demo_zones_path or ROOT / "data" / "demo_zones.json"
    if demo.exists():
        ids = json.loads(demo.read_text(encoding="utf-8"))["zones"]
        conn.executemany("UPDATE zones SET tuiles_demo = 1 WHERE zone_id = ?", [(str(z),) for z in ids])
    fiches = ROOT / "data" / "afi" / "fiches.json"
    if fiches.exists():
        counts["fiches"] = import_fiches(conn, json.loads(fiches.read_text(encoding="utf-8")))
    conn.commit()
    return counts


def import_fiches(conn: sqlite3.Connection, fiches: list[dict]) -> int:
    """Fiches as `scripts/split_fiches.py` writes them: verbatim fields, `source: "connaissance#<id>"`, `verifie` set by a person."""
    conn.executemany(
        "INSERT OR REPLACE INTO fiches(service, variante, conditions, etapes, pieces, frais, lieu, lien, source, verifie) VALUES (?,?,?,?,?,?,?,?,?,?)",
        [(f["service"], f.get("variante", ""), f.get("conditions"), f.get("etapes"), f.get("pieces"), f.get("frais"), f.get("lieu"), f.get("lien"),
          f["source"], 1 if f.get("verifie") else 0) for f in fiches],
    )
    return len(fiches)


def import_zone_rules(conn: sqlite3.Connection, rules: list[dict], checks: dict | None = None) -> int:
    """Zone rules (the Brain's data), plus the verifications kept beside them (data/afi/zone_rules_verifications.json).

    A verification names a rule by zone, page and article and quotes the text that was read against the scan (`texte_lu`);
    it applies only while the rule still has that text, so a re-extracted rule is never ticked by an old check. It may
    carry the scan's exact wording (`texte`) when the extraction had normalised it. The Brain's file is not modified."""
    by_key = {(str(v["zone_id"]), v.get("page"), v.get("article")): v for v in (checks or {}).get("verifications", [])}
    conn.execute("DELETE FROM zone_rules")
    rows = []
    for r in rules:
        texte, ok = r["texte"], bool(r.get("verifie"))
        v = by_key.get((str(r["zone_id"]), r.get("page"), r.get("article")))
        if v and v.get("texte_lu") == r["texte"]:
            texte, ok = v.get("texte") or r["texte"], True
        rows.append((str(r["zone_id"]), r.get("pdf"), r.get("page"), r.get("page_imprimee"), r.get("sous_zone"), r.get("article"), r["statut"], texte, 1 if ok else 0))
    # rows the extraction missed (a list continued on the next page), read from the scan and added verified
    for a in (checks or {}).get("ajouts", []):
        rows.append((str(a["zone_id"]), a.get("pdf"), a.get("page"), a.get("page_imprimee"), a.get("sous_zone"), a.get("article"), a["statut"], a["texte"], 1))
    conn.executemany("INSERT INTO zone_rules(zone_id, pdf, page, page_imprimee, sous_zone, article, statut, texte, verifie) VALUES (?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def seed_dump(sql_path: str | Path, db_file: str | Path | None = None, zone_rules_path: Path | None = None, demo_zones_path: Path | None = None,
              lots_sous_zones_path: Path | None = None) -> dict[str, int]:
    sql = Path(sql_path).read_text(encoding="utf-8", errors="replace")
    tables = parse_dump(sql)
    path = Path(db_file) if db_file else db.db_path()
    if path.exists():
        path.unlink()
    conn = db.connect(path)
    db.init_schema(conn)
    counts = import_tables(conn, tables, zone_rules_path, demo_zones_path, lots_sous_zones_path)
    conn.close()
    return counts


def inspect_dump(sql_path: str | Path) -> None:
    for t, (cols, rows) in sorted(parse_dump(Path(sql_path).read_text(encoding="utf-8", errors="replace")).items()):
        print(f"{t}  ({len(rows)} rows)  {', '.join(cols)}")


def main(argv: list[str]) -> int:
    if "--fixture" in argv:
        from . import fixtures

        path = db.db_path()
        if path.exists():
            path.unlink()
        conn = db.connect(path)
        fixtures.load(conn)
        conn.close()
        print(f"fixture seeded in {path}")
        return 0
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    if "--inspect" in argv:
        inspect_dump(args[0])
        return 0
    counts = seed_dump(args[0])
    print(f"seeded {db.db_path()} at {datetime.now(timezone.utc):%H:%M}: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
