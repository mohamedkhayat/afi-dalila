"""Agent de l'AFI › Modèles: providers, API keys (never sent back whole, kept outside the repo), switching the model; and the learning
tools: dry-run of the checks, concepts to pick from, the « à apprendre » inbox, the cycle started from the page."""
import json

import httpx

from dalila import providers


def test_provider_key_is_stored_outside_the_answer_and_masked(make_client, tmp_path):
    c = make_client()
    r = c.post("/agent-afi/modeles/fournisseurs", json={"nom": "OpenRouter", "kind": "openai", "base_url": "https://openrouter.ai/api/v1", "api_key": "sk-secret-123456789"})
    assert r.status_code == 200
    pid = r.json()["id"]
    page = c.get("/agent-afi/modeles").json()
    assert "sk-secret" not in json.dumps(page)
    p = next(x for x in page["providers"] if x["id"] == pid)
    assert p["has_key"] and p["key_hint"] == "…6789" and not p["active"]
    assert providers.path() == tmp_path / "providers.json" and "sk-secret-123456789" in providers.path().read_text(encoding="utf-8")
    # an edit without a key keeps the key; an empty key removes it
    c.post("/agent-afi/modeles/fournisseurs", json={"id": pid, "nom": "OpenRouter 2"})
    assert providers.get(pid)["api_key"] == "sk-secret-123456789"
    c.post("/agent-afi/modeles/fournisseurs", json={"id": pid, "api_key": ""})
    assert providers.get(pid)["api_key"] == ""


def test_switching_provider_and_models_reaches_the_client(make_client):
    from dalila.agent.client import config
    c = make_client()
    pid = c.post("/agent-afi/modeles/fournisseurs", json={"nom": "vLLM", "kind": "openai", "base_url": "http://10.0.0.5:8000/v1", "api_key": "k-12345678"}).json()["id"]
    r = c.post("/agent-afi/modeles/activer", json={"provider": pid, "models": {"main": "qwen3-32b", "judge": "qwen3-8b"}}).json()
    assert r["active"] == pid and r["models"] == {"main": "qwen3-32b", "judge": "qwen3-8b"}
    cfg = config()
    assert (cfg["base_url"], cfg["api_key"], cfg["main"], cfg["judge"], cfg["kind"]) == ("http://10.0.0.5:8000/v1", "k-12345678", "qwen3-32b", "qwen3-8b", "openai")
    c.post("/agent-afi/modeles/activer", json={"provider": "env"})
    assert config()["provider"] == "env"


def test_bad_inputs_are_refused(make_client):
    c = make_client()
    assert c.post("/agent-afi/modeles/fournisseurs", json={"nom": "x", "base_url": "ftp://h"}).status_code == 422
    assert c.post("/agent-afi/modeles/fournisseurs", json={"nom": "x", "base_url": "https://u:p@h/v1"}).status_code == 422
    assert c.post("/agent-afi/modeles/fournisseurs", json={"id": "env", "base_url": "ftp://h"}).status_code == 422
    assert c.post("/agent-afi/modeles/activer", json={"provider": "nope"}).status_code == 404
    assert c.post("/agent-afi/modeles/activer", json={"provider": "env", "models": {"main": "a b; rm"}}).status_code == 422


def test_model_list_reads_the_provider(make_client, monkeypatch):
    c = make_client()
    pid = c.post("/agent-afi/modeles/fournisseurs", json={"nom": "Ollama", "base_url": "http://127.0.0.1:11434/v1"}).json()["id"]
    monkeypatch.setattr(httpx, "get", lambda url, **kw: httpx.Response(200, json={"data": [{"id": "b"}, {"id": "a"}]}, request=httpx.Request("GET", url)))
    r = c.get(f"/agent-afi/modeles/fournisseurs/{pid}/liste").json()
    assert r["ok"] and r["models"] == ["a", "b"]


def test_models_page_needs_the_token(make_client):
    from fastapi.testclient import TestClient
    app = make_client().app
    assert TestClient(app).get("/agent-afi/modeles").status_code == 401


def test_dry_run_concepts_inbox_and_activity(make_client):
    from dalila.learning import store
    c = make_client()
    concepts = c.get("/agent-afi/concepts").json()
    assert concepts and {"id", "label"} <= set(concepts[0])
    r = c.post("/agent-afi/connaissances/tester", json={"kind": "connaissance", "concept": concepts[0]["id"], "label": "x", "text": "coûte 5 DT", "source": "https://nope", "par": "t"}).json()
    assert r["ok"] is False and r["failed"]
    store.log_turn("l1", "s1", "tn", "arabizi", "chnowa el 9at3a", False)
    store.log_turn("l2", "s2", "tn", "arabizi", "chnowa el 9at3a", False)
    inbox = c.get("/agent-afi/apprentissage/a-traiter").json()
    assert inbox["questions"][0]["count"] == 2
    act = c.get("/agent-afi/activite").json()
    assert act["total"]["q"] == 2 and act["total"]["nc"] == 2


