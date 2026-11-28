"""Seed from a dump with the real AFI schema (invented values): holders never get in, LOT_PROJET becomes a secteur, codes become words."""
import json

from dalila import db, seed

DUMP = r"""
CREATE TABLE `zones` (
  `code_zone` int(11) NOT NULL,
  `zone_libelle_arabe` varchar(100) DEFAULT NULL,
  `zone_libelle_francais` varchar(100) DEFAULT NULL,
  `gouv_id` int(11) DEFAULT NULL,
  `zone_devReg` tinyint(1) DEFAULT 0,
  `prixunitaire` int(11) DEFAULT 0,
  `zone_long` varchar(20) DEFAULT NULL,
  `zone_lat` varchar(20) DEFAULT NULL,
  `zone_show` tinyint(1) DEFAULT 0,
  PRIMARY KEY (`code_zone`)
) ENGINE=InnoDB;
INSERT INTO `zones` (`code_zone`, `zone_libelle_arabe`, `zone_libelle_francais`, `gouv_id`, `zone_devReg`, `prixunitaire`, `zone_long`, `zone_lat`, `zone_show`) VALUES
(880001,'منطقة','ZI d\'essai',21,0,100,'10.6','35.8',1),(880002,'منطقة 2','ZI ZDR',8,1,0,'8.8','34.4',0),(880003,'x','ZI mal placée',20,0,0,'37.1','37.1',0);
CREATE TABLE `lots` (
  `LOT_ID` int(11) NOT NULL,
  `ZONE_ID` varchar(10) DEFAULT NULL,
  `LOT_NUM` varchar(10) DEFAULT NULL,
  `LOT_SUP_LOTIS` double DEFAULT NULL,
  `LOT_ETAT` int(11) DEFAULT NULL,
  `LOT_INV_ID` int(11) DEFAULT NULL,
  `LOT_PROJET` text,
  `LOT_PROMOTEUR` text,
  PRIMARY KEY (`LOT_ID`)
) ENGINE=InnoDB;
INSERT INTO `lots` VALUES
(1, '880001', '12', 3000, 1, NULL, NULL, NULL),
(2, '880001', '13', 2500, 5, 4242, 'مشروع لتصنيع النسيج', 'HOLDER_TOKEN_A'),
(3, '880002', '7', 4000, 1, NULL, 'PROJECT_NAME_TOKEN - منتوجات البحر', 'HOLDER_TOKEN_B, le "x" ; it''s fine');
CREATE TABLE `lots_kml` (`ZONE_ID` varchar(10), `LOT_NUM` varchar(10), `LOT_COORDINATES` text);
INSERT INTO `lots_kml` VALUES ('880001','12',' 10.60,35.80,0 10.61,35.80,0 10.61,35.81,0 10.60,35.81,0');
CREATE TABLE `zone_commodites` (`id` int, `code_zone` int, `com_id` int, `zc_libelle_francais` varchar(50), `zc_distance` double, `zc_unite` varchar(5));
INSERT INTO `zone_commodites` VALUES (1,880001,2,'Sousse',8,'km'),(2,880001,4,'A1',500,'m'),(3,880001,6,'',NULL,NULL),(4,999999,2,'Nowhere',3,'km');
CREATE TABLE `zone_services` (`id` int, `code_zone` int, `categorie` varchar(30), `nom` varchar(80), `distance_km` double);
INSERT INTO `zone_services` VALUES (1,880001,'hotel','Hôtel Test',2.5),(2,999999,'hotel','Elsewhere',1);
CREATE TABLE `zone_documents` (`id` int, `zone_id` int, `type` varchar(30), `fichier` varchar(200));
INSERT INTO `zone_documents` VALUES (1,880001,'cahier_charges','carte/documents/cahier_charges/880001__cc.pdf'),(2,880001,'plan_lotissement','carte/documents/plan/880001__plan.pdf');
CREATE TABLE `chatbot_connaissances` (`id` int, `question` text, `reponse` text);
INSERT INTO `chatbot_connaissances` VALUES (26,'Comment contacter l\'AFI ?','Téléphone : 71 000 000. Email : contact@afi.test. site www.afi.test (rubrique Contact).');
CREATE TABLE `chatbot_sources` (`id` int, `source` varchar(20), `url` varchar(200), `titre` varchar(200), `contenu` text);
INSERT INTO `chatbot_sources` VALUES (1,'tia','https://tia.test/a','Guide','Un guichet unique pour investir.');
"""


def seeded(tmp_path):
    f = tmp_path / "afi.sql"
    f.write_text(DUMP, encoding="utf-8")
    out = tmp_path / "t.db"
    counts = seed.seed_dump(f, out, zone_rules_path=tmp_path / "none.json")
    return counts, db.connect(out)


