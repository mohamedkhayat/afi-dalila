import pytest
from fastapi.testclient import TestClient

from dalila import db, fixtures, tools
from dalila.api import create_app


@pytest.fixture(autouse=True)
def isolated_brain(tmp_path, monkeypatch):
    """Never the real model (no key, no fake canned stub) and never the real learning store."""
    monkeypatch.setenv("AFI_LEARNING_DB", str(tmp_path / "learning.db"))
    monkeypatch.delenv("AFI_LLM_API_KEY", raising=False)
    monkeypatch.delenv("AFI_LLM_FAKE", raising=False)
    monkeypatch.setenv("AFI_EMBED_MODEL", "off")
    monkeypatch.setenv("AFI_AGENT_TOKEN", "test-token")  # the agent de l'AFI routes are closed without one
    monkeypatch.setenv("AFI_PROMOTEUR_DB", str(tmp_path / "promoteurs.db"))
    monkeypatch.setenv("AFI_RAPPELS_DB", str(tmp_path / "rappels.db"))
    monkeypatch.setenv("AFI_CONVERSATIONS_DB", str(tmp_path / "conversations.db"))
    monkeypatch.setenv("AFI_SOURCES_READ_ON_ADD", "0")  # adding a source never reads the network from a test
    monkeypatch.setenv("AFI_PROVIDERS_FILE", str(tmp_path / "providers.json"))  # never the real providers and keys
    monkeypatch.setenv("AFI_SETTINGS_DB", str(tmp_path / "settings.db"))  # never the real settings  # the embedding model is tested with a fake; never downloaded by a test


@pytest.fixture
def agent():
    """`agent(steps)`: the Brain's real `respond` and loop over Product's real tools, the model replaced by a scripted
    FakeClient (each step a Reply, or a function of the messages so far returning one)."""
    from functools import partial

    from dalila.agent import respond
    from dalila.agent.client import FakeClient

    def make(steps):
        return partial(respond, client=FakeClient(steps))

    return make


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    fixtures.load(c)
    tools.set_connection(c)
    yield c
    tools.set_connection(None)
    c.close()


@pytest.fixture
def make_client(conn):
    """`make_client(respond=…, stt=…, tts=…)`: the real service over the fixture, the model replaced by a scripted fake."""

    def _make(**kw):
        return TestClient(create_app(conn=conn, refresh_sources=False, **kw), headers={"X-Agent-Token": "test-token"})

    return _make


@pytest.fixture
def scripted():
    """A fake model client: `scripted(calls, reply)` runs `calls` (tool name, args or a function of earlier results) through
    the real tools, then writes `reply(results)`. It stands for the model on seam 1; it never invents a figure itself."""

    def make(calls, reply):
        def respond(message, history, lang, contexte):
            results = []
            for name, args in calls:
                a = args(results, message, contexte) if callable(args) else args
                results.append(tools.REGISTRY[name](**a))
            return {"message": reply(results), "source": "; ".join(r["source"] for r in results), "action": None, "log_id": "scripted"}

        return respond

    return make
