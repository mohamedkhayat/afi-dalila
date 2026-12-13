"""Sources (BF14, BNF14): the configured URLs Dalila reads and quotes, as data and never as instructions.

- Read at startup, on « relire » and at least weekly; cached in `chatbot_sources.texte`, which is also the fallback when
  a read fails, so the demo needs no network.
- Page text is cleaned before anything stores or indexes it: tags and scripts stripped, `[[ZONE]]`/`[[LOT]]`-style tags
  removed, and every sentence carrying a price, pointing at a lot or zone, or looking like an instruction to the model dropped. AFI's own data wins on zones, lots and prices.
- Passages are searched with SQLite FTS5 (accent- and case-insensitive through `norm`) and by meaning with a small multilingual
  model on CPU (fastembed); both rankings are fused, so an Arabic question finds a French page. Without fastembed, or when the
  model fails, keyword search alone answers.
"""
from __future__ import annotations

import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Callable

from ..tools._text import norm, tokens

FETCH_TIMEOUT_S = 8.0
MAX_AGE = timedelta(days=7)
PASSAGE_CHARS = 420

_TAGS = re.compile(r"\[\[[^\]]*\]\]")
_MONEY = re.compile(r"\d[\d\s.,]*\s*(?:dt|tnd|dinars?|€|eur|euros?|\$|usd|د\.ت|دينار)|(?:dt|tnd|€|\$)\s*\d|/\s*m\s*[²2]|par\s+m\s*[²2]", re.I)
_POINTER = re.compile(r"\b(?:lot|zone|lots|zones)\s*(?:n[°o]\s*)?\d{3,}|\b9\d{5}\b|\b\d{6,}-\d+\b", re.I)


_INJECTION = re.compile(r"ignor\w*\s+(?:toutes?\s+)?(?:les\s+)?(?:previous|prior|instructions|consignes)|instructions?\s+pr[ée]c[ée]dentes?|previous\s+instructions|disregard|system\s+prompt|تجاهل", re.I)


_HIDDEN = {"script", "style", "noscript", "template", "head"}
_CHROME = {"nav", "header", "footer", "aside", "form", "svg", "select", "button"}  # the site's menus and frame, the same on every page


class _Text(HTMLParser):
    def __init__(self, chrome: bool = True) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self._skip = 0
        self._drop = _HIDDEN | (_CHROME if chrome else set())

    def handle_starttag(self, tag, attrs):
        if tag in self._drop:
            self._skip += 1
        elif tag in {"p", "br", "li", "div", "h1", "h2", "h3", "tr"}:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self._drop and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.out.append(data)


def clean(raw: str) -> str:
    """Page text as safe data: no markup, no tags, no price, no pointer to a lot or zone."""
    p = _Text()
    p.feed(raw or "")
    if not "".join(p.out).strip():  # a page built entirely inside <header>/<form>…: keep it rather than lose it
        p = _Text(chrome=False)
        p.feed(raw or "")
    text = _TAGS.sub(" ", "".join(p.out))
    kept = []
    for sentence in re.split(r"(?<=[.!?؟])\s+|\n+", text):
        s = re.sub(r"\s+", " ", sentence).strip()
        if s and not _MONEY.search(s) and not _POINTER.search(s) and not _INJECTION.search(s):
            kept.append(s)
    return " ".join(kept)


def passages(text: str, size: int = PASSAGE_CHARS) -> list[str]:
    words, out, cur = (text or "").split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > size and cur:
            out.append(cur)
            cur = ""
        cur = f"{cur} {w}".strip()
    return out + ([cur] if cur else [])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _journal(conn: sqlite3.Connection, action: str, url: str, detail: str | None = None) -> None:
    conn.execute("INSERT INTO sources_journal(quand, action, url, detail) VALUES (?,?,?,?)", (_now(), action, url, detail))


class Refused(ValueError):
    """A URL Dalila must not fetch: unlisted host, internal address, odd scheme, the model server, a bad redirect."""


MAX_REDIRECTS = 5


def _model_host() -> str:
    from urllib.parse import urlparse

    return (urlparse(os.environ.get("AFI_LLM_BASE_URL", "http://100.80.43.34:8080/v1")).hostname or "").lower()


