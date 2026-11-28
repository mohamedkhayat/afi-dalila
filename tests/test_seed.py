"""Seed from a dump: the holder never gets in, LOT_PROJET becomes a secteur and its text is thrown away."""
import sqlite3

from dalila import db, seed

DUMP = r"""
CREATE TABLE `zones` (
  `ZONE_ID` int(11) NOT NULL,
  `ZONE_NOM` varchar(100) DEFAULT NULL,
  `GOUVERNORAT` varchar(50) DEFAULT NULL,
  `LATITUDE` double DEFAULT NULL,
  `LONGITUDE` double DEFAULT NULL,
  `ZDR` tinyint(1) DEFAULT 0,
  PRIMARY KEY (`ZONE_ID`)
) ENGINE=InnoDB;
INSERT INTO `zones` VALUES (880001,'ZI d\'essai',  'Sousse', 35.8, 10.6, 0),(880002,'ZI ZDR','Gafsa',34.4,8.8,1);
CREATE TABLE `lots` (
  `LOT_ID` int(11) NOT NULL,
  `ZONE_ID` int(11) DEFAULT NULL,
  `LOT_NUMERO` varchar(10) DEFAULT NULL,
  `LOT_SURFACE` double DEFAULT NULL,
  `LOT_PRIX_M2` double DEFAULT NULL,
  `LOT_STATUT` varchar(30) DEFAULT NULL,
  `LOT_PROJET` text,
  `LOT_PROMOTEUR` text,
  PRIMARY KEY (`LOT_ID`)
) ENGINE=InnoDB;
INSERT INTO `lots` (`LOT_ID`, `ZONE_ID`, `LOT_NUMERO`, `LOT_SURFACE`, `LOT_PRIX_M2`, `LOT_STATUT`, `LOT_PROJET`, `LOT_PROMOTEUR`) VALUES
(1, 880001, '1', 3000, 120.5, 'Disponible', NULL, NULL),
(2, 880001, '2', 2500, 118, 'Attribué', 'مشروع لتصنيع النسيج', 'SOCIETE INVENTEE SARL'),
(3, 880002, '3', 4000, 30, 'Disponible', 'Ahmed Inventé - منتوجات البحر', 'M. Inventé, le "Gérant" ; it''s fine');
CREATE TABLE `lots_kml` (`LOT_ID` int(11), `COORDINATES` text);
INSERT INTO `lots_kml` VALUES (1,'10.60,35.80,0 10.61,35.80,0 10.61,35.81,0 10.60,35.81,0');
"""


def seeded(tmp_path):
    f = tmp_path / "afi.sql"
    f.write_text(DUMP, encoding="utf-8")
    out = tmp_path / "t.db"
    counts = seed.seed_dump(f, out)
    return counts, db.connect(out)


def test_the_holder_column_is_dropped_while_parsing_every_table():
    t = seed.parse_dump(DUMP)
    cols, rows = t["lots"]
    assert not any("PROMOTEUR" in c for c in cols)
    assert "SOCIETE INVENTEE" not in repr(t) and "Gérant" not in repr(t)


def test_seed_imports_zones_lots_and_polygons(tmp_path):
    counts, c = seeded(tmp_path)
    assert counts["zones"] == 2 and counts["lots"] == 3
    z = c.execute("SELECT * FROM zones WHERE zone_id = '880002'").fetchone()
    assert (z["nom"], z["gouvernorat"], z["zdr"]) == ("ZI ZDR", "Gafsa", 1)
    assert c.execute("SELECT nom FROM zones WHERE zone_id = '880001'").fetchone()[0] == "ZI d'essai"
    lot = c.execute("SELECT * FROM lots WHERE lot_id = '1'").fetchone()
    assert (lot["surface_m2"], lot["prix_m2"], lot["statut"]) == (3000, 120.5, "disponible")
    assert lot["polygon"].startswith("[[35.8, 10.6]")  # KML lon,lat to [lat, lon]


def test_projet_becomes_a_secteur_and_its_text_is_not_kept(tmp_path):
    _, c = seeded(tmp_path)
    assert c.execute("SELECT secteur FROM lots WHERE lot_id = '2'").fetchone()[0] == "textile"
    assert c.execute("SELECT secteur FROM lots WHERE lot_id = '3'").fetchone()[0] == "mer"
    dump = "\n".join(c.iterdump())
    for leak in ("Ahmed", "Inventé", "SOCIETE", "Gérant", "مشروع"):
        assert leak not in dump


def test_26_secteurs_are_loaded(tmp_path):
    _, c = seeded(tmp_path)
    assert c.execute("SELECT COUNT(*) FROM secteurs").fetchone()[0] == len(seed.load_secteurs()) >= 25


def test_seeded_database_works_with_the_tools(tmp_path):
    from dalila import tools

    _, c = seeded(tmp_path)
    tools.set_connection(c)
    try:
        d = tools.search_lots(gouvernorat="gafsa")["data"]
        assert [l["lot_id"] for l in d["lots"]] == ["3"] and d["lots"][0]["zdr"] is True
        assert tools.voisinage("1")["data"]["lots_sans_projet_connu"] >= 0
    finally:
        tools.set_connection(None)


def test_status_mapping():
    assert [seed.norm_statut(x) for x in ("Disponible", "RÉSERVÉ", "Vente aux enchères", "Attribué", None)] == ["disponible", "réservé", "aux enchères", "attribué", "disponible"]


def test_escapes_and_quotes_in_values():
    t = seed.parse_dump("CREATE TABLE `t` (\n  `a` int,\n  `b` text\n);\nINSERT INTO `t` VALUES (1,'it''s \\'ok\\' \\n x'),(2,NULL);")
    assert t["t"][1] == [[1, "it's 'ok' \n x"], [2, None]]
