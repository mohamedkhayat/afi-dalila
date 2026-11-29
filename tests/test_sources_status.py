"""The agent de l'AFI reads why a source failed in words, and where Dalila's kept text comes from (QA 29/11: the APII site hung,
the page showed « ReadTimeout: The read operation timed out » and « — » although Dalila still had the page's text from the dump)."""
import pytest

from dalila import sources


@pytest.mark.parametrize("detail,cause", [
    ("ReadTimeout: The read operation timed out", "delai"), ("ConnectTimeout: timed out", "delai"),
    ("ConnectError: [Errno -2] Name or service not known", "injoignable"), ("ConnectError: [Errno 111] Connection refused", "injoignable"),
    ("HTTPStatusError: HTTP 404", "introuvable"), ("ValueError: HTTP 404", "introuvable"), ("ValueError: HTTP 503", "erreur_site"),
    ("ValueError: empty page", "page_vide"), ("Refused: host not allowed", "refusee"), ("KeyError: 'x'", "autre"),
])
def test_a_failure_is_read_as_a_cause(detail, cause):
    assert sources.cause(detail) == cause


def test_the_status_says_where_the_kept_text_comes_from(conn):
    conn.execute("INSERT INTO chatbot_sources(url, nom, texte, lu_le, actif) VALUES ('https://a.example/p', 'A', 'texte du dump', NULL, 1)")
    conn.execute("INSERT INTO chatbot_sources(url, nom, texte, lu_le, actif) VALUES ('https://b.example/p', 'B', 'texte lu', '2026-11-29T04:30:00+00:00', 1)")
    conn.execute("INSERT INTO sources_journal(quand, action, url, detail) VALUES ('2026-11-29T06:21:00+00:00', 'lecture_echec', 'https://a.example/p', 'ReadTimeout: The read operation timed out')")
    by = {s["url"]: s for s in sources.status(conn)}
    assert by["https://a.example/p"]["cause"] == "delai" and by["https://a.example/p"]["texte_origine"] == "base"
    assert by["https://b.example/p"]["texte_origine"] == "lecture" and by["https://b.example/p"]["cause"] is None