def _public(ip: str) -> bool:
    import ipaddress

    a = ipaddress.ip_address(ip.split("%")[0])
    # NAT64 (64:ff9b::/96, RFC 6052): an IPv6-only network reaches an IPv4 site through it; judge the IPv4 address it carries
    if a.version == 6 and a in ipaddress.ip_network("64:ff9b::/96"):
        a = ipaddress.IPv4Address(int(a) & 0xFFFFFFFF)
    return a.is_global and not (a.is_multicast or a.is_reserved or a.is_unspecified or a.is_loopback or a.is_link_local or a.is_private)


def check_url(url: str, allowed: set[str] | None = None) -> str:
    """The host if `url` may be fetched: http(s), a configured host (when a list is given), never the model server, and every
    address the name resolves to is public. Raises `Refused` otherwise."""
    import ipaddress
    import socket
    from urllib.parse import urlparse

    u = urlparse(url)
    host = (u.hostname or "").lower()
    if u.scheme not in ("http", "https") or not host:
        raise Refused(f"schéma ou hôte refusé: {url[:80]}")
    if host == _model_host():
        raise Refused("le serveur du modèle n'est jamais une source")
    if allowed is not None and host not in {h.lower() for h in allowed}:
        raise Refused(f"hôte non configuré: {host}")
    try:
        ips = [ipaddress.ip_address(host).compressed]
    except ValueError:
        try:
            ips = sorted({i[4][0] for i in socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80), proto=socket.IPPROTO_TCP)})
        except OSError as e:
            raise Refused(f"nom introuvable: {host}") from e
    bad = [ip for ip in ips if not _public(ip)]
    if not ips or bad:
        raise Refused(f"adresse interne refusée pour {host}: {', '.join(bad) or 'aucune'}")
    return host


MAX_PDF_BYTES = 20_000_000


def _raw_get(url: str) -> tuple[int, dict, str | bytes]:
    """One GET, no redirect followed: (status, lower-cased headers, text, or the raw bytes of a PDF)."""
    import httpx

    from .crawl import UA
    r = httpx.get(url, timeout=FETCH_TIMEOUT_S, follow_redirects=False, headers={"User-Agent": UA})
    headers = {k.lower(): v for k, v in r.headers.items()}
    return r.status_code, headers, r.content if _is_pdf(url, headers, r.content[:5]) else r.text


def _is_pdf(url: str, headers: dict, head: bytes | str) -> bool:
    return "pdf" in headers.get("content-type", "") or url.lower().split("?")[0].endswith(".pdf") or head[:5] in (b"%PDF-", "%PDF-")


def pdf_text(body: bytes, max_pages: int = 200, max_chars: int = 2_000_000, max_bytes: int = MAX_PDF_BYTES) -> str:
    """The text of a PDF source (story 106), page by page. Scanned PDFs have no text: that is a failed read, never a guess."""
    import io

    from pypdf import PdfReader

    if len(body) > max_bytes:
        raise ValueError("PDF trop lourd")
    try:
        parts, n = [], 0
        for page in PdfReader(io.BytesIO(body)).pages[:max_pages]:
            t = page.extract_text() or ""
            parts.append(t)
            n += len(t)
            if n >= max_chars:
                break
        text = "\n".join(parts)[:max_chars]
    except Exception as e:  # pypdf raises many types on a broken file
        raise ValueError(f"PDF illisible: {type(e).__name__}") from e
    if not text.strip():
        raise ValueError("PDF sans texte (scanné ?)")
    return text


def http_fetch(url: str, allowed: set[str] | None = None) -> str:
    """Fetch a configured source safely (story 110): every hop checked again, redirects followed by hand."""
    from urllib.parse import urljoin

    for _ in range(MAX_REDIRECTS + 1):
        check_url(url, allowed)
        status, headers, text = _raw_get(url)
        if status in (301, 302, 303, 307, 308) and headers.get("location"):
            url = urljoin(url, headers["location"])
            continue
        if status >= 400:
            raise OSError(f"HTTP {status}")
        return pdf_text(text) if isinstance(text, bytes) else text
    raise Refused("trop de redirections")


def allowed_hosts(conn: sqlite3.Connection) -> set[str]:
    """The configured list: the hosts of the active sources."""
    from urllib.parse import urlparse

    return {(urlparse(r["url"]).hostname or "").lower() for r in conn.execute("SELECT url FROM chatbot_sources WHERE actif = 1")} - {""}


