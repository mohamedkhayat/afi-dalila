"""Regressions seen in the live demo (29/11): a French request read as arabizi because of a lot id, and the safe answer dumping record fields."""
from dalila.agent.lang import detect


def test_a_lot_id_with_a_letter_is_not_arabizi():
    # « 52B » once made a French request read as derja arabizi, so the answer came back in arabizi
    assert detect("Préparez ma demande pour le lot 52B de KALAA KEBIRA II") == ("fr", "latin")
    assert detect("n7eb lot 52B") == ("tn", "arabizi")

def test_the_safe_answer_shows_the_contact_text_not_the_record_fields():
    from dalila.agent.loop import _safe_answer
    tools = {"contact_afi": lambda: {"data": {"contact": {"texte": "Appelez le +216 71 124 260.", "url": "https://www.afi.nat.tn",
                                                          "source": "connaissance#26"}, "contact_configure": True, "besoin_enregistre": False},
                                     "source": "configuration AFI (contact)"}}
    out = _safe_answer("fr", tools)
    assert "Appelez le +216 71 124 260." in out and "connaissance#26" not in out and "True" not in out and "False" not in out


def test_arabizi_letters_are_not_figures_but_real_figures_still_are():
    # every derja-arabizi answer was replaced by the safe text: the guard read the 7 of « n7eb » and the 3 of « 3tini » as invented numbers
    from dalila.agent import guards
    res = [{"data": {"lot_id": "838", "numero": "52B", "surface_m2": 9630}}]
    assert guards.bad_figures("n7eb n7adherlek el demande mta3 lot 52B, 3tini esm charikatek", res) == []
    assert guards.bad_figures("Lot 52B, 9 630 m2", res) == []
    assert guards.bad_figures("3andek 4500 m2 b 90 dinar", res) == ["4500", "90"]
