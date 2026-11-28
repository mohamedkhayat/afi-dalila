"""Shape-only contract tests for Brain's functions. They keep passing when the real code replaces the stubs."""
import pytest

from dalila import learning
from dalila.agent import respond
from dalila.ontology import pourquoi

KEYS = {"message", "source", "action", "log_id", "tool_calls", "lang_detected", "script"}


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    monkeypatch.setenv("AFI_LLM_FAKE", "1")


def test_respond_shape():
    r = respond("n7eb terrain f Sfax", [], "fr", {})
    assert set(r) == KEYS
    assert isinstance(r["message"], str) and isinstance(r["tool_calls"], list)
    assert r["lang_detected"] in {"fr", "en", "ar", "tn", "dz", "ly", "de", "tr"}
    assert r["script"] in {"arabic", "latin", "arabizi", "mixed"}


def test_respond_uses_every_tag():
    m = respond("bonjour", [], "fr", {})["message"]
    for tag in ("[[ZONE:", "[[LOT:", "[[CHOIX:", "[[PDF:"):
        assert tag in m


def test_pourquoi_shape():
    r = pourquoi("mer", "z1")
    assert set(r) == {"data", "source"} and r["source"]


def test_learning_shapes():
    for fn in (learning.journal, learning.candidates, learning.needs, learning.misunderstood):
        rows = fn()
        assert isinstance(rows, list) and rows and all(isinstance(x, dict) for x in rows)
    assert {"version", "what", "why", "support", "source", "date", "checks"} <= set(learning.journal()[0])
    assert isinstance(learning.undo(1), dict)