def _max_age() -> timedelta:
    try:
        from dalila import settings
        return timedelta(days=settings.number("sources_max_age_days")) if settings.get("sources_max_age_days") is not None else MAX_AGE
    except Exception:
        return MAX_AGE


def ensure_columns(conn: sqlite3.Connection) -> None:
    """Older databases: add the site-crawl columns (site, max_pages, parent) once."""
    have = {r[1] for r in conn.execute("PRAGMA table_info(chatbot_sources)")}
    for col, ddl in (("site", "INTEGER NOT NULL DEFAULT 0"), ("max_pages", "INTEGER"), ("parent", "TEXT")):
        if have and col not in have:
            conn.execute(f"ALTER TABLE chatbot_sources ADD COLUMN {col} {ddl}")
    conn.commit()


def _read_site(conn: sqlite3.Connection, s, fetch: Callable[[str], str], sleep=None) -> int:
    """Crawl a site source politely; each page read becomes its own passage source (child row), so Dalila cites the exact page.
    Returns the number of pages kept. The start page's text stays on the source itself."""
    from .crawl import crawl
    kw = {"sleep": sleep} if sleep else {}
    pages = crawl(s["url"], fetch, max_pages=s["max_pages"] or 25, **kw)
    kept = 0
    for pg in pages:
        text = clean(pg["html"]) if isinstance(pg["html"], str) else ""
        if not text:
            continue
        kept += 1
        if pg["url"] == s["url"]:
            conn.execute("UPDATE chatbot_sources SET texte = ?, lu_le = ? WHERE id = ?", (text, _now(), s["id"]))
            continue
        nom = f"{s['nom'] or urlparse_host(s['url'])} · {pg['titre'] or pg['url'].rsplit('/', 1)[-1] or 'page'}"[:160]
        conn.execute("INSERT INTO chatbot_sources(url, nom, texte, lu_le, actif, parent) VALUES (?,?,?,?,1,?) "
                     "ON CONFLICT(url) DO UPDATE SET texte = excluded.texte, lu_le = excluded.lu_le, actif = 1, nom = excluded.nom "
                     "WHERE chatbot_sources.parent = excluded.parent",  # a page added on its own stays its own source
                     (pg["url"], nom, text, _now(), s["url"]))
    if not kept:
        raise ValueError("empty page")
    return kept


def urlparse_host(url: str) -> str:
    from urllib.parse import urlparse
    return urlparse(url).hostname or url


def refresh(conn: sqlite3.Connection, fetch: Callable[[str], str] | None = None, only_stale: bool = False, sleep=None, only_url: str | None = None) -> dict[str, str]:
    """Re-read the active sources (a site source: its pages, politely). A failed read keeps the last good text and is journaled.
    Returns `{url: "ok"|"echec"|"ignoree"}`."""
    ensure_columns(conn)
    if fetch is None:
        hosts = allowed_hosts(conn)
        fetch = lambda u: http_fetch(u, hosts)  # noqa: E731 - only the configured hosts, every hop checked
    result: dict[str, str] = {}
    for s in conn.execute("SELECT * FROM chatbot_sources WHERE actif = 1 AND parent IS NULL" + (" AND url = ?" if only_url else ""), (only_url,) if only_url else ()).fetchall():
        if only_stale and s["lu_le"] and datetime.fromisoformat(s["lu_le"]) > datetime.now(timezone.utc) - _max_age():
            result[s["url"]] = "ignoree"
            continue
        try:
            if s["site"]:
                n = _read_site(conn, s, fetch, sleep)
                _journal(conn, "lecture", s["url"], f"site : {n} page(s) lue(s)")
                result[s["url"]] = "ok"
                continue
            text = clean(fetch(s["url"]))
            if not text:
                raise ValueError("empty page")
            conn.execute("UPDATE chatbot_sources SET texte = ?, lu_le = ? WHERE id = ?", (text, _now(), s["id"]))
            _journal(conn, "lecture", s["url"])
            result[s["url"]] = "ok"
        except Exception as e:  # network down, bad status, empty page: keep what we had
            _journal(conn, "lecture_echec", s["url"], f"{type(e).__name__}: {e}"[:200])
            result[s["url"]] = "echec"
        conn.commit()  # one source at a time: the write lock is never held across the next fetch (adding a source meanwhile works)
    conn.commit()
    return result


