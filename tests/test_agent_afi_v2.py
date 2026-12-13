"""Seam 2, v2 (stories 102, 103): the knowledge and needs screens call the Brain's functions; guarded like the others."""
from types import SimpleNamespace


def spy():
    calls = []
    ns = SimpleNamespace(
        journal=lambda: [], undo=lambda v: {}, candidates=lambda: [], needs=lambda: [{"besoin": "x", "count": 1, "last_seen": "t"}], misunderstood=lambda: [],
        knowledge=lambda: calls.append("knowledge") or [{"id": 3, "kind": "synonym", "concept": "projet_huilerie", "label": "maasra zit", "text": None,
                                                         "source": "ontologie", "active": True, "version": 3, "by": "Aya", "date": "2026-11-28"}],
        add_manual=lambda kind, concept, label, text, source, by: calls.append(("add", kind, concept, label, text or None, source, by)) or {"status": "publiée", "version": 4},
        set_active=lambda id, active: calls.append(("active", id, active)) or {"active_version": 4},
        restore=lambda version: calls.append(("restore", version)) or {"active_version": version},
        analyses=lambda: [{"session": "s1", "profil": "industriel", "intention": "acheter", "stade": "recherche", "sentiment": "positif",
                           "questions_sans_reponse": ["prix net ?"], "besoin": "lot 3000 m²"},
                          {"session": "s2", "profil": None, "intention": "document", "stade": "exploitation", "sentiment": "négatif",
                           "questions_sans_reponse": [], "besoin": None}],
        analyse_pending=lambda: calls.append("analyse") or {"analysed": 2},
    )
    return calls, ns


def test_knowledge_screen_routes(make_client):
    calls, ns = spy()
    c = make_client(learning=ns)
    assert c.get("/agent-afi/connaissances").json()[0]["label"] == "maasra zit"
    r = c.post("/agent-afi/connaissances", json={"kind": "synonym", "concept": "projet_huilerie", "label": "ma3sra", "text": None, "source": "ontologie", "par": "Aya"})
    assert r.json() == {"status": "publiée", "version": 4}
    assert c.post("/agent-afi/connaissances/3/actif", json={"active": False}).json() == {"active_version": 4}
    assert c.post("/agent-afi/versions/2/restaurer").json() == {"active_version": 2}
    # « ontologie » means the concept's own entry: passed raw it could only fail the source check (fixed 12/12)
    assert calls == ["knowledge", ("add", "synonym", "projet_huilerie", "ma3sra", None, "ontologie:projet_huilerie", "Aya"), ("active", 3, False), ("restore", 2)]


def test_a_manual_addition_needs_who_made_it(make_client):
    _, ns = spy()
    r = make_client(learning=ns).post("/agent-afi/connaissances", json={"kind": "synonym", "concept": "c", "label": "l", "source": "s", "par": ""})
    assert r.status_code == 422


def test_needs_screen_filters_by_intention_stage_and_sentiment(make_client):
    calls, ns = spy()
    c = make_client(learning=ns)
    assert len(c.get("/agent-afi/analyses").json()) == 2
    assert [a["session"] for a in c.get("/agent-afi/analyses", params={"sentiment": "négatif"}).json()] == ["s2"]
    assert [a["session"] for a in c.get("/agent-afi/analyses", params={"intention": "acheter", "stade": "recherche"}).json()] == ["s1"]


def test_the_new_screens_are_closed_without_the_token(make_client):
    _, ns = spy()
    c = make_client(learning=ns)
    for method, path in (("get", "/agent-afi/connaissances"), ("get", "/agent-afi/analyses"), ("post", "/agent-afi/versions/1/restaurer")):
        assert getattr(c, method)(path, headers={"X-Agent-Token": "wrong"}).status_code == 401


def test_a_manual_synonym_with_no_text_goes_through_the_real_learning_module(make_client):
    c = make_client()  # the Brain's dalila.learning, on an empty store (conftest)
    r = c.post("/agent-afi/connaissances", json={"kind": "synonym", "concept": "projet_huilerie", "label": "maasra zit", "text": None,
                                                  "source": "ontologie:projet_huilerie", "par": "Aya"})
    assert r.status_code == 200 and r.json()["status"] in ("publiée", "rejetée")
    if r.json()["status"] == "publiée":
        assert c.get("/agent-afi/connaissances").json()[0]["by"] == "Aya"
