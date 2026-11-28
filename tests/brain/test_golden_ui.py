import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from dalila.eval import golden_ui as ui


@pytest.fixture
def ed(tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "SEEDS_FILE", tmp_path / "seeds.json")
    monkeypatch.setattr(ui, "GOLDEN_FILE", tmp_path / "golden.jsonl")
    return ui


def lines(ed):
    return [json.loads(l) for l in ed.GOLDEN_FILE.read_text(encoding="utf-8").splitlines()]


def test_first_run_builds_seeds_and_a_runner_file(ed):
    data = ed.load()
    assert len(data["seeds"]) >= 40 and all(set(s["variants"]) == set(ed.VARIANTS) for s in data["seeds"])
    qs = lines(ed)
    assert all({"id", "lang", "script", "intent", "question", "expect", "checked"} <= set(q) for q in qs)
    assert {"lot_search", "zone_rules", "guided_service", "fiche", "sources", "pourquoi", "contact", "out_of_scope", "injection", "poisoning"} <= {q["intent"] for q in qs}


def test_existing_golden_lines_are_kept_as_seeds(ed):
    ed.GOLDEN_FILE.write_text(json.dumps({"id": "g900", "lang": "tn", "script": "arabizi", "intent": "lot_search", "question": "n7eb terrain f Sfax",
                                          "expect": {"tool": "search_lots", "reply": ["tn", "arabizi"]}, "checked": False}) + "\n", encoding="utf-8")
    s = next(s for s in ed.load()["seeds"] if s["id"] == "g900")
    assert s["variants"]["tn_lat"] == {"text": "n7eb terrain f Sfax", "status": "draft", "by": ""} and "reply" not in s["expect"]


def test_typing_then_confirming_a_line(ed):
    sid = ed.load()["seeds"][0]["id"]
    ed.set_variant(sid, "tn_lat", "n7eb terrain f Sousse", "draft", "")
    assert ed.set_variant(sid, "tn_lat", "n7eb terrain f Sousse", "checked", "Aya")["variants"]["tn_lat"] == {"text": "n7eb terrain f Sousse", "status": "checked", "by": "Aya"}
    q = next(q for q in lines(ed) if q["id"] == f"{sid}-tn_lat")
    assert (q["lang"], q["script"], q["checked"]) == ("tn", "arabizi", True) and q["expect"]["reply"] == ["tn", "arabizi"]


def test_a_checked_line_needs_a_name_and_text(ed):
    sid = ed.load()["seeds"][0]["id"]
    for text, by in [("x", ""), ("", "Aya")]:
        with pytest.raises(ValueError):
            ed.set_variant(sid, "en", text, "checked", by)


def test_clearing_a_line_empties_it_and_removes_it_from_the_runner_file(ed):
    sid = ed.load()["seeds"][0]["id"]
    ed.set_variant(sid, "de", "Ich suche ein Grundstück", "draft", "")
    ed.set_variant(sid, "de", "", "draft", "")
    assert ed.load()["seeds"][0]["variants"]["de"]["status"] == "empty" and f"{sid}-de" not in {q["id"] for q in lines(ed)}


def test_two_people_editing_different_lines_do_not_overwrite_each_other(ed):
    sid = ed.load()["seeds"][0]["id"]
    ts = [threading.Thread(target=ed.set_variant, args=(sid, k, f"texte {k}", "checked", n)) for k, n in [("en", "A"), ("de", "B"), ("tr", "C"), ("ar", "D")]]
    [t.start() for t in ts]
    [t.join() for t in ts]
    v = ed.load()["seeds"][0]["variants"]
    assert {k: (v[k]["text"], v[k]["by"]) for k in ("en", "de", "tr", "ar")} == {"en": ("texte en", "A"), "de": ("texte de", "B"), "tr": ("texte tr", "C"), "ar": ("texte ar", "D")}


def test_new_question_and_expectation(ed):
    s = ed.add_seed("Je cherche un lot à Gabès avec accès au gaz", "lot_search", "Aya")
    assert s["variants"]["fr"]["by"] == "Aya" and s["id"] not in {x["id"] for x in ed.load()["seeds"][:-1]}
    r = ed.set_expect(s["id"], None, True, "out_of_scope")
    assert r["expect"] == {"no_tool": True, "refuse": True} and r["intent"] == "out_of_scope"


def test_http_round_trip(ed):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ui.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    data = json.load(urllib.request.urlopen(base + "/api/data"))
    assert data["stats"]["checked"] > 0 and "tn_lat" in data["variants"]
    req = urllib.request.Request(base + "/api/variant", json.dumps({"seed": data["seeds"][0]["id"], "key": "en", "text": "hello", "status": "checked", "by": "Aya"}).encode(),
                                 {"Content-Type": "application/json"})
    assert json.load(urllib.request.urlopen(req))["variants"]["en"]["by"] == "Aya"
    assert b"Jeu de test Dalila" in urllib.request.urlopen(base + "/").read()
    bad = urllib.request.Request(base + "/api/variant", b'{"seed":"nope","key":"en","status":"checked","text":"x","by":"A"}', {"Content-Type": "application/json"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(bad)
    assert e.value.code == 400
    srv.shutdown()
