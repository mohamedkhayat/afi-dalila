"""Seam 2, learning cycle: sessions in, published or rejected, undo, and the next answer."""
from dalila import learning
from dalila.agent import respond
from dalila.agent.client import FakeClient, Reply
from dalila.eval import golden
from dalila.learning import Candidate, run_cycle, store, submit
from dalila.learning.anonymise import anonymise
from dalila.ontology import find_concepts

WORD = "9otta"


def sessions(text, n, understood=False, per_session=1):
    for i in range(n):
        for j in range(per_session):
            store.log_turn(f"l{abs(hash(text)) % 9999}-{i}-{j}", f"s{i}", "tn", "arabizi", text, understood)


def synonym(**kw):
    base = dict(kind="synonym", concept="lot_generique", label=WORD, lang="aeb-Latn", source="ontologie:lot_generique", why="test")
    return Candidate(**{**base, **kw})


def test_anonymise_removes_personal_data():
    t = anonymise("ana Mohamed Ben Ali, tel +216 98 123 456, CIN 07654321, mail a.b@x.tn, RNE 1234567A")
    for leaked in ("Mohamed", "98 123 456", "07654321", "a.b@x.tn", "1234567A"):
        assert leaked not in t


def test_anonymise_arabic_names_long_numbers_and_long_names():
    t = anonymise("أنا محمد بن علي الخياري عندي مشروع، carte 4111 1111 1111 1111, my name is Jean Pierre Marie Dupont")
    for leaked in ("محمد", "الخياري", "4111", "Dupont", "Marie"):
        assert leaked not in t
    assert "مشروع" in t


def test_anonymise_lowercase_introduction_but_not_ordinary_words():
    assert "mohamed" not in anonymise("esmi mohamed ali, n7eb terrain")
    assert "Karim" not in anonymise("je suis Karim Ben Salah")
    assert anonymise("ana n7eb 9otta f korba") == "ana n7eb 9otta f korba"
    assert anonymise("je suis intéressé par un terrain") == "je suis intéressé par un terrain"


def test_three_sessions_publish_a_new_version_the_next_answer_understands():
    sessions(f"n7eb {WORD} f korba", 3)
    assert find_concepts(f"n7eb {WORD}") == []
    r = submit(synonym())
    assert r["status"] == "publiée" and r["version"] == 1
    assert "lot_generique" in find_concepts(f"n7eb {WORD}", store.extra_labels())
    e = learning.journal()[0]
    assert e["status"] == "publiée" and e["support"] == 3 and e["source"] and e["date"] and set(e["checks"]) >= {"support", "source", "no_figure", "ontology", "regression"}

    # the next call to respond understands the word: a model that follows the concept hint finds the lot
    def model(messages):
        return Reply("Je cherche un lot." if "lot_generique" in messages[0]["content"] else "Je n'ai pas compris.")
    assert respond(f"n7eb {WORD}", [], "tn", {}, client=FakeClient([model]), tools={})["message"] == "Je cherche un lot."


def test_undo_restores_previous_version_at_once():
    sessions(f"n7eb {WORD}", 3)
    v = submit(synonym())["version"]

    def model(messages):
        return Reply("compris" if "lot_generique" in messages[0]["content"] else "pas compris")
    ask = lambda: respond(f"n7eb {WORD}", [], "tn", {}, client=FakeClient([model]), tools={})["message"]
    assert ask() == "compris"
    assert learning.undo(v)["active_version"] == 0
    assert ask() == "pas compris"
    assert learning.journal()[0]["status"] == "annulée"


def test_one_session_repeating_itself_is_support_one_and_rejected_and_journaled():
    sessions(f"n7eb {WORD}", 1, per_session=10)
    r = submit(synonym())
    assert r["status"] == "rejetée" and r["failed"] == "support" and r["support"] == 1
    c = learning.candidates()[0]
    assert c["failed_check"] == "support" and learning.journal()[0]["status"] == "rejetée"
    assert find_concepts(f"n7eb {WORD}", store.extra_labels()) == []


def test_a_figure_is_rejected():
    sessions("9otta 50 DT", 3)
    assert submit(synonym(label="9otta 50 DT"))["failed"] == "no_figure"
    sessions("el 9otta ta3 10 jours", 3)
    assert submit(synonym(kind="connaissance", label="el 9otta", text="Le délai est de 10 jours.", source="https://tia.gov.tn/x"), sources=["https://tia.gov.tn/x"])["failed"] == "no_figure"


