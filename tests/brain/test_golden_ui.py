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


def _server(ed, monkeypatch, replies, gpu=(True, "ok")):
    from dalila.agent.client import FakeClient, Reply
    client = FakeClient([Reply(r) for r in replies])
    monkeypatch.setattr(ui, "model_client", lambda: client)
    monkeypatch.setattr(ui, "gpu_check", lambda: gpu)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ui.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}", client


def _post(base, path, body):
    req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        return 200, json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_fix_sends_the_expected_language_script_the_problems_and_the_instruction(ed, monkeypatch):
    srv, base, client = _server(ed, monkeypatch, ["n7eb 9otta f korba"])
    sid = ed.load()["seeds"][0]["id"]
    code, r = _post(base, "/api/fix", {"seed": sid, "key": "tn_lat", "current": "نحب أرض", "problems": ["ecriture", "naturel"], "instruction": "garde le mot lot"})
    srv.shutdown()
    prompt = client.calls[0][1]["content"]
    assert code == 200 and r["text"] == "n7eb 9otta f korba"
    assert "arabizi" in prompt and "AUCUNE lettre arabe" in prompt  # the script it must write in
    assert "bonne écriture" in prompt and "pas naturel" in prompt and "garde le mot lot" in prompt and "نحب أرض" in prompt
    assert ed.load()["seeds"][0]["variants"]["fr"]["text"] in prompt  # the French source


def test_fix_does_not_save_anything_a_person_must_read_and_confirm_first(ed, monkeypatch):
    srv, base, _ = _server(ed, monkeypatch, ["texte neuf"])
    sid = ed.load()["seeds"][0]["id"]
    _post(base, "/api/fix", {"seed": sid, "key": "en", "current": "", "problems": [], "instruction": ""})
    srv.shutdown()
    assert ed.load()["seeds"][0]["variants"]["en"]["status"] == "empty"


def test_translit_both_ways_and_busy_gpu_is_a_clear_503(ed, monkeypatch):
    srv, base, client = _server(ed, monkeypatch, ["نحب أرض"])
    assert _post(base, "/api/translit", {"text": "n7eb ard", "to": "arabic"})[1]["text"] == "نحب أرض"
    assert "lettres arabes" in client.calls[0][0]["content"]
    srv.shutdown()
    srv, base, _ = _server(ed, monkeypatch, ["x"], gpu=(False, "loaded: ['other']"))
    code, r = _post(base, "/api/translit", {"text": "n7eb", "to": "arabizi"})
    srv.shutdown()
    assert code == 503 and "pas disponible" in r["error"]


def test_data_endpoint_gives_the_editor_its_script_rules_and_problem_list(ed):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ui.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    d = json.load(urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/data"))
    srv.shutdown()
    assert "LATINES" in d["scriptRules"]["tn_lat"] and "ecriture" in d["problems"]


def test_an_empty_card_can_be_deleted_but_not_one_with_checked_work(ed):
    s = ed.add_seed("Question de test", "lot_search", "Aya")
    ed.set_variant(s["id"], "fr", "", "draft", "")            # the card is now completely empty
    assert ed.delete_seed(s["id"]) == {"deleted": s["id"]} and s["id"] not in {x["id"] for x in ed.load()["seeds"]}
    assert s["id"] not in {q["id"] for q in lines(ed)}
    keep = ed.load()["seeds"][0]["id"]
    with pytest.raises(ValueError):
        ed.delete_seed(keep)                                   # its French line is checked
    assert keep in {x["id"] for x in ed.load()["seeds"]}
