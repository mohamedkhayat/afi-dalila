import pytest

from dalila.agent.client import FakeClient, Reply
from dalila.eval import golden_draft as dr
from dalila.eval import golden_ui as ui


@pytest.fixture
def ed(tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "SEEDS_FILE", tmp_path / "seeds.json")
    monkeypatch.setattr(ui, "GOLDEN_FILE", tmp_path / "golden.jsonl")
    return ui


def test_drafts_are_marked_to_verify_and_never_overwrite_a_person(ed):
    first = ed.load()["seeds"][0]["id"]
    ed.set_variant(first, "en", "Typed by a person", "checked", "Aya")
    client = FakeClient([Reply("« n7eb terrain f Sousse »")] * 3 + [lambda m: Reply("Question: Ich suche ein Grundstück")] * 20)
    out = dr.run(client, limit=4)
    v = ed.load()["seeds"][0]["variants"]
    assert out["drafted"] == 4 and v["en"] == {"text": "Typed by a person", "status": "checked", "by": "Aya"}
    assert v["tn_ar"]["status"] == "draft" and v["tn_ar"]["by"] == "" and v["tn_ar"]["text"] == "n7eb terrain f Sousse"


def test_stops_when_the_gpu_is_busy(ed):
    out = dr.run(FakeClient([Reply("x")] * 5), check_gpu=lambda: (False, "loaded: ['other']"))
    assert out["drafted"] == 0 and "busy" in out["stopped"]


def test_prompt_keeps_figures_and_names_and_asks_for_the_style():
    m = dr.prompt("Je veux un lot de 3000 m² à Korba", "tn_lat")
    assert "3000" in m[1]["content"] and "arabizi" in m[1]["content"] and "Korba" in m[0]["content"]
