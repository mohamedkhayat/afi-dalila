import pytest

from dalila.agent.lang import detect

CASES = [
    ("n7eb terrain f Sfax", "tn", "arabizi"),
    ("3andi projet sardine", "tn", "arabizi"),
    ("عندي مشروع سردين", "tn", "arabic"),
    ("نحب أرض باش نحل معصرة زيت قريب من نابل", "tn", "arabic"),
    ("w el lot elli 9bal, chkoun jiranou ?", "tn", "arabizi"),
    ("non, 3000 m² mouch 5000", "tn", "arabizi"),
    ("عندي projet industriel في سوسة", "tn", "mixed"),
    ("Je cherche un terrain pour installer une usine dans la région de Sousse", "fr", "latin"),
    ("lot de 3000 m² près d'un port, le moins cher possible", "fr", "latin"),
    ("I am looking for an industrial plot near Sousse, what is the price?", "en", "latin"),
    ("Ich suche ein Grundstück für eine Fabrik, wie viel kostet es?", "de", "latin"),
    ("Sanayi bölgesinde fabrika için arsa arıyorum", "tr", "latin"),
    ("أريد قطعة أرض لإقامة مصنع في صفاقس", "ar", "arabic"),
    ("راني نحوس على بيرو بزاف", "dz", "arabic"),
    ("نبي أرض هلبا قريبة من الميناء", "ly", "arabic"),
]


@pytest.mark.parametrize("text,lang,script", CASES)
def test_detect(text, lang, script):
    assert detect(text) == (lang, script)


def test_empty():
    assert detect("") == ("fr", "latin")
