"""The agent de l'AFI reads a conversation: the visitor's questions (anonymised, as the learning store keeps them), Dalila's answers
(anonymised the same way), the steps she took, and the visitor's rating and comment. Behind the agent token."""
from dalila.agent.client import Reply

H = {"X-Agent-Token": "test-token"}


def test_a_conversation_reads_question_answer_steps_and_rating(make_client, agent):
    respond = agent([Reply("", [{"id": "1", "name": "search_lots", "arguments": {"gouvernorat": "Sousse"}}]),
                     Reply("Trois lots sont libres à Sousse. Un conseiller vous appellera au 22 333 444."),
                     Reply("Avec plaisir.")])
    c = make_client(respond=respond)
    first = c.post("/carte/chatbot", json={"message": "Des lots à Sousse ? mon numéro 22 333 444", "history": [], "lang": "fr", "contexte": {}}).json()
    c.post("/carte/chatbot", json={"message": "Merci", "history": [], "lang": "fr", "contexte": {}})
    c.post("/carte/chatbot/avis", json={"log_id": first["log_id"], "utile": False, "commentaire": "pas assez de lots"})
    session = c.cookies.get("dalila_session")

    conv = c.get(f"/agent-afi/conversations/{session}", headers=H).json()
    assert [t["question"] for t in conv["tours"]][1] == "Merci"
    t0 = conv["tours"][0]
    assert "22 333 444" not in t0["question"]                 # anonymised as the learning store keeps it
    assert t0["reponse"].startswith("Trois lots sont libres à Sousse") and "22 333 444" not in t0["reponse"]
    assert t0["etapes"] == ["search_lots"] and t0["avis"] == -1 and t0["commentaire"] == "pas assez de lots"
    assert c.get(f"/agent-afi/conversations/{session}", headers={"X-Agent-Token": "wrong"}).status_code == 401


def test_an_unknown_conversation_is_404(make_client):
    assert make_client().get("/agent-afi/conversations/nope", headers=H).status_code == 404
