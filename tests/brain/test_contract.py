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
    from dalila.learning import store
    for i in range(3):
        store.log_turn(f"t{i}", f"s{i}", "tn", "arabizi", "n7eb 9otta", False)
    learning.record_need("un service inconnu")
    learning.submit(learning.Candidate("synonym", "lot_generique", "9otta", "aeb-Latn", source="ontologie:lot_generique"))
    learning.submit(learning.Candidate("synonym", "lot_generique", "zzz", "aeb-Latn", source="ontologie:lot_generique"))  # rejected: support
    for fn in (learning.journal, learning.candidates, learning.needs, learning.misunderstood):
        rows = fn()
        assert isinstance(rows, list) and rows and all(isinstance(x, dict) for x in rows)
    assert {"version", "what", "why", "support", "source", "date", "checks", "status"} <= set(learning.journal()[0])
    assert {"what", "status", "failed_check"} <= set(learning.candidates()[0])
    assert {"besoin", "count"} <= set(learning.needs()[0]) and {"question", "lang", "count"} <= set(learning.misunderstood()[0])
    assert {"undone", "active_version"} <= set(learning.undo(1))
