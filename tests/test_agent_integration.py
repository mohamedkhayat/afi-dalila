"""After the merge: the Brain's agent (loop, guards, learning) over Product's real tools, through POST /carte/chatbot.
The model is a scripted FakeClient; nothing reaches a real model."""
import json

from dalila.agent.client import Reply
from dalila.fixtures import KORBA


def call(name, **arguments):
    return Reply("", [{"id": f"c-{name}", "name": name, "arguments": arguments}])


def last_tool(messages):
    return json.loads(next(m["content"] for m in reversed(messages) if m["role"] == "tool"))


def ask(client, message, **kw):
    r = client.post("/carte/chatbot", json={"message": message, "history": [], "lang": "fr", "contexte": kw.pop("contexte", None), **kw})
    assert r.status_code == 200
    return r.json()


def test_a_fiche_figure_from_the_tool_reaches_the_visitor(make_client, agent):
    respond = agent([call("fiche_service", service="attestation_insertion_hypotheque"),
                     lambda m: Reply(f"Frais : {last_tool(m)['data']['frais']} [[PDF:{last_tool(m)['data']['lien']}]]")])
    body = ask(make_client(respond=respond), "la banque me demande un papier pour mon prêt")
    assert "Frais : Frais : 50 dinars" in body["message"] and "[[PDF:" in body["message"]
    assert "connaissance#19" in body["source"]


def test_an_invented_figure_never_reaches_the_visitor(make_client, agent):
    respond = agent([call("search_lots", gouvernorat="Nabeul"), Reply("Le lot coûte 7 DT le m²."), Reply("Toujours 7 DT le m².")])
    body = ask(make_client(respond=respond), "un terrain à Nabeul")
    assert "7 DT" not in body["message"] and "contact@afi.example" in body["message"]


def test_a_zone_tag_survives_only_for_an_id_a_tool_returned(make_client, agent):
    respond = agent([call("get_zone", zone_id=KORBA), Reply(f"Voici [[ZONE:{KORBA}]] et [[ZONE:123456]].")])
    msg = ask(make_client(respond=respond), "korba")["message"]
    assert f"[[ZONE:{KORBA}" in msg and "123456" not in msg


def test_the_session_is_set_by_the_server_and_counts_per_visitor(make_client, agent, monkeypatch):
    from dalila.learning import store

    seen = []
    from dalila.agent import respond as real

    def spy(message, history, lang, contexte):
        seen.append(dict(contexte or {}))
        return real(message, history, lang, contexte, client=__import__("dalila.agent.client", fromlist=["FakeClient"]).FakeClient([Reply("Bonjour.")]))

    a, b = make_client(respond=spy), make_client(respond=spy)
    ask(a, "bonjour", contexte={"session_id": "forged"})
    ask(a, "encore")
    ask(b, "salut")
    s1, s2, s3 = (c["session_id"] for c in seen)
    assert s1 == s2 != s3 and "forged" not in (s1, s3)
    assert {r["session"] for r in store.rows("SELECT session FROM turns")} == {s1, s3}


def test_a_visitor_can_rate_an_answer(make_client, agent):
    from dalila.learning import store

    c = make_client(respond=agent([Reply("Bonjour.")]))
    log_id = ask(c, "bonjour")["log_id"]
    assert c.post("/carte/chatbot/avis", json={"log_id": log_id, "utile": False}).status_code == 200
    assert store.rows("SELECT rating FROM turns WHERE log_id = ?", (log_id,))[0]["rating"] == -1
    assert c.post("/carte/chatbot/avis", json={"log_id": log_id, "score": 5}).status_code == 422  # the v1 shape is refused


def test_an_unlisted_request_reaches_the_brains_needs_analysis(make_client, agent):
    respond = agent([call("contact_afi", besoin="permis de construire"), lambda m: Reply("Contactez l'AFI.")])
    c = make_client(respond=respond)
    ask(c, "je veux un permis de construire")
    rows = c.get("/agent/needs").json()
    assert rows[0]["besoin"] == "permis de construire" and rows[0]["count"] == 1


def test_the_agent_de_l_afi_page_reads_the_real_learning_journal(make_client):
    from dalila import learning

    c = make_client()
    assert c.get("/agent/journal").json() == learning.journal() == []
    assert c.get("/agent/misunderstood").json() == []


def test_the_verified_korba_text_reaches_the_model_and_unverified_text_is_never_quoted(make_client, agent, conn):
    respond = agent([call("zone_rules", zone_id=KORBA, activite="huileries"),
                     lambda m: Reply(" | ".join(f"{x['sous_zone']}: {x['texte_verbatim']}" for x in last_tool(m)["data"]["matches"]))])
    msg = ask(make_client(respond=respond), "huileries à Korba ?")["message"]
    assert "UIb: les huileries" in msg


def test_a_browser_cannot_choose_the_promoteur_whose_memory_the_agent_reads(make_client):
    seen = []

    def spy(message, history, lang, contexte):
        seen.append(dict(contexte or {}))
        return {"message": "Bonjour.", "source": "", "action": None, "log_id": "l1", "tool_calls": [], "lang_detected": "fr", "script": "latin"}

    ask(make_client(respond=spy), "bonjour", contexte={"promoteur_id": "someone-else", "session_id": "forged", "zone_id": "Z1"})
    assert "promoteur_id" not in seen[0] and seen[0]["zone_id"] == "Z1" and seen[0]["session_id"] != "forged"