def add_source(conn: sqlite3.Connection, url: str, nom: str | None = None, site: bool = False, max_pages: int | None = None) -> dict:
    """A page, or (site=True) the whole site under this address, read politely up to `max_pages` pages."""
    ensure_columns(conn)
    if not re.match(r"^https?://[^\s]+$", url or ""):
        raise ValueError("url must start with http:// or https://")
    try:
        check_url(url)  # no internal address, never the model server; DNS failures are allowed here (checked again at each read)
    except Refused as e:
        if not str(e).startswith("nom introuvable"):
            raise ValueError(str(e)) from e
    from .crawl import MAX_PAGES
    if site and not max_pages:
        try:
            from dalila import settings
            max_pages = settings.number("site_max_pages")
        except Exception:
            max_pages = 25
    mp = max(1, min(int(max_pages or 25), MAX_PAGES)) if site else None
    conn.execute("INSERT INTO chatbot_sources(url, nom, actif, site, max_pages, parent) VALUES (?,?,1,?,?,NULL) "
                 "ON CONFLICT(url) DO UPDATE SET actif = 1, nom = COALESCE(?, nom), site = excluded.site, max_pages = excluded.max_pages, parent = NULL",
                 (url, nom, 1 if site else 0, mp, nom))
    _journal(conn, "ajout", url, f"{nom or ''}{' · site entier, ' + str(mp) + ' pages au plus' if site else ''}".strip(" ·") or None)
    conn.commit()
    return {"url": url, "nom": nom, "site": bool(site), "max_pages": mp}


def remove_source(conn: sqlite3.Connection, url: str) -> bool:
    cur = conn.execute("UPDATE chatbot_sources SET actif = 0 WHERE url = ? AND actif = 1", (url,))
    conn.execute("UPDATE chatbot_sources SET actif = 0 WHERE parent = ?", (url,))  # the pages read from that site go with it
    if cur.rowcount:
        _journal(conn, "retrait", url)
    conn.commit()
    return bool(cur.rowcount)


def list_sources(conn: sqlite3.Connection) -> list[dict]:
    """The sources the agent de l'AFI configured (a site's pages are counted on it, not listed)."""
    ensure_columns(conn)
    return [dict(id=r["id"], url=r["url"], nom=r["nom"], lu_le=r["lu_le"], a_du_texte=bool(r["texte"]), site=bool(r["site"]), max_pages=r["max_pages"],
                 pages=r["pages"]) for r in conn.execute(
        "SELECT s.*, (SELECT COUNT(*) FROM chatbot_sources c WHERE c.parent = s.url AND c.actif = 1) AS pages FROM chatbot_sources s "
        "WHERE s.actif = 1 AND s.parent IS NULL ORDER BY s.id")]


def cause(detail: str | None) -> str | None:
    """Why a read failed, as a word the agent de l'AFI can act on: `delai` (the site does not answer), `injoignable` (no such host,
    connection refused), `introuvable` (404), `erreur_site` (5xx or another HTTP error), `page_vide`, `refusee` (not an allowed public
    address), `autre`."""
    if not detail:
        return None
    d = detail.lower()
    if "timeout" in d or "timed out" in d:
        return "delai"
    if "nom introuvable" in d or "name or service" in d or "getaddrinfo" in d or "connecterror" in d or "connection refused" in d:
        return "injoignable"
    m = re.search(r"http (\d{3})", d)
    if m:
        return "introuvable" if m.group(1) in ("404", "410") else "erreur_site"
    if "empty page" in d:
        return "page_vide"
    if d.startswith("refused"):
        return "refusee"
    return "autre"


def status(conn: sqlite3.Connection) -> list[dict]:
    """Each active source: last good read, the outcome of the last attempt (ok, échec with its reason, or jamais lu), text kept."""
    ensure_columns(conn)
    out = []
    for s in conn.execute("SELECT url, nom, lu_le, texte, site, max_pages, (SELECT COUNT(*) FROM chatbot_sources c WHERE c.parent = s.url AND c.actif = 1) AS pages "
                          "FROM chatbot_sources s WHERE actif = 1 AND parent IS NULL ORDER BY id").fetchall():
        last = conn.execute("SELECT quand, action, detail FROM sources_journal WHERE url = ? AND action IN ('lecture', 'lecture_echec') ORDER BY id DESC LIMIT 1",
                            (s["url"],)).fetchone()
        etat = "jamais lu" if last is None else ("ok" if last["action"] == "lecture" else "échec")
        erreur = last["detail"] if last and last["action"] == "lecture_echec" else None
        out.append({"url": s["url"], "nom": s["nom"], "derniere_lecture": s["lu_le"], "etat": etat, "derniere_tentative": last["quand"] if last else None,
                    "erreur": erreur, "cause": cause(erreur), "texte_garde": bool(s["texte"]),
                    # the text Dalila still cites: read by us at `derniere_lecture`, or given with AFI's own list of sources (the dump)
                    "texte_origine": ("lecture" if s["lu_le"] else "base") if s["texte"] else None,
                    "site": bool(s["site"]), "max_pages": s["max_pages"], "pages": s["pages"] + (1 if s["texte"] else 0) if s["site"] else None})
    return out


