import pytest
from fastapi.testclient import TestClient

from dalila import db, fixtures, tools
from dalila.api import create_app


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
        return TestClient(create_app(conn=conn, refresh_sources=False, **kw))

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