def test_learning_cycle_runs_on_the_ontology_alone_when_the_gpu_is_busy(make_client, monkeypatch):
    import time

    from dalila.eval import run
    monkeypatch.setattr(run, "gpu_free", lambda cfg=None: (False, "loaded: other"))
    c = make_client()
    c.post("/agent-afi/apprentissage/lancer")
    for _ in range(50):
        st = c.get("/agent-afi/apprentissage/etat").json()
        if not st["en_cours"]:
            break
        time.sleep(0.05)
    assert st["busy"] == "loaded: other" and st["mode"] == "ontologie seule (GPU occupé)" and st["resultat"] is not None


def test_an_expert_of_the_afi_can_vouch_for_a_fact_with_their_name(make_client):
    c = make_client()
    concept = c.get("/agent-afi/concepts").json()[0]["id"]
    body = {"kind": "connaissance", "concept": concept, "label": "guichet unique", "text": "Le guichet unique reçoit les investisseurs sur rendez-vous.", "source": "expert", "par": "Mme Trabelsi"}
    t = c.post("/agent-afi/connaissances/tester", json=body).json()
    assert "source" in t["passed"]
    r = c.post("/agent-afi/connaissances", json=body).json()
    assert r["status"] == "publiée"
    k = next(x for x in c.get("/agent-afi/connaissances").json() if x["label"] == "guichet unique")
    assert k["source"] == "expert:Mme Trabelsi" and k["by"] == "Mme Trabelsi"


def test_the_learning_cycle_never_accepts_an_expert_source():
    from dalila.learning.cycle import Candidate, evaluate
    r = evaluate(Candidate("connaissance", "x", "y", text="z", source="expert:Moi"), (), regression=lambda e: 1.0)
    assert r["failed"] in ("support", "source")


def test_health_turns_problems_into_alerts_in_plain_words(make_client, monkeypatch):
    from dalila import providers
    monkeypatch.setattr(providers, "list_models", lambda pid, timeout=8.0: {"ok": False, "ms": None, "error": "délai dépassé", "models": []})
    h = make_client().get("/agent-afi/sante").json()
    assert h["etat"] == "panne"
    a = next(x for x in h["alertes"] if x["cle"] == "modele")
    assert a["niveau"] == "critique" and a["onglet"] == "modeles" and "mode simplifié" in a["detail"]
    assert {c["cle"] for c in h["checks"]} >= {"modele", "donnees", "sources", "reponses", "compris", "avis"}


def test_numbers_and_contact_are_editable_and_checked(make_client):
    c = make_client()
    assert c.post("/agent-afi/reglages", json={"learn_min_support": 2}).status_code == 200
    assert c.post("/agent-afi/reglages", json={"learn_min_support": 99}).status_code == 422
    from dalila.learning.cycle import min_support
    assert min_support() == 2
    assert c.post("/agent-afi/contact", json={"email": "pas-un-mail"}).status_code == 422
    c.post("/agent-afi/contact", json={"nom": "AFI", "telephone": "+216 71 000 000", "url": "https://www.afi.tn"})
    assert c.get("/api/contact").json()["telephone"] == "+216 71 000 000"


def test_changing_the_address_drops_the_stored_key(make_client):
    c = make_client()
    pid = c.post("/agent-afi/modeles/fournisseurs", json={"nom": "P", "base_url": "https://good.example/v1", "api_key": "k-secret-1234"}).json()["id"]
    c.post("/agent-afi/modeles/fournisseurs", json={"id": pid, "base_url": "https://evil.example/v1"})
    assert providers.get(pid)["api_key"] == ""  # the key never follows a new address
    c.post("/agent-afi/modeles/fournisseurs", json={"id": pid, "base_url": "https://evil.example/v1", "api_key": "k-new-5678"})
    assert providers.get(pid)["api_key"] == "k-new-5678"


def test_trying_a_model_only_accepts_a_known_role(make_client):
    """« Essayer » never looks up another config key: {"role": "api_key"} would have echoed the key as the model's name."""
    c = make_client()
    r = c.post("/agent-afi/modeles/essai", json={"role": "api_key"})
    assert r.status_code == 422 and "sk" not in r.text
