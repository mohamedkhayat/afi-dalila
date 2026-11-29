"""Dalila's steps reach the visitor while she works (an answer takes 10-30 s on the real model): `POST /carte/chatbot/flux` sends one
line per tool she calls, then the answer, as newline-delimited JSON. `/carte/chatbot` (AFI's contract) is unchanged."""
import json

from dalila.fixtures import SOUSSE


def lines(r):
    return [json.loads(x) for x in r.text.splitlines() if x.strip()]


def test_the_steps_come_before_the_answer(make_client):
    def respond(message, history, lang, contexte, tools=None):
        res = tools["search_lots"](gouvernorat="Sousse")
        tools["get_zone"](zone_id=SOUSSE)
        return {"message": f"{res['data']['total']} lots à Sousse.", "source": "dump", "action": None, "log_id": "s1",
                "tool_calls": [{"name": "search_lots"}, {"name": "get_zone"}]}

    c = make_client(respond=respond)
    r = c.post("/carte/chatbot/flux", json={"message": "Des lots à Sousse ?", "history": [], "lang": "fr", "contexte": {}})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/x-ndjson")
    ev = lines(r)
    assert ev[:2] == [{"etape": "search_lots"}, {"etape": "get_zone"}]
    assert ev[-1]["reponse"]["message"] == "3 lots à Sousse." and ev[-1]["reponse"]["etapes"] == ["search_lots", "get_zone"]


def test_a_respond_without_tools_still_answers_on_the_stream(make_client):
    c = make_client(respond=lambda message, history, lang, contexte: {"message": "Bonjour", "source": "x", "action": None, "log_id": "s2"})
    ev = lines(c.post("/carte/chatbot/flux", json={"message": "Salut", "history": [], "lang": "fr", "contexte": {}}))
    assert ev == [{"reponse": {"message": "Bonjour", "log_id": "s2", "source": "x", "action": None, "etapes": []}}]


def test_a_failing_agent_gives_the_designed_answer_on_the_stream(make_client):
    def respond(message, history, lang, contexte, tools=None):
        raise RuntimeError("boom")

    ev = lines(make_client(respond=respond).post("/carte/chatbot/flux", json={"message": "x", "history": [], "lang": "fr", "contexte": {}}))
    assert ev[-1]["reponse"]["source"] == "agent_indisponible"
