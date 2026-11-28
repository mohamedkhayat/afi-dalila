import json

from dalila.eval import gate, leakage

GOLDEN = ["Je veux un lot de 3000 m² près d'un port, le moins cher possible", "n7eb terrain f Sfax", "2x + 5 = 15 ?"]


def ex(user):
    return {"messages": [{"role": "system", "content": "prompt"}, {"role": "user", "content": user}, {"role": "assistant", "content": "ok"}], "tools": []}


def test_a_golden_question_is_never_trained_on_in_any_form():
    kept, dropped = leakage.filter_training([
        ex("Je veux un lot de 3000 m² près d'un port, le moins cher possible"),          # the question itself
        ex("Bonjour ! Je veux un lot de 3000 m² près d'un port, le moins cher possible s'il vous plaît"),  # wrapped in more text
        ex("n7eb terrain f Sfax"),                                                       # short golden line, copied
        ex("je veux un lot près d'un port, le moins cher possible"),                     # shares a 4-gram
        ex("Quelles aides propose l'APII pour un investisseur ?"),                       # unrelated: stays
        ex("n7eb terrain f Sousse"),                                                     # similar but different: stays
    ], GOLDEN)
    assert [i for i, _ in dropped] == [0, 1, 2, 3] and len(kept) == 2
    assert dict(dropped)[0] == "same_as_golden" and dict(dropped)[1] == "contains_golden"


def test_only_the_visitors_words_are_checked_not_the_system_prompt():
    kept, dropped = leakage.filter_training([{"messages": [{"role": "system", "content": GOLDEN[0]}, {"role": "user", "content": "Autre chose"}]}], GOLDEN)
    assert len(kept) == 1 and not dropped


def test_the_real_golden_file_is_loaded():
    assert len(leakage.golden_texts()) > 50


def row(lang, checked, tool=True, figures=True, tags=True, language=True, script=True):
    return {"q": {"lang": lang, "checked": checked}, "checks": {"tool": tool, "language": language, "script": script, "figures": figures, "tags": tags}}


def test_gate_passes_at_ninety_percent_with_figures_and_tags_perfect():
    base = [row("fr", True)] * 10
    cand = [row("fr", True)] * 9 + [row("fr", True, tool=False)]
    d = gate.decide(base, cand)
    assert d["pass"] and round(d["ratio"], 2) == 0.9


def test_gate_fails_below_ninety_percent():
    d = gate.decide([row("fr", True)] * 10, [row("fr", True)] * 8 + [row("fr", True, tool=False)] * 2)
    assert not d["pass"] and "below 90%" in d["reasons"][0]


def test_one_wrong_figure_or_tag_fails_the_gate_whatever_the_rest():
    base = [row("fr", True)] * 20
    assert not gate.decide(base, [row("fr", True)] * 19 + [row("fr", True, figures=False)])["pass"]
    assert not gate.decide(base, [row("fr", True)] * 19 + [row("fr", True, tags=False)])["pass"]


def test_unchecked_and_german_turkish_lines_do_not_decide():
    base = [row("fr", True)] * 5 + [row("de", True)] * 5 + [row("fr", False)] * 5
    cand = [row("fr", True)] * 5 + [row("de", True, tool=False)] * 5 + [row("fr", False, figures=False)] * 5
    d = gate.decide(base, cand)
    assert d["pass"] and d["lines"] == 5 and d["indicative"]["cand"] == 0.0


def test_no_checked_lines_is_not_a_pass():
    assert not gate.decide([row("fr", False)], [row("fr", False)])["pass"]


def test_cli_files(tmp_path):
    for n, rows in (("a.json", [row("fr", True)] * 4), ("b.json", [row("fr", True)] * 4)):
        (tmp_path / n).write_text(json.dumps({"rows": rows}), encoding="utf-8")
    assert gate.main([str(tmp_path / "a.json"), str(tmp_path / "b.json")]) == 0