def test_no_verifiable_source_is_rejected():
    sessions(WORD, 3)
    assert submit(synonym(source=""))["failed"] == "source"
    assert submit(synonym(source="https://random.example/x"))["failed"] == "source"
    assert submit(synonym(source="ontologie:gare"))["failed"] == "source"  # source must be the concept's own


def test_connaissance_needs_a_configured_url():
    sessions("kifech el attestation", 3)
    c = Candidate("connaissance", "hypotheque", "el attestation", "fr", text="Demandez-la au guichet de l'AFI.", source="https://tia.gov.tn/x")
    assert submit(c)["failed"] == "source"
    assert submit(c, sources=["https://tia.gov.tn/x"])["status"] == "publiée"
    assert "Demandez-la" in store.knowledge_text()


def test_ambiguous_synonym_makes_the_ontology_unsafe_and_is_rejected():
    sessions("port", 3)
    r = submit(synonym(concept="gare", label="port", source="ontologie:gare"))
    assert r["failed"] == "ontology" and "port" in r["detail"]


def test_regression_on_the_test_set_is_rejected():
    sessions(WORD, 3)
    scores = iter([0.9, 0.5])  # before, after
    assert submit(synonym(), regression=lambda extra: next(scores))["failed"] == "regression"


def test_unknown_concept_is_rejected():
    sessions(WORD, 3)
    assert submit(synonym(concept="nope", source="ontologie:nope"))["failed"] in ("source", "ontology")


def test_cycle_spots_proposes_checks_and_publishes():
    sessions(f"n7eb {WORD} f korba", 3)
    sessions("n7eb zzyx", 1, per_session=3)  # one noisy session
    out = run_cycle(lambda term, turns: synonym(label=term) if term == WORD else synonym(label=term, why="poison"))
    assert out["published"] == 1 and out["rejected"] == 1
    assert {e["status"] for e in learning.journal()} == {"publiée", "rejetée"}


def test_learning_is_proven_on_the_held_out_set_per_language():
    before = golden.score(None, "heldout_arabizi.jsonl")
    sessions("kifech nechri 9otta f korba", 3)
    submit(synonym())
    after = golden.score(store.extra_labels(), "heldout_arabizi.jsonl")
    assert after["all"] > before["all"] and after["by_lang"]["tn"] > before["by_lang"]["tn"]


def test_misunderstood_lists_dialect_questions_only():
    sessions("n7eb 9otta f korba", 2)
    store.log_turn("fr1", "s9", "fr", "latin", "bonjour", False)
    q = learning.misunderstood()
    assert [x["question"] for x in q] == ["n7eb 9otta f korba"] and q[0]["count"] == 2


def test_needs_are_counted_and_anonymised():
    learning.record_need("attestation de non-redevance", "fr")
    learning.record_need("attestation de non-redevance", "fr")
    learning.record_need("appelez-moi au 98123456", "fr")
    n = learning.needs()
    assert n[0]["besoin"] == "attestation de non-redevance" and n[0]["count"] == 2
    assert all("98123456" not in x["besoin"] for x in n)


def test_respond_logs_the_turn_for_the_cycle():
    respond("n7eb 9otta", [], "tn", {"session_id": "abc"}, client=FakeClient([Reply("ok")]), tools={})
    assert store.rows("SELECT session, understood FROM turns")[0] == {"session": "abc", "understood": 0}


def test_ontology_proposer_places_a_misspelling_without_any_model():
    from dalila.learning.cycle import ontology_proposer
    from dalila.ontology import graph
    _, idx = graph()
    label, concepts = next((lab, cs) for lab, cs in sorted(idx.items()) if len(lab) >= 7 and " " not in lab and len(cs) == 1)
    typo = label[:-2] + label[-1]  # one letter dropped
    c = ontology_proposer()(typo, [{"text": typo, "script": "latin"}])
    assert c is not None and c.concept == next(iter(concepts)) and c.source == f"ontologie:{c.concept}"


def test_ontology_proposer_stays_silent_when_unsure():
    from dalila.learning.cycle import ontology_proposer
    assert ontology_proposer()("zzqxv", [{"text": "zzqxv", "script": "latin"}]) is None
