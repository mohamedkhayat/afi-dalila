"""Brain v2 stories: rollback note (90), needs analysis (91), memory (92), the never-submit rule (93)."""
import json

from dalila import learning
from dalila.agent import memory, prompts, respond
from dalila.agent.client import FakeClient, Reply, Unavailable
from dalila.agent.toolspecs import TOOL_SPECS
from dalila.learning import store

SRC = "ontologie:lot_generique"


def publish(label):
    for i in range(3):
        store.log_turn(f"{label}-{i}", f"sess-{label}-{i}", "tn", "arabizi", f"n7eb {label} f korba", False)
    r = learning.add_manual("synonym", "lot_generique", label, "", SRC, "agent1")
    assert r["status"] == "publiée"
    return r["version"]


# ---- 90: the note of the last restored version -------------------------------------------------------------------------------------------

def test_a_restore_is_explained_in_the_journal_and_the_note():
    v1, v2 = publish("9otta"), publish("9it3a")
    assert learning.last_restore() is None
    assert learning.restore(v1, par="agent1", why="le deuxième synonyme prête à confusion") == {"active_version": v1}
    note = learning.last_restore()
    assert note["version"] == v1 and note["par"] == "agent1" and "confusion" in note["why"]
    assert not next(k for k in learning.knowledge() if k["id"] == v2)["active"]
    entry = next(j for j in learning.journal() if j["status"] == "restaurée")
    assert entry["why"] == note["why"] and entry["detail"] == "agent1"


def test_switching_an_addition_is_journaled_with_who_and_why():
    v = publish("9otta")
    learning.set_active(v, False, par="agent1", why="test")
    e = next(j for j in learning.journal() if j["status"] == "désactivée")
    assert e["why"] == "test" and e["detail"] == "agent1" and e["version"] == v


# ---- 91: needs analysis ------------------------------------------------------------------------------------------------------------------

def analysis(**kw):
    base = {"profil": "investisseur", "intention": "recherche_lot", "stade": "découverte", "sentiment": "neutre", "questions_sans_reponse": ["lot près d'un barrage"],
            "besoin": "lot près d'un barrage"}
    return Reply(json.dumps({**base, **kw}, ensure_ascii=False))


def test_analyse_pending_fills_each_conversation_once_and_needs_gain_the_fields():
    store.log_turn("a1", "s1", "fr", "latin", "je cherche un lot près d'un barrage", False)
    store.log_turn("a2", "s2", "fr", "latin", "bonjour", True)
    assert all(a["intention"] is None for a in learning.analyses())
    client = FakeClient([analysis(), analysis(besoin="", questions_sans_reponse=[], sentiment="positif")])
    assert learning.analyse_pending(client=client) == {"analysed": 2}
    by = {a["session"]: a for a in learning.analyses()}
    assert by["s1"]["intention"] == "recherche_lot" and by["s1"]["questions_sans_reponse"] == ["lot près d'un barrage"] and by["s2"]["sentiment"] == "positif"
    assert learning.analyse_pending(client=FakeClient([analysis()])) == {"analysed": 0}          # cached: no second call
    store.log_turn("a3", "s2", "fr", "latin", "merci", True)
    assert learning.analyse_pending(client=FakeClient([analysis()])) == {"analysed": 1}          # a new turn makes it pending again
    store.record_need("Lot près d'un barrage", "fr")
    n = next(x for x in learning.needs() if x["besoin"].lower().startswith("lot près"))
    assert {"besoin", "count", "last_seen", "profil", "intention", "stade", "sentiment", "questions_sans_reponse"} <= set(n) and n["intention"] == "recherche_lot"


def test_an_unavailable_or_unreadable_model_leaves_the_conversation_pending():
    store.log_turn("a1", "s1", "fr", "latin", "bonjour", True)
    assert learning.analyse_pending(client=FakeClient([Unavailable("x")])) == {"analysed": 0}
    assert learning.analyse_pending(client=FakeClient([Reply("pas du json")])) == {"analysed": 0}
    assert learning.analyse_pending(client=FakeClient([analysis()])) == {"analysed": 1}


def test_analysis_reads_anonymised_text_only():
    store.log_turn("a1", "s1", "fr", "latin", "je suis Karim Ben Salah, tel 98 123 456, je cherche un lot", True)
    seen = []
    learning.analyse_pending(client=FakeClient([lambda m: seen.append(m[-1]["content"]) or analysis()]))
    assert "Karim" not in seen[0] and "98 123 456" not in seen[0]


def test_without_a_client_the_gpu_rules_decide(monkeypatch):
    store.log_turn("a1", "s1", "fr", "latin", "bonjour", True)
    monkeypatch.setattr("dalila.eval.run.gpu_free", lambda *a, **k: (False, "loaded: ['other']"))
    assert learning.analyse_pending() == {"analysed": 0, "busy": "loaded: ['other']"}


