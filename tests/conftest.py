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
