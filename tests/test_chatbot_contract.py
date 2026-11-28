"""Seam 1: POST /carte/chatbot end to end, tools real over the fixture, model scripted."""
import re
import time

from dalila.api_support import _canned_respond

TAG = re.compile(r"\[\[(ZONE|LOT|CHOIX|PDF):([^\]]*)\]\]")


def ask(client, message="bonjour", **kw):
    return client.post("/carte/chatbot", json={"message": message, "history": [], "lang": "fr", "contexte": None, **kw})


def test_contract_shape_with_the_default_scaffolding(make_client):
    r = ask(make_client(), "je cherche un terrain")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"message", "log_id", "source", "action"}
    assert body["log_id"] and body["message"]


def test_canned_answer_uses_every_tag_and_every_id_is_real(make_client, conn):
    msg = ask(make_client(), "je cherche un terrain").json()["message"]
    kinds = {k for k, _ in TAG.findall(msg)}
    assert kinds == {"ZONE", "LOT", "CHOIX", "PDF"}
    for kind, val in TAG.findall(msg):
        if kind == "ZONE":
            assert conn.execute("SELECT 1 FROM zones WHERE zone_id = ?", (val,)).fetchone()
        if kind == "LOT":
            assert conn.execute("SELECT 1 FROM lots WHERE lot_id = ?", (val,)).fetchone()


def test_message_over_500_characters_is_refused(make_client):
    assert ask(make_client(), "a" * 501).status_code == 422
    assert ask(make_client(), "a" * 500).status_code == 200


def test_history_over_20_messages_is_refused(make_client):
    h = [{"role": "user", "content": "x"}] * 21
    assert ask(make_client(), history=h).status_code == 422
    assert ask(make_client(), history=h[:20]).status_code == 200


def test_the_agent_receives_message_history_lang_contexte(make_client):
    seen = {}

    def respond(message, history, lang, contexte):
        seen.update(message=message, history=history, lang=lang, contexte=contexte)
        return {"message": "ok", "source": "x", "action": None, "log_id": "abc"}

    ctx = {"zone_id": "990001"}
    r = ask(make_client(respond=respond), "et le lot d'avant ?", history=[{"role": "user", "content": "a"}], lang="tn", contexte=ctx)
    assert r.json()["log_id"] == "abc"
    assert seen == {"message": "et le lot d'avant ?", "history": [{"role": "user", "content": "a"}], "lang": "tn", "contexte": ctx}


def test_an_async_agent_works_too(make_client):
    async def respond(message, history, lang, contexte):
        return {"message": "salut", "source": "s", "action": {"type": "fly", "zone_id": "990001"}, "log_id": "z"}

    body = ask(make_client(respond=respond)).json()
    assert body["action"] == {"type": "fly", "zone_id": "990001"}


def test_agent_failure_gives_the_designed_unavailable_answer_with_contact(make_client):
    def respond(*a):
        raise RuntimeError("model down: secret trace")

    body = ask(make_client(respond=respond)).json()
    assert body["source"] == "agent_indisponible"
    assert "indisponible" in body["message"] and "contact@afi.example" in body["message"]
    assert "secret trace" not in str(body)


def test_agent_timeout_gives_the_unavailable_answer(make_client, monkeypatch):
    monkeypatch.setenv("AFI_AGENT_TIMEOUT_S", "0.1")

    def slow(*a):
        time.sleep(0.6)
        return {"message": "trop tard", "source": "s", "action": None, "log_id": "l"}

    assert ask(make_client(respond=slow)).json()["source"] == "agent_indisponible"


def test_unavailable_answer_follows_the_language(make_client):
    def respond(*a):
        raise RuntimeError

    assert "غير متاحة" in ask(make_client(respond=respond), lang="tn").json()["message"]
    assert "unavailable" in ask(make_client(respond=respond), lang="en").json()["message"]


def test_off_topic_scaffolding_refuses_politely(make_client):
    body = ask(make_client(), "2x + 5 = 15 ?").json()
    assert body["source"] == "hors_perimetre" and "AFI" in body["message"]
