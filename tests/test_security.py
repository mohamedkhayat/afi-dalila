"""Seam 4, administration and security (SPEC v2 stories 109, 110)."""
import socket

import pytest
from fastapi.testclient import TestClient

from dalila import sources
from dalila.api import create_app

AGENT_ROUTES = ["/agent/journal", "/agent/candidates", "/agent/needs", "/agent/misunderstood", "/agent/sources", "/agent/sources/journal",
                "/agent-afi/sources/status"]


@pytest.fixture
def raw(conn, monkeypatch):
    """A client with no token header, and no token configured unless a test sets one."""
    monkeypatch.delenv("AFI_AGENT_TOKEN", raising=False)
    monkeypatch.delenv("AFI_AGENT_INSECURE_DEV", raising=False)
    return lambda: TestClient(create_app(conn=conn, refresh_sources=False))


@pytest.mark.parametrize("path", AGENT_ROUTES)
def test_with_no_token_configured_every_agent_route_is_closed(raw, path):
    assert raw().get(path).status_code == 401


def test_local_work_can_opt_in_explicitly(raw, monkeypatch):
    monkeypatch.setenv("AFI_AGENT_INSECURE_DEV", "1")
    assert raw().get("/agent/journal").status_code == 200


def test_a_wrong_token_is_refused_and_the_right_one_accepted(raw, monkeypatch):
    monkeypatch.setenv("AFI_AGENT_TOKEN", "s3cret")
    c = raw()
    assert c.get("/agent/journal", headers={"X-Agent-Token": "nope"}).status_code == 401
    assert c.get("/agent/journal", headers={"X-Agent-Token": "s3cret"}).status_code == 200


ALLOWED = {"www.apii.example", "tia.gov.tn"}


def fake_dns(table):
    def getaddrinfo(host, *a, **k):
        if host not in table:
            raise socket.gaierror("unknown")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0)) for ip in table[host]]
    return getaddrinfo


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://10.0.0.5/x", "http://169.254.169.254/latest/meta-data", "http://[::1]/",
                                 "http://192.168.1.10/", "http://0.0.0.0/", "ftp://tia.gov.tn/"])
def test_an_internal_or_odd_address_is_never_fetched(monkeypatch, url):
    monkeypatch.setattr(sources, "_raw_get", lambda u: pytest.fail("must not connect"))
    with pytest.raises(sources.Refused):
        sources.http_fetch(url, ALLOWED | {"127.0.0.1", "10.0.0.5", "169.254.169.254", "::1", "192.168.1.10", "0.0.0.0"})


def test_a_host_that_is_not_configured_is_refused(monkeypatch):
    monkeypatch.setattr(sources, "_raw_get", lambda u: pytest.fail("must not connect"))
    with pytest.raises(sources.Refused):
        sources.http_fetch("https://evil.example/", ALLOWED)


def test_a_configured_name_that_resolves_inside_is_refused(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", fake_dns({"tia.gov.tn": ["10.1.2.3"]}))
    monkeypatch.setattr(sources, "_raw_get", lambda u: pytest.fail("must not connect"))
    with pytest.raises(sources.Refused):
        sources.http_fetch("https://tia.gov.tn/fr/", ALLOWED)


def test_every_redirect_hop_is_checked_again(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", fake_dns({"tia.gov.tn": ["196.203.1.1"], "www.apii.example": ["196.203.1.2"]}))
    hops = {"https://tia.gov.tn/a": (302, {"location": "https://www.apii.example/b"}, ""),
            "https://www.apii.example/b": (301, {"location": "http://169.254.169.254/"}, "")}
    monkeypatch.setattr(sources, "_raw_get", lambda u: hops[u])
    with pytest.raises(sources.Refused):
        sources.http_fetch("https://tia.gov.tn/a", ALLOWED)


def test_a_good_page_on_a_configured_public_host_is_read(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", fake_dns({"tia.gov.tn": ["196.203.1.1"]}))
    monkeypatch.setattr(sources, "_raw_get", lambda u: (200, {}, "<p>Guichet unique.</p>"))
    assert "Guichet unique" in sources.http_fetch("https://tia.gov.tn/fr/", ALLOWED)


def test_the_model_server_is_never_a_source_even_if_listed(monkeypatch):
    monkeypatch.setenv("AFI_LLM_BASE_URL", "http://100.80.43.34:8080/v1")
    monkeypatch.setattr(sources, "_raw_get", lambda u: pytest.fail("must not connect"))
    with pytest.raises(sources.Refused):
        sources.http_fetch("http://100.80.43.34:8080/running", ALLOWED | {"100.80.43.34"})


def test_adding_a_source_that_points_inside_is_refused(conn):
    for url in ("http://127.0.0.1/", "http://169.254.169.254/", "http://10.0.0.1/"):
        with pytest.raises(ValueError):
            sources.add_source(conn, url)


def test_refresh_only_fetches_configured_hosts(conn, monkeypatch):
    seen = []
    monkeypatch.setattr(sources, "_raw_get", lambda u: seen.append(u) or (200, {}, "<p>Texte.</p>"))
    monkeypatch.setattr(socket, "getaddrinfo", fake_dns({h: ["196.203.1.9"] for h in ("www.tia.example", "www.sicad.example", "www.fipa.example",
                                                                                     "www.apii.example", "www.apia.example", "trap.example")}))
    res = sources.refresh(conn)
    assert set(res.values()) == {"ok"} and len(seen) == 6


def test_a_pdf_on_a_configured_host_is_read_as_text(monkeypatch):
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    pdf.cell(text="Guichet unique pour les promoteurs.")
    body = bytes(pdf.output())
    monkeypatch.setattr(socket, "getaddrinfo", fake_dns({"tia.gov.tn": ["196.203.1.1"]}))
    monkeypatch.setattr(sources, "_raw_get", lambda u: (200, {"content-type": "application/pdf"}, body))
    assert "Guichet unique pour les promoteurs" in sources.clean(sources.http_fetch("https://tia.gov.tn/guide.pdf", ALLOWED))


def test_a_broken_pdf_is_a_failed_read_not_a_crash(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", fake_dns({"tia.gov.tn": ["196.203.1.1"]}))
    monkeypatch.setattr(sources, "_raw_get", lambda u: (200, {"content-type": "application/pdf"}, b"%PDF-1.4 garbage"))
    with pytest.raises(ValueError):
        sources.http_fetch("https://tia.gov.tn/guide.pdf", ALLOWED)
