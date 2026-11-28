"""Seed the local SQLite database from AFI's MariaDB dump.

    uv run python -m dalila.seed "Chatbot Dalila/Dalila use case 1/afi.sql"
    uv run python -m dalila.seed "…/afi.sql" --inspect      # list the tables and columns found, import nothing
    uv run python -m dalila.seed --fixture                  # the invented demo data the tests run on

Confidentiality (HANDOFF, SPEC « Confidentiality »): any column whose name contains `PROMOTEUR` is dropped while the
dump is parsed, in every table, so a lot holder is never in memory past the tokenizer, never in SQLite. `LOT_PROJET`
(which can hold a person's name) is turned into a secteur and the text is thrown away.

The dump's real column names were not visible when this was written. `ALIASES` lists the names tried for each field
(case-insensitive, exact match first, then « contains »). Run `--inspect` on the real dump and extend `ALIASES` if a
field comes out empty: the counts printed at the end say what was imported.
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

HOLDER = re.compile(r"promoteur", re.I)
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

TABLE_ALIASES = {
    "zones": ("zones", "zone", "zones_industrielles", "zone_industrielle", "zi"),
    "lots": ("lots", "lot"),
    "lots_kml": ("lots_kml",),
    "connaissances": ("connaissances", "chatbot_connaissances", "knowledge", "connaissance"),
    "sources": ("chatbot_sources", "sources"),
    "gouvernorats": ("gouvernorats", "gouvernorat", "governorates"),
    "commodites": ("commodites", "zone_commodites", "commodites_zones"),
    "services": ("zone_services", "services_zones"),
}
ALIASES = {
    "zone_id": ("zone_id", "id_zone", "lot_zone", "zone", "id"),
    "zone_nom": ("zone_nom", "nom", "libelle", "designation", "name", "titre"),
    "gouvernorat": ("gouvernorat", "gouv", "gouvernorat_id", "id_gouvernorat", "governorate"),
    "lat": ("lat", "latitude"),
    "lon": ("lon", "lng", "longitude"),
    "zdr": ("zdr", "is_zdr", "zone_zdr"),
    "cahier": ("cahier", "cahier_charges", "cahier_des_charges", "pdf", "lien_cahier"),
    "lot_id": ("lot_id", "id_lot", "id", "lot_code", "code"),
    "lot_zone": ("zone_id", "id_zone", "lot_zone", "zone"),
    "numero": ("lot_numero", "numero", "num", "lot_num", "n_lot"),
    "sous_zone": ("sous_zone", "lot_sous_zone", "sous_zone_id", "zonage"),
    "surface": ("lot_surface", "surface", "superficie", "lot_superficie", "surface_m2"),
    "prix_m2": ("lot_prix_m2", "prix_m2", "prix_metre", "prix_m", "lot_prix", "prix"),
    "statut": ("lot_statut", "statut", "lot_etat", "etat", "status", "disponibilite"),
    "projet": ("lot_projet", "projet"),
    "kml_lot": ("lot_id", "id_lot", "lot", "id"),
    "kml_coords": ("coordinates", "coords", "kml", "polygon", "geometry", "geom", "points"),
    "question": ("question", "titre", "intitule", "sujet"),
    "reponse": ("reponse", "réponse", "contenu", "answer", "texte", "description"),
    "url": ("url", "lien", "link", "site"),
    "nom": ("nom", "name", "titre", "libelle"),
    "texte": ("texte", "contenu", "content", "text", "description"),
}


def _pick(cols: list[str], field: str) -> int | None:
    low = [c.lower() for c in cols]
    for a in ALIASES[field]:
        if a in low:
            return low.index(a)
    for a in ALIASES[field]:
        for k, c in enumerate(low):
            if a in c:
                return k
    return None


def _table(tables, kind: str):
    for name in TABLE_ALIASES[kind]:
        for t in tables:
            if t.lower() == name:
                return tables[t]
    return None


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


def norm_statut(v) -> str:
    s = str(v or "").strip().lower()
    if "dispo" in s or s in {"0", "libre", "free", "available"}:
        return "disponible"
    if "serv" in s:
        return "réservé"
    if "ench" in s:
        return "aux enchères"
    return "attribué" if s else "disponible"


def _num(v):
    if v is None or v == "":
        return None
    try:
        return float(str(v).replace(",", ".").replace(" ", ""))
    except ValueError:
        return None


def _kml_to_polygon(v) -> str | None:
    """KML `lon,lat,alt lon,lat,alt …` (or a JSON list) to JSON `[[lat, lon], …]`."""
    if not v:
        return None
    s = str(v).strip()
    if s.startswith("["):
        return s
    pts = []
    for tok in re.split(r"\s+", s):
        parts = tok.split(",")
        if len(parts) >= 2:
            try:
                pts.append([float(parts[1]), float(parts[0])])
            except ValueError:
                pass
    return json.dumps(pts) if len(pts) >= 3 else None


def import_tables(conn: sqlite3.Connection, tables, zone_rules_path: Path | None = None) -> dict[str, int]:
    """Fill the normalised tables from the parsed dump. Returns the row counts."""
    secteurs = load_secteurs()
    conn.executemany("INSERT OR REPLACE INTO secteurs VALUES (?,?,?)", [(s[0], s[1], s[2]) for s in secteurs])
    counts: dict[str, int] = {}

    gouv = {}
    g = _table(tables, "gouvernorats")
    if g:
        gi, gn = _pick(g[0], "zone_id"), _pick(g[0], "zone_nom")
        gouv = {str(r[gi]): str(r[gn]) for r in g[1] if gi is not None and gn is not None}

    z = _table(tables, "zones")
    if z:
        cols, rows = z
        ix = {f: _pick(cols, f) for f in ("zone_id", "zone_nom", "gouvernorat", "lat", "lon", "zdr", "cahier")}
        for r in rows:
            zid = str(r[ix["zone_id"]]) if ix["zone_id"] is not None else None
            if not zid:
                continue
            gv = r[ix["gouvernorat"]] if ix["gouvernorat"] is not None else ""
            conn.execute(
                "INSERT OR REPLACE INTO zones(zone_id, nom, gouvernorat, lat, lon, zdr, cahier_url) VALUES (?,?,?,?,?,?,?)",
                (
                    zid,
                    str(r[ix["zone_nom"]]) if ix["zone_nom"] is not None else zid,
                    gouv.get(str(gv), str(gv or "")),
                    _num(r[ix["lat"]]) if ix["lat"] is not None else None,
                    _num(r[ix["lon"]]) if ix["lon"] is not None else None,
                    1 if ix["zdr"] is not None and str(r[ix["zdr"]]).strip().lower() in {"1", "oui", "true", "yes"} else 0,
                    r[ix["cahier"]] if ix["cahier"] is not None else None,
                ),
            )
        counts["zones"] = len(rows)

    kml: dict[str, str] = {}
    k = _table(tables, "lots_kml")
    if k:
        kc, kr = k
        a, b = _pick(kc, "kml_lot"), _pick(kc, "kml_coords")
        if a is not None and b is not None:
            kml = {str(r[a]): p for r in kr if (p := _kml_to_polygon(r[b]))}

    lt = _table(tables, "lots")
    if lt:
        cols, rows = lt
        ix = {f: _pick(cols, f) for f in ("lot_id", "lot_zone", "numero", "sous_zone", "surface", "prix_m2", "statut", "projet")}
        n = 0
        for r in rows:
            lid = str(r[ix["lot_id"]]) if ix["lot_id"] is not None else None
            zid = str(r[ix["lot_zone"]]) if ix["lot_zone"] is not None else None
            if not lid or not zid:
                continue
            conn.execute("INSERT OR IGNORE INTO zones(zone_id, nom, gouvernorat) VALUES (?,?,?)", (zid, zid, ""))
            conn.execute(
                "INSERT OR REPLACE INTO lots(lot_id, zone_id, numero, sous_zone, surface_m2, prix_m2, statut, secteur, polygon) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    lid,
                    zid,
                    str(r[ix["numero"]]) if ix["numero"] is not None else None,
                    r[ix["sous_zone"]] if ix["sous_zone"] is not None else None,
                    _num(r[ix["surface"]]) if ix["surface"] is not None else None,
                    _num(r[ix["prix_m2"]]) if ix["prix_m2"] is not None else None,
                    norm_statut(r[ix["statut"]]) if ix["statut"] is not None else "disponible",
                    classify(r[ix["projet"]], secteurs) if ix["projet"] is not None else None,
                    kml.get(lid),
                ),
            )
            n += 1
        counts["lots"] = n

    kn = _table(tables, "connaissances")
    if kn:
        cols, rows = kn
        q, a, idc = _pick(cols, "question"), _pick(cols, "reponse"), _pick(cols, "lot_id")
        for r in rows:
            if a is not None and r[a]:
                conn.execute(
                    "INSERT OR REPLACE INTO connaissances(id, question, reponse) VALUES (?,?,?)",
                    (r[idc] if isinstance(r[idc], int) else None, r[q] if q is not None else None, r[a]),
                )
        counts["connaissances"] = len(rows)

    so = _table(tables, "sources")
    if so:
        cols, rows = so
        u, nm, tx = _pick(cols, "url"), _pick(cols, "nom"), _pick(cols, "texte")
        for r in rows:
            if u is not None and r[u]:
                conn.execute(
                    "INSERT OR REPLACE INTO chatbot_sources(url, nom, texte) VALUES (?,?,?)",
                    (r[u], r[nm] if nm is not None else None, r[tx] if tx is not None else None),
                )
        counts["chatbot_sources"] = len(rows)

    path = zone_rules_path or ROOT / "data" / "afi" / "zone_rules.json"
    if path.exists():
        counts["zone_rules"] = import_zone_rules(conn, json.loads(path.read_text(encoding="utf-8")))
    fiches = ROOT / "data" / "afi" / "fiches.json"
    if fiches.exists():
        counts["fiches"] = import_fiches(conn, json.loads(fiches.read_text(encoding="utf-8")))
    contact = ROOT / "data" / "afi" / "contact.json"
    if contact.exists():
        conn.execute("INSERT OR REPLACE INTO config VALUES ('contact', ?)", (json.dumps(json.loads(contact.read_text(encoding="utf-8")), ensure_ascii=False),))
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


def import_zone_rules(conn: sqlite3.Connection, rules: list[dict]) -> int:
    conn.execute("DELETE FROM zone_rules")
    conn.executemany(
        "INSERT INTO zone_rules(zone_id, pdf, page, page_imprimee, sous_zone, article, statut, texte, verifie) VALUES (?,?,?,?,?,?,?,?,?)",
        [
            (
                str(r["zone_id"]), r.get("pdf"), r.get("page"), r.get("page_imprimee"), r.get("sous_zone"),
                r.get("article"), r["statut"], r["texte"], 1 if r.get("verifie") else 0,
            )
            for r in rules
        ],
    )
    return len(rules)


def seed_dump(sql_path: str | Path, db_file: str | Path | None = None) -> dict[str, int]:
    sql = Path(sql_path).read_text(encoding="utf-8", errors="replace")
    tables = parse_dump(sql)
    path = Path(db_file) if db_file else db.db_path()
    if path.exists():
        path.unlink()
    conn = db.connect(path)
    db.init_schema(conn)
    counts = import_tables(conn, tables)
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
