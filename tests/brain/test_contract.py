"""Shape-only contract tests for Brain's functions. They keep passing when the real code replaces the stubs."""
import pytest

from dalila import learning
from dalila.agent import respond
from dalila.ontology import pourquoi

KEYS = {"message", "source", "action", "log_id", "tool_calls", "lang_detected", "script"}


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    monkeypatch.setenv("AFI_LLM_FAKE", "1")


def test_respond_shape():
    r = respond("n7eb terrain f Sfax", [], "fr", {})
    assert set(r) == KEYS
    assert isinstance(r["message"], str) and isinstance(r["tool_calls"], list)
    assert r["lang_detected"] in {"fr", "en", "ar", "tn", "dz", "ly", "de", "tr"}
    assert r["script"] in {"arabic", "latin", "arabizi", "mixed"}


def test_respond_uses_every_tag():
    m = respond("bonjour", [], "fr", {})["message"]
    for tag in ("[[ZONE:", "[[LOT:", "[[CHOIX:", "[[PDF:"):
        assert tag in m


def test_pourquoi_shape():
    r = pourquoi("mer", "z1")
    assert set(r) == {"data", "source"} and r["source"]


def test_learning_shapes():
    from dalila.learning import store
    for i in range(3):
        store.log_turn(f"t{i}", f"s{i}", "tn", "arabizi", "n7eb 9otta", False)
    learning.record_need("un service inconnu")
    learning.submit(learning.Candidate("synonym", "lot_generique", "9otta", "aeb-Latn", source="ontologie:lot_generique"))
    learning.submit(learning.Candidate("synonym", "lot_generique", "zzz", "aeb-Latn", source="ontologie:lot_generique"))  # rejected: support
    for fn in (learning.journal, learning.candidates, learning.needs, learning.misunderstood):
        rows = fn()
        assert isinstance(rows, list) and rows and all(isinstance(x, dict) for x in rows)
    assert {"version", "what", "why", "support", "source", "date", "checks", "status"} <= set(learning.journal()[0])
    assert {"what", "status", "failed_check"} <= set(learning.candidates()[0])
    assert {"besoin", "count"} <= set(learning.needs()[0]) and {"question", "lang", "count"} <= set(learning.misunderstood()[0])
    assert {"undone", "active_version"} <= set(learning.undo(1))


# ---- v2 contract additions (SPEC: v2 contract additions) -------------------------------------------------------------------------------

def test_guide_projet_shape():
    from dalila.ontology import guide_projet
    g = guide_projet("huilerie", "Nabeul")
    assert set(g) == {"organismes", "commodites", "incitations", "demarches", "path"}
    assert all({"label", "source"} <= set(i) for k in ("organismes", "commodites", "incitations", "demarches") for i in g[k])
    assert g["demarches"] and g["incitations"][0]["condition"] and g["organismes"]
    assert guide_projet("conserverie sardine")["path"] == guide_projet("sardine")["path"] != []
    assert guide_projet("zzz inconnu")["path"] == []


def test_rate_stores_sign_and_anonymised_comment():
    from dalila.learning import rate, store
    store.log_turn("t1", "s1", "fr", "latin", "bonjour", True)
    rate("t1", False, "réponse fausse, appelez-moi au 98 123 456")
    row = store.rows("SELECT rating, commentaire FROM turns WHERE log_id='t1'")[0]
    assert row["rating"] == -1 and "98 123 456" not in row["commentaire"]
    rate("t1", True)
    assert store.rows("SELECT rating FROM turns WHERE log_id='t1'")[0]["rating"] == 1


def test_spot_reads_only_bad_ratings():
    from dalila.learning import rate, store
    from dalila.learning.cycle import spot_terms
    for i in range(2):
        store.log_turn(f"g{i}", f"s{i}", "tn", "arabizi", "n7eb 9otta", True)
    assert spot_terms() == []
    for i in range(2):
        rate(f"g{i}", False)
    assert [w for w, _ in spot_terms()] == ["9otta"]


def test_knowledge_manual_addition_set_active_restore():
    from dalila import learning
    r = learning.add_manual("synonym", "lot_generique", "9otta", "", "ontologie:lot_generique", "agent1")
    assert r["status"] == "publiée"
    k = learning.knowledge()[0]
    assert set(k) == {"id", "kind", "concept", "label", "text", "source", "active", "version", "by", "date"} and k["by"] == "agent1" and k["active"]
    assert learning.set_active(k["id"], False) == {"active_version": 0}
    assert not learning.knowledge()[0]["active"]
    learning.set_active(k["id"], True)
    assert learning.restore(0) == {"active_version": 0}


def test_manual_addition_still_fails_a_figure():
    from dalila import learning
    r = learning.add_manual("connaissance", "lot_generique", "prix", "10 dt le m²", "https://afi.tn/x", "agent1", sources=("https://afi.tn/x",))
    assert r["status"] == "rejetée" and r["failed"] == "no_figure"


def test_analyses_and_memory_stubs():
    from dalila import learning
    from dalila.agent.memory import resume
    learning.store.log_turn("a1", "s1", "fr", "latin", "bonjour", True)
    a = learning.analyses()
    assert a and set(a[0]) == {"session", "profil", "intention", "stade", "sentiment", "questions_sans_reponse", "besoin"}
    assert set(learning.analyse_pending()) <= {"analysed", "busy"}
    assert resume("p1") == "" and isinstance(resume(None), str)


def test_etude_analyse_is_figure_guarded_and_silent_when_unavailable():
    from dalila.agent.client import FakeClient, Reply, Unavailable
    from dalila.agent.etude import analyse
    res = {"guide": {"lots": [{"surface_m2": 3000}]}}
    assert analyse({"secteur": "mer"}, res, client=FakeClient([lambda m: Reply("Le lot de 3000 m² convient.")])) == "Le lot de 3000 m² convient."
    assert analyse({"secteur": "mer"}, res, client=FakeClient([lambda m: Reply("Le lot de 9999 m² convient.")])) == ""
    class Down:
        def chat(self, *a, **k):
            return Unavailable("x")
    assert analyse({}, res, client=Down()) == ""


def test_fishing_words_reach_the_sea_secteur_and_a_missing_text_no_longer_crashes():
    from dalila.learning import Candidate
    from dalila.learning.cycle import evaluate
    from dalila.ontology import pourquoi
    assert all(pourquoi(w)["data"]["secteur"] == "mer" for w in ("pêche", "poisson", "fishing", "صيد"))
    assert evaluate(Candidate(kind="synonym", concept="lot_generique", label="9otta", text=None, source="ontologie:lot_generique"))["failed"] == "support"


def test_engines_come_from_the_settings_page_first(monkeypatch):
    from dalila import settings
    from dalila.agent.client import config
    monkeypatch.setenv("AFI_LLM_MAIN", "from-env")
    assert config()["main"] == "from-env"
    settings.set("llm_main", "from-settings")
    assert config()["main"] == "from-settings"
