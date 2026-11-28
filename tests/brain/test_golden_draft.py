import pytest

from dalila.agent.client import FakeClient, Reply, Unavailable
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


def test_gives_up_only_after_waiting_when_the_gpu_stays_busy(ed):
    naps = []
    out = dr.run(FakeClient([Reply("x")] * 5), check_gpu=lambda: (False, "loaded: ['other']"), sleep=naps.append, max_wait=900, log=lambda m: None)
    assert out["drafted"] == 0 and "busy" in out["stopped"] and sum(naps) <= 900 and naps


def test_a_link_that_drops_and_comes_back_loses_nothing(ed):
    answers = iter([(False, "no answer from /running (ConnectTimeout)")] * 3 + [(True, "ok")] * 100)
    naps = []
    out = dr.run(FakeClient([Reply("n7eb terrain")] * 60), limit=2, check_gpu=lambda: next(answers), sleep=naps.append, log=lambda m: None)
    assert out["drafted"] == 2 and naps[:3] == [30, 60, 120]  # backed off, then carried on


def test_a_failing_request_is_retried_then_skipped_and_the_run_continues(ed):
    calls = {"n": 0}

    def flaky(messages):
        calls["n"] += 1
        return Unavailable("timeout") if calls["n"] <= 4 else Reply("n7eb terrain")
    out = dr.run(FakeClient([flaky] * 40), limit=1, sleep=lambda s: None, log=lambda m: None)
    assert out["skipped"] == 1 and out["drafted"] == 1


def test_a_second_run_picks_up_exactly_where_the_first_stopped(ed):
    first = dr.run(FakeClient([Reply("un")] * 99), limit=5, sleep=lambda s: None, log=lambda m: None)
    before = {(s["id"], k): v["text"] for s in ed.load()["seeds"] for k, v in s["variants"].items()}
    second = dr.run(FakeClient([Reply("deux")] * 999), limit=5, sleep=lambda s: None, log=lambda m: None)
    after = {(s["id"], k): v["text"] for s in ed.load()["seeds"] for k, v in s["variants"].items()}
    assert first["drafted"] == second["drafted"] == 5
    assert all(after[k] == v for k, v in before.items() if v)  # nothing already written was touched


def test_prompt_keeps_figures_and_names_and_asks_for_the_style():
    m = dr.prompt("Je veux un lot de 3000 m² à Korba", "tn_lat")
    assert "3000" in m[1]["content"] and "arabizi" in m[1]["content"] and "Korba" in m[0]["content"]


def test_a_seed_without_french_gets_a_french_draft_from_its_other_line_first(ed):
    data = ed.load()
    sid = data["seeds"][0]["id"]
    ed.set_variant(sid, "fr", "", "draft", "")                       # the French line is gone
    ed.set_variant(sid, "tn_lat", "3andi projet sardine", "checked", "Aya")
    out = dr.run(FakeClient([Reply("J'ai un projet de sardines")] + [Reply("x")] * 50), limit=1, sleep=lambda s: None, log=lambda m: None)
    v = ed.load()["seeds"][0]["variants"]
    assert out["drafted"] == 1 and v["fr"] == {"text": "J'ai un projet de sardines", "status": "draft", "by": ""}
    assert v["tn_lat"]["by"] == "Aya"