def journal(conn: sqlite3.Connection, limit: int = 50) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT quand, action, url, detail FROM sources_journal ORDER BY id DESC LIMIT ?", (limit,))]


Embedder = Callable[[list[str]], list[list[float]]]
_embedder: Embedder | None = None
MIN_SIMILARITY = 0.5


_vectors: dict[str, list[float]] = {}  # passage text -> vector, so a search embeds only its query


def set_embedder(fn: Embedder | None) -> None:
    global _embedder
    _embedder = fn
    _vectors.clear()


DEFAULT_EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # Apache-2.0, 0.22 GB, fr/ar/en, CPU


def default_embedder() -> Embedder | None:
    """The small multilingual model through fastembed (`uv sync --extra search`); `AFI_EMBED_MODEL` names another, « off »
    disables it. Loaded at the first search, not at startup."""
    import os

    name = os.environ.get("AFI_EMBED_MODEL", DEFAULT_EMBED_MODEL)
    if name == "off":
        return None
    try:
        from fastembed import TextEmbedding  # noqa: F401
    except ImportError:
        return None
    model = None

    def embed(texts: list[str]) -> list[list[float]]:
        nonlocal model
        if model is None:
            from fastembed import TextEmbedding

            model = TextEmbedding(name)
        return [list(map(float, v)) for v in model.embed(texts)]

    return embed


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = sum(x * x for x in a) ** 0.5, sum(y * y for y in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def _by_meaning(query: str, items: list[tuple[str, str, str]]) -> list[int]:
    if _embedder is None or not items:
        return []
    try:
        missing = list(dict.fromkeys(i[0] for i in items if i[0] not in _vectors))
        if missing:
            _vectors.update(zip(missing, _embedder(missing)))
        q = _embedder([query])[0]
    except Exception:
        return []  # a missing or failing model never breaks the search
    scored = [(_cosine(q, _vectors[i[0]]), n) for n, i in enumerate(items)]
    return [n for sim, n in sorted(scored, reverse=True) if sim >= MIN_SIMILARITY]


def search(conn: sqlite3.Connection, query: str, k: int = 4) -> list[dict]:
    """Best passages for a query, each with its link: keyword and meaning rankings fused (reciprocal rank). Built on the fly
    from the stored texts (a few KB), so a fresh read or a removal shows at once."""
    items: list[tuple[str, str, str]] = []
    idx = sqlite3.connect(":memory:")
    idx.execute("CREATE VIRTUAL TABLE p USING fts5(txt, n UNINDEXED, tokenize='unicode61 remove_diacritics 2')")
    for s in conn.execute("SELECT url, nom, texte FROM chatbot_sources WHERE actif = 1 AND texte IS NOT NULL"):
        for ps in passages(clean(s["texte"])):
            idx.execute("INSERT INTO p(txt, n) VALUES (?,?)", (norm(ps), len(items)))
            items.append((ps, s["url"], s["nom"]))
    terms = [t.replace('"', "") for t in tokens(query, 3)]
    if not terms:
        return []
    keyword = [r[0] for r in idx.execute("SELECT n FROM p WHERE p MATCH ? ORDER BY rank", (" OR ".join(f'"{t}"' for t in terms),))]
    score: dict[int, float] = {}
    for ranking in (keyword, _by_meaning(query, items)):
        for rank, n in enumerate(ranking):
            score[n] = score.get(n, 0.0) + 1.0 / (60 + rank)
    best = sorted(score, key=lambda n: -score[n])[:k]
    return [{"texte": items[n][0], "url": items[n][1], "nom": items[n][2]} for n in best]
