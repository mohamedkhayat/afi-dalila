"""Story 105: promoteur demo login, favourites, « mes demandes », confirm button; the session sets contexte["promoteur_id"] (memory, 92)."""


def seen(captured):
    def respond(message, history, lang, contexte):
        captured.append(contexte)
        return {"message": "ok", "source": "test", "action": None, "log_id": "l1"}
    return respond


def test_signed_in_promoteur_reaches_the_agent_and_the_browser_cannot_forge_it(make_client):
    got = []
    c = make_client(respond=seen(got))
    c.post("/carte/chatbot", json={"message": "bonjour", "contexte": {"promoteur_id": "forged"}})
    assert "promoteur_id" not in got[-1]
    me = c.post("/carte/promoteur/login", json={"identifiant": "demo"}).json()
    assert me["promoteur_id"] and me["promoteur_id"] != "demo"  # opaque: no name stored
    c.post("/carte/chatbot", json={"message": "bonjour", "contexte": {"promoteur_id": "forged"}})
    assert got[-1]["promoteur_id"] == me["promoteur_id"]
    assert c.get("/carte/promoteur/me").json()["promoteur_id"] == me["promoteur_id"]


def test_tampered_cookie_is_ignored(make_client):
    got = []
    c = make_client(respond=seen(got))
    c.post("/carte/promoteur/login", json={"identifiant": "demo"})
    pid, sig = c.cookies["dalila_promoteur"].split(".")
    c.cookies.set("dalila_promoteur", f"{pid[:-1]}0.{sig}")
    c.post("/carte/chatbot", json={"message": "bonjour"})
    assert "promoteur_id" not in got[-1]
    assert c.get("/carte/promoteur/me").status_code == 401


def test_same_identifiant_same_promoteur_logout_forgets(make_client):
    c = make_client()
    a = c.post("/carte/promoteur/login", json={"identifiant": "demo"}).json()["promoteur_id"]
    c.post("/carte/promoteur/logout")
    assert c.get("/carte/promoteur/me").status_code == 401
    assert c.post("/carte/promoteur/login", json={"identifiant": "demo"}).json()["promoteur_id"] == a


def test_favourites_need_login_and_are_per_promoteur(make_client):
    c = make_client()
    assert c.get("/carte/promoteur/favoris").status_code == 401
    c.post("/carte/promoteur/login", json={"identifiant": "a"})
    c.post("/carte/promoteur/favoris", json={"type": "lot", "id": "L1"})
    c.post("/carte/promoteur/favoris", json={"type": "lot", "id": "L1"})  # idempotent
    c.post("/carte/promoteur/favoris", json={"type": "zone", "id": "Z1"})
    assert c.get("/carte/promoteur/favoris").json() == [{"type": "lot", "id": "L1", "label": None}, {"type": "zone", "id": "Z1", "label": None}]
    c.request("DELETE", "/carte/promoteur/favoris", json={"type": "lot", "id": "L1"})
    assert c.get("/carte/promoteur/favoris").json() == [{"type": "zone", "id": "Z1", "label": None}]
    c.post("/carte/promoteur/login", json={"identifiant": "b"})
    assert c.get("/carte/promoteur/favoris").json() == []
    assert c.post("/carte/promoteur/favoris", json={"type": "autre", "id": "x"}).status_code == 422


def test_confirmed_demande_is_listed_and_never_submitted(make_client):
    c = make_client()
    assert c.post("/carte/promoteur/demandes", json={"formulaire": {"lot": "1"}}).status_code == 401
    c.post("/carte/promoteur/login", json={"identifiant": "demo"})
    d = c.post("/carte/promoteur/demandes", json={"formulaire": {"lot_id": "L1", "activite": "huilerie"}}).json()
    assert d["statut"] == "confirmee_par_le_promoteur" and d["submitted"] is False
    mes = c.get("/carte/promoteur/demandes").json()
    assert len(mes) == 1 and mes[0]["formulaire"]["activite"] == "huilerie" and mes[0]["submitted"] is False


def test_confirming_the_same_demande_twice_keeps_one(make_client):
    c = make_client()
    c.post("/carte/promoteur/login", json={"identifiant": "demo"})
    f = {"lot_id": "L1", "lot": "3", "activite": "huilerie"}
    first = c.post("/carte/promoteur/demandes", json={"formulaire": f}).json()
    again = c.post("/carte/promoteur/demandes", json={"formulaire": dict(reversed(list(f.items())))}).json()  # same content, other key order
    assert again["n"] == first["n"]
    c.post("/carte/promoteur/demandes", json={"formulaire": {**f, "societe": "Olea"}})  # completed later: a new demande
    assert len(c.get("/carte/promoteur/demandes").json()) == 2
