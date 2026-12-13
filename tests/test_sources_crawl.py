"""A source can be a whole site, read politely: robots.txt obeyed (and its Crawl-delay), the sitemap first, the same host and
section only, a page budget, a pause between requests. Each page becomes its own passage, so Dalila cites the exact page."""
from dalila import sources
from dalila.sources.crawl import crawl

SITE = {
    "https://ex.tn/robots.txt": "User-agent: *\nDisallow: /prive/\nCrawl-delay: 2\nSitemap: https://ex.tn/sitemap.xml",
    "https://ex.tn/sitemap.xml": "<urlset><url><loc>https://ex.tn/aides/zdr</loc></url><url><loc>https://autre.tn/x</loc></url></urlset>",
    "https://ex.tn/aides/": '<title>Aides</title><a href="/aides/export">Export</a><a href="/prive/secret">x</a><a href="https://autre.tn/">dehors</a>'
                           '<a href="/contact">hors section</a><a href="logo.png">img</a><p>Les aides à l\'investissement industriel.</p>',
    "https://ex.tn/aides/zdr": "<title>ZDR</title><p>Les zones de développement régional ouvrent droit à une prime.</p>",
    "https://ex.tn/aides/export": "<title>Export</title><p>Les entreprises exportatrices bénéficient d'avantages.</p>",
    "https://ex.tn/prive/secret": "<p>jamais lu</p>",
}


def fake(url):
    if url not in SITE:
        raise OSError("HTTP 404")
    return SITE[url]


def test_crawl_is_polite_and_stays_in_scope():
    pauses = []
    pages = crawl("https://ex.tn/aides/", fake, max_pages=10, sleep=pauses.append)
    urls = [p["url"] for p in pages]
    assert urls[0] == "https://ex.tn/aides/" and set(urls) == {"https://ex.tn/aides/", "https://ex.tn/aides/zdr", "https://ex.tn/aides/export"}
    assert pauses == [2.0] * (len(urls) - 1)  # robots.txt's Crawl-delay between every request


def test_page_budget():
    assert len(crawl("https://ex.tn/aides/", fake, max_pages=2, sleep=lambda s: None)) == 2


def test_a_site_source_becomes_one_source_per_page(conn):
    sources.add_source(conn, "https://ex.tn/aides/", "Ministère", site=True, max_pages=10)
    assert sources.refresh(conn, fetch=fake, sleep=lambda s: None, only_url="https://ex.tn/aides/") == {"https://ex.tn/aides/": "ok"}
    listed = next(s for s in sources.list_sources(conn) if s["url"] == "https://ex.tn/aides/")
    assert listed["site"] and listed["pages"] == 2
    hits = sources.search(conn, "zones de développement régional prime")
    assert hits and hits[0]["url"] == "https://ex.tn/aides/zdr"
    sources.remove_source(conn, "https://ex.tn/aides/")
    assert not [h for h in sources.search(conn, "zones de développement régional prime") if "ex.tn" in h["url"]]


def test_nat64_addresses_are_judged_by_the_ipv4_they_carry():
    from dalila.sources import _public
    assert _public("64:ff9b::29e1:10be")        # 41.225.16.190, public: an IPv6-only network reaching a Tunisian site
    assert not _public("64:ff9b::a00:1")        # 10.0.0.1 behind NAT64: still internal, still refused
    assert not _public("::1")


def test_a_long_reread_never_blocks_adding_a_source(tmp_path):
    """Each source is committed as soon as it is read: another connection can write while the re-read goes on."""
    import sqlite3
    from dalila import db, sources
    path = tmp_path / "d.db"
    c1 = sqlite3.connect(path, timeout=0.2); c1.row_factory = sqlite3.Row
    db.init_schema(c1)
    sources.ensure_columns(c1)
    for u in ("https://a.tn/1", "https://a.tn/2"):
        c1.execute("INSERT INTO chatbot_sources(url, nom, actif) VALUES (?, 'x', 1)", (u,))
    c1.commit()
    c2 = sqlite3.connect(path, timeout=0.2)
    wrote = []

    def fetch(url):
        if url.endswith("/2"):  # while the second page is being fetched, someone adds a source
            c2.execute("INSERT INTO chatbot_sources(url, nom, actif) VALUES ('https://b.tn/', 'y', 1)"); c2.commit(); wrote.append(1)
        return "<html><body><p>Texte de la source partenaire, assez long pour être gardé.</p></body></html>"

    assert set(sources.refresh(c1, fetch).values()) == {"ok"}
    assert wrote == [1]


def test_page_text_leaves_out_the_site_menu():
    from dalila.sources import clean
    html = ("<html><body><header><nav><a>Qui sommes-nous</a><a>Nos missions</a></nav></header>"
            "<main><h1>Financement</h1><p>Les lignes de crédit accompagnent les nouveaux promoteurs.</p></main>"
            "<footer>Tous droits réservés</footer></body></html>")
    t = clean(html)
    assert "lignes de crédit" in t and "Qui sommes-nous" not in t and "droits réservés" not in t
    assert "Accueil" in clean("<html><body><header><p>Accueil du portail</p></header></body></html>")  # nothing else: kept


def test_a_crawl_never_takes_over_a_page_added_on_its_own(tmp_path):
    import sqlite3
    from dalila import db, sources
    c = sqlite3.connect(tmp_path / "d.db"); c.row_factory = sqlite3.Row
    db.init_schema(c); sources.ensure_columns(c)
    c.execute("INSERT INTO chatbot_sources(url, nom, actif) VALUES ('https://a.tn/g/page', 'page seule', 1)")
    c.execute("INSERT INTO chatbot_sources(url, nom, actif, site, max_pages) VALUES ('https://a.tn/g/', 'site', 1, 1, 5)")
    c.commit()
    body = "<html><body><main><p>Un texte de partenaire assez long pour être gardé.</p><a href='/g/page'>x</a><a href='/g/autre'>y</a></main></body></html>"
    sources.refresh(c, lambda u: body if "/g/" in u else (_ for _ in ()).throw(OSError()), sleep=lambda s: None)
    rows = {r["url"]: r["parent"] for r in c.execute("SELECT url, parent FROM chatbot_sources")}
    assert rows["https://a.tn/g/page"] is None and rows["https://a.tn/g/autre"] == "https://a.tn/g/"
    sources.remove_source(c, "https://a.tn/g/")
    assert c.execute("SELECT actif FROM chatbot_sources WHERE url = 'https://a.tn/g/page'").fetchone()[0] == 1