def test_holder_columns_are_dropped_while_parsing():
    cols, rows = seed.parse_dump(DUMP)["lots"]
    assert not any("PROMOTEUR" in c or "INV_ID" in c for c in cols)
    assert "HOLDER_TOKEN" not in repr(rows) and "4242" not in repr(rows)


def test_zones_with_gouvernorat_zdr_price_and_cahier(tmp_path):
    counts, c = seeded(tmp_path)
    assert counts["zones"] == 3
    z = c.execute("SELECT * FROM zones WHERE zone_id = '880001'").fetchone()
    assert (z["nom"], z["nom_ar"], z["gouvernorat"], z["zdr"], z["prix_m2"], z["lat"], z["lon"], z["affichee"]) == ("ZI d'essai", "منطقة", "Sousse", 0, 100, 35.8, 10.6, 1)
    assert z["cahier_url"] == "carte/documents/cahier_charges/880001__cc.pdf"
    z2 = c.execute("SELECT * FROM zones WHERE zone_id = '880002'").fetchone()
    assert (z2["gouvernorat"], z2["zdr"], z2["prix_m2"]) == ("Gafsa", 1, None)  # 0 means no price, never 0 DT


def test_lots_take_surface_status_zone_price_and_polygon(tmp_path):
    counts, c = seeded(tmp_path)
    assert counts["lots"] == 3
    lot = c.execute("SELECT * FROM lots WHERE lot_id = '1'").fetchone()
    assert (lot["zone_id"], lot["numero"], lot["surface_m2"], lot["prix_m2"], lot["statut"]) == ("880001", "12", 3000, 100, "disponible")
    assert json.loads(lot["polygon"])[0] == [35.8, 10.6]  # KML lon,lat to [lat, lon]
    assert c.execute("SELECT statut FROM lots WHERE lot_id = '2'").fetchone()[0] == "non disponible"


def test_projet_becomes_a_secteur_and_its_text_is_not_kept(tmp_path):
    _, c = seeded(tmp_path)
    assert c.execute("SELECT secteur FROM lots WHERE lot_id = '2'").fetchone()[0] == "textile"
    assert c.execute("SELECT secteur FROM lots WHERE lot_id = '3'").fetchone()[0] == "mer"
    dump = "\n".join(c.iterdump())
    for leak in ("HOLDER_TOKEN", "PROJECT_NAME_TOKEN", "مشروع", "4242"):
        assert leak not in dump


def test_commodites_get_a_type_and_kilometres(tmp_path):
    _, c = seeded(tmp_path)
    rows = {r["type"]: (r["nom"], r["distance_km"]) for r in c.execute("SELECT * FROM commodites WHERE zone_id = '880001'")}
    assert rows == {"port": ("Sousse", 8.0), "autoroute": ("A1", 0.5)}  # the empty row is dropped
    assert c.execute("SELECT COUNT(*) FROM commodites WHERE zone_id = '999999'").fetchone()[0] == 0  # no zone, no row


def test_services_contact_and_sources(tmp_path):
    from dalila import tools

    _, c = seeded(tmp_path)
    tools.set_connection(c)
    try:
        z = tools.get_zone("880001")["data"]
        assert z["services"] == [{"categorie": "hotel", "nom": "Hôtel Test", "distance_km": 2.5}]
        contact = tools.contact_afi()["data"]["contact"]
        assert contact["email"] == "contact@afi.test" and contact["url"] == "https://www.afi.test" and contact["source"] == "connaissance#26"
        assert "71 000 000" in contact["texte"]
        assert c.execute("SELECT nom, texte FROM chatbot_sources").fetchone()[:] == ("tia: Guide", "Un guichet unique pour investir.")
    finally:
        tools.set_connection(None)


def test_seeded_database_works_with_the_tools(tmp_path):
    from dalila import tools

    _, c = seeded(tmp_path)
    tools.set_connection(c)
    try:
        d = tools.search_lots(gouvernorat="gafsa")["data"]
        assert [l["lot_id"] for l in d["lots"]] == ["3"] and d["lots"][0]["zdr"] is True and d["lots"][0]["prix_m2"] is None
        d = tools.search_lots(gouvernorat="sousse")["data"]
        assert d["lots"][0]["prix_total"] == 300000
    finally:
        tools.set_connection(None)


def test_26_secteurs_are_loaded(tmp_path):
    _, c = seeded(tmp_path)
    assert c.execute("SELECT COUNT(*) FROM secteurs").fetchone()[0] == len(seed.load_secteurs()) >= 25


