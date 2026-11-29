"""The answer is in the language of the question even when the conversation started in another one (seen live: derja
history pulled French questions into derja). One rewrite is asked; the rule is the one the golden set measures."""
from dalila.agent import respond
from dalila.agent.client import FakeClient, Reply

DERJA_HISTORY = [{"role": "user", "content": "نحب أرض باش نحل معصرة زيت قريب من نابل"},
                 {"role": "assistant", "content": "مرحبا، شنوة المساحة اللي تحب عليها؟"}]


def test_a_reply_in_the_wrong_language_is_rewritten_once():
    client = FakeClient([Reply("مرحبا، عندنا برشا أراضي في سوسة."), Reply("Bonjour, il y a plusieurs terrains à Sousse.")])
    r = respond("Je cherche un terrain à Sousse, quelles sont les options ?", DERJA_HISTORY, "fr", {}, client=client, tools={})
    assert r["message"].startswith("Bonjour") and len(client.calls) == 2
    assert "français" in client.calls[1][-1]["content"].lower()


def test_the_right_language_is_not_asked_again():
    client = FakeClient([Reply("Bonjour, il y a plusieurs terrains à Sousse.")])
    respond("Je cherche un terrain à Sousse, quelles sont les options ?", [], "fr", {}, client=client, tools={})
    assert len(client.calls) == 1


def test_derja_and_standard_arabic_count_as_one_family():
    client = FakeClient([Reply("مرحبا، توجد عدة أراضٍ متاحة في ولاية سوسة.")])
    respond("نحب أرض في سوسة، شنوة الحلول؟", [], "tn", {}, client=client, tools={})
    assert len(client.calls) == 1


def test_a_second_wrong_reply_is_kept_not_looped():
    client = FakeClient([Reply("مرحبا، عندنا برشا أراضي متاحة في سوسة توا."), Reply("مرحبا، عندنا برشا أراضي متاحة في سوسة توا.")])
    r = respond("I am looking for land in Sousse, what are the options?", DERJA_HISTORY, "en", {}, client=client, tools={})
    assert len(client.calls) == 2 and r["message"]


# ---- the brief's tag format: [[ZONE:id:nom]], [[LOT:id:nom]], [[CHOIX:texte]], [[PDF:url:libellé]] (BF5, contract) ---------------

def test_brief_format_tags_survive_the_guard_when_the_id_was_returned():
    from dalila.agent.guards import guard_tags
    results = [{"data": {"zones": [{"zone_id": "932112"}], "lots": [{"lot_id": "755"}], "lien": "https://afi.example/fiche.pdf"}}]
    reply = "Voir [[ZONE:932112:ZI Korba]], [[LOT:755:Lot 12]], [[PDF:https://afi.example/fiche.pdf:Fiche acquisition]] et [[CHOIX:Oui]]."
    assert guard_tags(reply, results) == reply
    assert "[[ZONE:999:Fausse]]" not in guard_tags("[[ZONE:999:Fausse]]", results)
    assert guard_tags("[[PDF:https://evil.example/x.pdf:Piège]]", results) == ""
    assert guard_tags("[[PDF:https://afi.example/fiche.pdf|Fiche]]", results) == "[[PDF:https://afi.example/fiche.pdf|Fiche]]"
