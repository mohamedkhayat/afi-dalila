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