def test_escapes_and_quotes_in_values():
    t = seed.parse_dump("CREATE TABLE `t` (\n  `a` int,\n  `b` text\n);\nINSERT INTO `t` VALUES (1,'it''s \\'ok\\' \\n x'),(2,NULL);")
    assert t["t"][1] == [[1, "it's 'ok' \n x"], [2, None]]


def test_demo_zones_are_flagged_for_offline_tiles(tmp_path):
    f = tmp_path / "afi.sql"
    f.write_text(DUMP, encoding="utf-8")
    demo = tmp_path / "demo.json"
    demo.write_text('{"zones": ["880002"]}', encoding="utf-8")
    seed.seed_dump(f, tmp_path / "t.db", zone_rules_path=tmp_path / "none.json", demo_zones_path=demo)
    c = db.connect(tmp_path / "t.db")
    assert [r[0] for r in c.execute("SELECT zone_id FROM zones WHERE tuiles_demo = 1")] == ["880002"]


def test_lots_take_their_sous_zone_from_the_cahiers_table(tmp_path):
    f = tmp_path / "afi.sql"
    f.write_text(DUMP.replace("(3, '880002', '7'", "(3, '880001', '12-13'"), encoding="utf-8")
    sz = tmp_path / "sz.json"
    sz.write_text('{"880001": {"lots": {"UIb": ["12"], "UIa": ["13"]}, "source": "cahier p.24"}}', encoding="utf-8")
    seed.seed_dump(f, tmp_path / "t.db", zone_rules_path=tmp_path / "none.json", lots_sous_zones_path=sz)
    c = db.connect(tmp_path / "t.db")
    got = {r[0]: r[1] for r in c.execute("SELECT numero, sous_zone FROM lots")}
    assert got == {"12": "UIb", "13": "UIa", "12-13": None}  # a merged lot gets a sous-zone only when all its parts share it


def test_coordinates_outside_tunisia_are_dropped(tmp_path):
    _, c = seeded(tmp_path)
    assert tuple(c.execute("SELECT lat, lon FROM zones WHERE zone_id = '880003'").fetchone()) == (None, None)


def test_rule_verifications_tick_and_correct_rules_without_touching_the_brains_file(tmp_path):
    conn = db.connect(":memory:")
    db.init_schema(conn)
    rules = [{"zone_id": "880001", "page": 10, "article": "Article 7", "statut": "interdite", "texte": "une gêne", "verifie": False},
             {"zone_id": "880001", "page": 17, "article": "Article 2", "statut": "vocation", "texte": "table", "verifie": False}]
    checks = {"verifications": [{"zone_id": "880001", "page": 10, "article": "Article 7", "texte_lu": "une gêne", "texte": "un gène", "par": "x"}]}
    seed.import_zone_rules(conn, rules, checks)
    got = [tuple(r) for r in conn.execute("SELECT page, texte, verifie FROM zone_rules ORDER BY page")]
    assert got == [(10, "un gène", 1), (17, "table", 0)]
    assert rules[0]["texte"] == "une gêne"  # the Brain's data is not modified


def test_a_verification_for_a_rule_that_changed_since_is_not_applied(tmp_path):
    conn = db.connect(":memory:")
    db.init_schema(conn)
    rules = [{"zone_id": "880001", "page": 10, "article": "Article 7", "statut": "interdite", "texte": "re-extracted text", "verifie": False}]
    checks = {"verifications": [{"zone_id": "880001", "page": 10, "article": "Article 7", "texte_lu": "une gêne", "par": "x"}]}
    seed.import_zone_rules(conn, rules, checks)
    assert conn.execute("SELECT verifie FROM zone_rules").fetchone()[0] == 0


def test_a_rule_the_extraction_missed_can_be_added_verified_beside_the_brains_file():
    conn = db.connect(":memory:")
    db.init_schema(conn)
    rules = [{"zone_id": "880001", "page": 27, "sous_zone": "UIb", "article": "Article 2", "statut": "sous_conditions", "texte": "catégories", "verifie": False}]
    checks = {"ajouts": [{"zone_id": "880001", "pdf": "x.pdf", "page": 27, "page_imprimee": "26", "sous_zone": "UIb", "article": "Article 1",
                          "statut": "interdite", "texte": "les centrales à béton, tannerie et huileries.", "par": "x"}]}
    assert seed.import_zone_rules(conn, rules, checks) == 2
    got = conn.execute("SELECT statut, texte, verifie FROM zone_rules WHERE article = 'Article 1'").fetchone()
    assert tuple(got) == ("interdite", "les centrales à béton, tannerie et huileries.", 1)
