"""A polite crawler for a source configured as a whole site, not one page.

What « polite » means here: robots.txt is read and obeyed (and its Crawl-delay, at least one second between requests); the site's
sitemap is used first when it has one; only pages of the same host and under the starting address are read; a page budget caps the
visit (25 by default, 200 at most); the User-Agent says who reads and why; every address is checked like any source (public, never
the model server), every redirect again. Pages are cleaned like any source before anything stores them.
"""
from __future__ import annotations

import re
import time
from html.parser import HTMLParser
from typing import Callable
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.robotparser import RobotFileParser

UA = "Dalila-AFI-veille/1.0 (lecture des sources partenaires de l'AFI; respecte robots.txt)"
MAX_PAGES = 200
SKIP = re.compile(r"\.(?:jpe?g|png|gif|svg|webp|ico|css|js|zip|rar|7z|docx?|xlsx?|pptx?|mp[34]|avi|mov|woff2?|ttf|xml|json)(?:$|\?)", re.I)


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.hrefs.append(href)
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title and len(self.title) < 160:
            self.title += data.strip()


def scope_of(start: str) -> tuple[str, str]:
    """(host, path prefix) a crawl stays inside: the start's host and its directory."""
    u = urlparse(start)
    path = u.path if u.path.endswith("/") else u.path.rsplit("/", 1)[0] + "/"
    return (u.hostname or "").lower(), path or "/"


def in_scope(url: str, host: str, prefix: str) -> bool:
    u = urlparse(url)
    return u.scheme in ("http", "https") and (u.hostname or "").lower() == host and (u.path or "/").startswith(prefix) and not SKIP.search(u.path or "")


def _sitemap_urls(xml: str) -> list[str]:
    return [m.strip() for m in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml or "", re.I)]


def crawl(start: str, fetch: Callable[[str], str], max_pages: int = 25, max_depth: int = 3, sleep: Callable[[float], None] = time.sleep,
          robots_txt: str | None = None, sitemap: Callable[[str], str] | None = None) -> list[dict]:
    """Read up to `max_pages` pages of the site under `start`. `fetch(url) -> html|text` raises on failure (it is the source module's
    checked fetch). Returns [{url, titre, html}] in the order read; a page that fails is skipped, the visit goes on."""
    host, prefix = scope_of(start)
    max_pages = max(1, min(int(max_pages or 25), MAX_PAGES))
    base = f"{urlparse(start).scheme}://{urlparse(start).netloc}"
    rp = RobotFileParser()
    try:
        rp.parse((robots_txt if robots_txt is not None else fetch(f"{base}/robots.txt")).splitlines())
    except Exception:
        rp.parse([])  # no robots.txt: everything allowed, still politely paced
    delay = min(10.0, max(1.0, float(rp.crawl_delay(UA) or 1.0)))

    queue: list[tuple[str, int]] = [(urldefrag(start)[0], 0)]
    seen = {queue[0][0]}
    maps = rp.site_maps() or [f"{base}/sitemap.xml"]
    for sm in maps[:2]:
        try:
            for loc in _sitemap_urls((sitemap or fetch)(sm))[: max_pages * 3]:
                loc = urldefrag(loc)[0]
                if loc not in seen and in_scope(loc, host, prefix):
                    seen.add(loc)
                    queue.append((loc, 1))
        except Exception:
            pass

    out: list[dict] = []
    first = True
    while queue and len(out) < max_pages:
        url, depth = queue.pop(0)
        if not rp.can_fetch(UA, url):
            continue
        if not first:
            sleep(delay)
        first = False
        try:
            html = fetch(url)
        except Exception:
            continue
        p = _Links()
        try:
            p.feed(html if isinstance(html, str) else "")
        except Exception:
            pass
        out.append({"url": url, "titre": p.title, "html": html})
        if depth < max_depth:
            for href in p.hrefs:
                nxt = urldefrag(urljoin(url, href))[0]
                if nxt not in seen and in_scope(nxt, host, prefix):
                    seen.add(nxt)
                    queue.append((nxt, depth + 1))
    return out