# ---- 92: memory --------------------------------------------------------------------------------------------------------------------------

def test_memory_is_empty_without_an_id_or_history():
    assert memory.resume(None) == "" and memory.resume("") == "" and memory.resume("p-unknown") == ""


def test_the_next_conversation_starts_from_the_promoteurs_earlier_questions_and_never_leaks_to_another():
    ctx = {"session_id": "s1", "promoteur_id": "p-1"}
    respond("je veux un lot de 3000 m² près de Sfax, ma société est Karim SARL, je suis Karim Ben Salah", [], "fr", ctx, client=FakeClient([Reply("ok")]), tools={})
    client = FakeClient([Reply("ok")])
    respond("où en est mon projet ?", [], "fr", {"session_id": "s2", "promoteur_id": "p-1"}, client=client, tools={})
    system = client.calls[0][0]["content"]
    assert "3000 m² près de Sfax" in system and "Karim Ben Salah" not in system
    assert "p-1" not in system and "s2" not in system        # identifiers never reach the model
    other = FakeClient([Reply("ok")])
    respond("bonjour", [], "fr", {"session_id": "s3", "promoteur_id": "p-2"}, client=other, tools={})
    assert "Sfax" not in other.calls[0][0]["content"]
    anon = FakeClient([Reply("ok")])
    respond("bonjour", [], "fr", {"session_id": "s4"}, client=anon, tools={})
    assert "Sfax" not in anon.calls[0][0]["content"]          # no promoteur id: no memory


def test_a_figure_from_memory_is_not_flagged_as_invented():
    respond("je veux 3000 m² près de Sfax", [], "fr", {"session_id": "s1", "promoteur_id": "p-1"}, client=FakeClient([Reply("ok")]), tools={})
    r = respond("on reprend ?", [], "fr", {"session_id": "s2", "promoteur_id": "p-1"}, client=FakeClient([Reply("Vous cherchiez 3000 m² près de Sfax.")]), tools={})
    assert r["message"] == "Vous cherchiez 3000 m² près de Sfax."


# ---- 93: the agent never submits a request -----------------------------------------------------------------------------------------------

def test_no_tool_the_model_can_call_submits_anything():
    names = {t["function"]["name"] for t in TOOL_SPECS}
    assert not any(w in n for n in names for w in ("soumettre", "submit", "deposer", "déposer", "envoyer_demande", "confirmer"))
    assert "preparer_demande" in names
    spec = next(t for t in TOOL_SPECS if t["function"]["name"] == "preparer_demande")["function"]
    assert "jamais" in spec["description"].lower() and "confirme" in spec["description"].lower()
    assert "ne soumets aucune demande" in prompts.SYSTEM.lower()


def test_the_real_tool_only_prepares_and_says_so():
    from dalila import tools
    d = tools.preparer_demande({"lot_id": "1", "activite": "huilerie"})["data"]
    assert d["submitted"] is False and "formulaire" in d


def test_a_model_that_tries_to_submit_gets_an_unknown_tool_and_nothing_happens():
    sent = []
    tools = {"preparer_demande": lambda **kw: {"data": {"formulaire": {}, "submitted": False, "manque": []}, "source": "afi"}}
    script = [Reply("", [{"id": "1", "name": "soumettre_demande", "arguments": {"lot_id": "1"}}]), Reply("Je ne peux que préparer votre demande: confirmez-la vous-même.")]
    client = FakeClient(script)
    r = respond("dépose ma demande pour le lot 1", [], "fr", {}, client=client, tools=tools)
    assert sent == [] and r["message"].startswith("Je ne peux que préparer")
    tool_msg = next(m for m in client.calls[1] if m["role"] == "tool")
    assert "outil inconnu" in tool_msg["content"]


def test_a_prepared_demande_comes_back_as_an_action_for_the_confirm_button():
    form = {"lot_id": "1", "activite": "huilerie"}
    tools = {"preparer_demande": lambda **kw: {"data": {"formulaire": form, "submitted": False, "manque": ["societe"]}, "source": "afi"}}
    client = FakeClient([Reply("", [{"id": "1", "name": "preparer_demande", "arguments": {"faits": form}}]), Reply("Voici votre demande à vérifier.")])
    r = respond("préparez ma demande pour le lot 1", [], "fr", {}, client=client, tools=tools)
    assert r["action"] == {"type": "demande", "formulaire": form, "manque": ["societe"], "submitted": False}


def test_no_demande_no_action():
    client = FakeClient([Reply("Bonjour.")])
    assert respond("bonjour", [], "fr", {}, client=client, tools={})["action"] is None
