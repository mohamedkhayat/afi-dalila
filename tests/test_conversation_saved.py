"""The conversation is kept: a signed-in promoteur finds it again on another device (the browser tab keeps it for anyone)."""


def login(c, ident="demo-conv"):
    assert c.post("/carte/promoteur/login", json={"identifiant": ident}).status_code == 200


def test_a_signed_in_promoteur_finds_the_conversation_again(make_client):
    c = make_client()
    msgs = [{"role": "user", "text": "Des lots à Sousse ?"}, {"role": "assistant", "text": "Voici des lots.", "logId": "x1"}]
    login(c)
    assert c.put("/carte/promoteur/conversation", json={"messages": msgs}).status_code == 200
    assert c.get("/carte/promoteur/conversation").json()["messages"] == msgs
    assert c.delete("/carte/promoteur/conversation").status_code == 200
    assert c.get("/carte/promoteur/conversation").json()["messages"] == []


def test_the_conversation_needs_a_sign_in_and_is_bounded(make_client):
    c = make_client()
    assert c.get("/carte/promoteur/conversation").status_code == 401
    login(c)
    big = [{"role": "user", "text": "x" * 2000}] * 200
    r = c.put("/carte/promoteur/conversation", json={"messages": big})
    assert r.status_code == 200 and len(c.get("/carte/promoteur/conversation").json()["messages"]) <= 60


def test_each_promoteur_has_their_own_conversation(make_client):
    a, b = make_client(), make_client()
    login(a, "promoteur-a")
    login(b, "promoteur-b")
    a.put("/carte/promoteur/conversation", json={"messages": [{"role": "user", "text": "A"}]})
    assert b.get("/carte/promoteur/conversation").json()["messages"] == []
