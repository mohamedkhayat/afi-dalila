"""Local SQLite database the tools read (seeded from AFI's dump, or from the fixture in tests).

The schema holds no lot holder: there is no column for `LOT_PROMOTEUR` or `LOT_INV_ID`, and `seed.py` drops them while parsing the dump,
so no tool, trace or screenshot can leak one. `LOT_PROJET` (which can hold a person's name) is never stored either:
only the secteur derived from it.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

DEFAULT_DB = "dalila.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS zones (
  zone_id TEXT PRIMARY KEY,
  nom TEXT NOT NULL,
  nom_ar TEXT,
  gouvernorat TEXT NOT NULL,
  lat REAL, lon REAL,
  zdr INTEGER NOT NULL DEFAULT 0,
  prix_m2 REAL,                  -- the zone's unit price (dump: zones.prixunitaire); NULL when the dump has none
  cahier_url TEXT,               -- path of the cahier des charges as the dump gives it (zone_documents)
  plan_url TEXT,                 -- plan de lotissement
  affichee INTEGER NOT NULL DEFAULT 1,   -- zone_show: on AFI's public map
  tuiles_demo INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS commodites (
  zone_id TEXT NOT NULL REFERENCES zones(zone_id),
  type TEXT NOT NULL,            -- port, aeroport, autoroute, gare, gaz, fibre, assainissement
  nom TEXT,
  distance_km REAL
);
CREATE TABLE IF NOT EXISTS zone_services (
  zone_id TEXT NOT NULL REFERENCES zones(zone_id),
  categorie TEXT,                -- hotel, restaurant, hospital, parking…
  nom TEXT NOT NULL,
  distance_km REAL
);
CREATE TABLE IF NOT EXISTS lots (
  lot_id TEXT PRIMARY KEY,
  zone_id TEXT NOT NULL REFERENCES zones(zone_id),
  numero TEXT,
  sous_zone TEXT,
  surface_m2 REAL,
  prix_m2 REAL,
  statut TEXT NOT NULL DEFAULT 'disponible',   -- disponible | non disponible (LOT_ETAT 1 is free; the other codes have no table yet)
  secteur TEXT,                                -- id of a curated secteur; never the raw LOT_PROJET text
  polygon TEXT                                 -- JSON [[lat, lon], ...] from lots_kml
);
CREATE INDEX IF NOT EXISTS lots_zone ON lots(zone_id);
CREATE TABLE IF NOT EXISTS secteurs (
  secteur_id TEXT PRIMARY KEY,
  label_fr TEXT NOT NULL,
  label_ar TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS zone_rules (
  zone_id TEXT NOT NULL,
  pdf TEXT, page INTEGER, page_imprimee TEXT,
  sous_zone TEXT, article TEXT,
  statut TEXT NOT NULL,          -- autorisée, sous_conditions, interdite, vocation
  texte TEXT NOT NULL,
  verifie INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS zone_rules_zone ON zone_rules(zone_id);
CREATE TABLE IF NOT EXISTS connaissances (
  id INTEGER PRIMARY KEY,
  question TEXT, reponse TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fiches (
  service TEXT NOT NULL,         -- id of a node of data/services_tree.json
  variante TEXT NOT NULL DEFAULT '',  -- '' or the value of the distinguishing fact (zdr, littoral_grand_tunis)
  conditions TEXT, etapes TEXT, pieces TEXT, frais TEXT, lieu TEXT, lien TEXT,
  source TEXT NOT NULL,          -- connaissance#<id>
  verifie INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (service, variante)
);
CREATE TABLE IF NOT EXISTS chatbot_sources (
  id INTEGER PRIMARY KEY,
  url TEXT NOT NULL UNIQUE,
  nom TEXT,
  texte TEXT,                    -- stored text: the offline fallback (SPEC « Sources »)
  lu_le TEXT,
  actif INTEGER NOT NULL DEFAULT 1,
  site INTEGER NOT NULL DEFAULT 0,  -- 1: the whole site under this address is read (polite crawl), not this page alone
  max_pages INTEGER,
  parent TEXT                     -- a page read while crawling a site source: that source's url
);
CREATE TABLE IF NOT EXISTS sources_journal (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  quand TEXT NOT NULL,
  action TEXT NOT NULL,          -- ajout, retrait, lecture, lecture_echec
  url TEXT NOT NULL,
  detail TEXT
);
CREATE TABLE IF NOT EXISTS config (
  cle TEXT PRIMARY KEY,          -- contact: JSON {nom, telephone, email, adresse, url}
  valeur TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS needs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  quand TEXT NOT NULL,
  besoin TEXT NOT NULL,
  lang TEXT
);
"""


def db_path() -> Path:
    return Path(os.environ.get("AFI_DB_PATH", DEFAULT_DB))


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    """Open the local database; `":memory:"` is allowed. Rows come back as `sqlite3.Row`."""
    conn = sqlite3.connect(str(path) if path is not None else str(db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def table_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
