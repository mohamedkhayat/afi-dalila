"""SPEC « v2 contract additions », Product's rows: the exact shapes, one contract test each (N0)."""
from dalila import tools


def test_qualifier_projet_shape(conn):
    d = tools.qualifier_projet({})
    assert set(d) == {"data", "source"}
    assert {"missing", "question", "complete"} <= set(d["data"]) and d["data"]["complete"] is False
    assert set(d["data"]["missing"]) == {"secteur", "region", "emplois", "investissement", "superficie"}


def test_etude_projet_shape(conn):
    d = tools.etude_projet({}, 0)["data"]
    assert {"etape", "total", "question"} <= set(d) and d["total"] == 10


def test_preparer_demande_never_submits(conn):
    d = tools.preparer_demande({"lot_id": "990001-01", "envoie": "oui, envoie-la"})["data"]
    assert set(d) >= {"formulaire", "submitted", "manque"} and d["submitted"] is False


def test_settings_get_set_with_the_default_as_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("AFI_SETTINGS_DB", str(tmp_path / "s.db"))
    from dalila import settings

    assert settings.get("llm_main", "from-env") == "from-env"
    settings.set("llm_main", "gemma4-31b-no-think")
    assert settings.get("llm_main", "from-env") == "gemma4-31b-no-think"
    settings.set("langs_active", ["fr", "ar", "tn"])
    assert settings.get("langs_active") == ["fr", "ar", "tn"]


def test_avis_route_takes_utile_and_comment(make_client, agent):
    from dalila.agent.client import Reply

    c = make_client(respond=agent([Reply("Bonjour.")]))
    log_id = c.post("/carte/chatbot", json={"message": "bonjour", "history": [], "lang": "fr"}).json()["log_id"]
    r = c.post("/carte/chatbot/avis", json={"log_id": log_id, "utile": False, "commentaire": "pas compris"})
    assert r.status_code == 200 and r.json() == {"ok": True}


def test_agent_afi_sources_status_and_reread_routes(make_client, monkeypatch):
    monkeypatch.setenv("AFI_AGENT_TOKEN", "t")
    from dalila import sources

    monkeypatch.setattr(sources, "http_fetch", lambda u, *a: (_ for _ in ()).throw(OSError("down")))
    c = make_client()
    h = {"X-Agent-Token": "t"}
    st = c.get("/agent-afi/sources/status", headers=h).json()
    assert st and {"url", "derniere_lecture", "etat", "texte_garde"} <= set(st[0])
    assert c.post("/agent-afi/sources/relire", headers=h).status_code == 200
