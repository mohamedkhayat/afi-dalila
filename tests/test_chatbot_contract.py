"""Seam 1: POST /carte/chatbot end to end, tools real over the fixture, model scripted."""
import re
import time

from dalila.api_support import _canned_respond

TAG = re.compile(r"\[\[(ZONE|LOT|CHOIX|PDF):([^\]]*)\]\]")


def ask(client, message="bonjour", **kw):
    return client.post("/carte/chatbot", json={"message": message, "history": [], "lang": "fr", "contexte": None, **kw})


def test_contract_shape_with_the_brains_agent_and_no_model(make_client):
    r = ask(make_client(), "je cherche un terrain")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"message", "log_id", "source", "action", "etapes"}
    assert body["etapes"] == []
    assert body["log_id"] and body["source"] == "agent_indisponible"  # no key in tests: the designed state, never an error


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
    session = seen["contexte"].pop("session_id")  # set by the server, never by the visitor
    assert len(session) == 32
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


def test_etapes_name_the_tools_dalila_used_in_order_never_their_arguments(make_client):
    def respond(message, history, lang, contexte):
        used = [{"name": "search_lots", "arguments": {"gouvernorat": "Nabeul", "societe": "secret"}, "source": "dump"},
                {"name": "zone_rules", "arguments": {"zone_id": "990001"}, "source": "cahier"},
                {"name": "search_lots", "arguments": {"gouvernorat": "Sfax"}, "source": "dump"},
                {"name": "not_a_tool", "arguments": {}, "source": ""}]
        return {"message": "ok", "source": "x", "action": None, "log_id": "e1", "tool_calls": used}

    body = ask(make_client(respond=respond)).json()
    assert body["etapes"] == ["search_lots", "zone_rules"]  # in order, once each, only known tools
    assert "secret" not in str(body) and "Nabeul" not in str(body)
