"""Golden-set editor: annotate a selected passage for Gemma, pick among variants, and type arabizi into Arabic-script lines."""
import json
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from dalila.eval import golden_ui as ui


@pytest.fixture
def ed(tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "SEEDS_FILE", tmp_path / "seeds.json")
    monkeypatch.setattr(ui, "GOLDEN_FILE", tmp_path / "golden.jsonl")
    return ui


def serve(monkeypatch, replies=()):
    from dalila.agent.client import FakeClient, Reply

    client = FakeClient([Reply(r) for r in replies])
    monkeypatch.setattr(ui, "model_client", lambda: client)
    monkeypatch.setattr(ui, "gpu_check", lambda: (True, "ok"))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ui.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}", client


def post(base, path, body):
    req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        return 200, json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_fixing_a_selected_passage_tells_gemma_exactly_which_words_and_why(ed, monkeypatch):
    srv, base, client = serve(monkeypatch, ["نلوج على أرض في قربة"])
    sid = ed.load()["seeds"][0]["id"]
    code, r = post(base, "/api/fix", {"seed": sid, "key": "tn_ar", "current": "نحب أرض في قربة", "problems": ["naturel"],
                                       "instruction": "on dit plutôt nlawej", "selection": {"start": 0, "end": 3}})
    srv.shutdown()
    prompt = client.calls[0][1]["content"]
    assert code == 200 and r["text"] == "نلوج على أرض في قربة"
    assert "«نحب»" in prompt and "on dit plutôt nlawej" in prompt and "ne change rien d'autre" in prompt.lower()


def test_variants_for_a_passage_come_back_as_a_list_and_nothing_is_saved(ed, monkeypatch):
    srv, base, client = serve(monkeypatch, ["1. نلوج على أرض\n2. نحوس على أرض\n- نقلب على أرض\n"])
    sid = ed.load()["seeds"][0]["id"]
    before = ed.load()["seeds"][0]["variants"]["tn_ar"]
    code, r = post(base, "/api/alternatives", {"seed": sid, "key": "tn_ar", "current": "نحب أرض", "selection": {"start": 0, "end": 3}, "instruction": ""})
    srv.shutdown()
    assert code == 200 and r["options"] == ["نلوج على أرض", "نحوس على أرض", "نقلب على أرض"]
    assert "3" in client.calls[0][1]["content"]
    assert ed.load()["seeds"][0]["variants"]["tn_ar"] == before


def test_the_lexicon_is_learned_from_lines_the_team_checked(ed, monkeypatch):
    data = ed.load()
    s = data["seeds"][0]
    s["variants"]["tn_lat"] = {"text": "n7eb ard f Korba", "status": "checked", "by": "A"}
    s["variants"]["tn_ar"] = {"text": "نحب أرض في قربة", "status": "checked", "by": "A"}
    t = data["seeds"][1]
    t["variants"]["tn_lat"] = {"text": "n7eb 9otta", "status": "draft", "by": ""}  # a draft teaches nothing
    t["variants"]["tn_ar"] = {"text": "نحب قطة", "status": "draft", "by": ""}
    ed.save(data)
    srv, base, _ = serve(monkeypatch)
    lex = json.load(urllib.request.urlopen(base + "/api/lexicon"))
    srv.shutdown()
    assert lex["n7eb"][0] == "نحب" and lex["ard"][0] == "أرض" and lex["f"][0] == "في"
    assert "9otta" not in lex


def test_the_transliteration_engine_is_served(ed, monkeypatch):
    srv, base, _ = serve(monkeypatch)
    r = urllib.request.urlopen(base + "/translit.js")
    srv.shutdown()
    assert "javascript" in r.headers["Content-Type"] and b"export function" in r.read()


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_transliteration_engine_rules():
    test = Path(__file__).resolve().parents[1] / "dalila" / "eval" / "translit.test.mjs"
    out = subprocess.run(["node", "--test", str(test)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stdout[-2000:] + out.stderr[-2000:]


def test_a_pair_whose_consonants_do_not_match_is_not_learned(ed):
    data = ed.load()
    s = data["seeds"][0]
    s["variants"]["tn_lat"] = {"text": "nlawej 3la terrain bech na3mel ard", "status": "checked", "by": "A"}
    s["variants"]["tn_ar"] = {"text": "نلوج على أرض باش نحل أرض", "status": "checked", "by": "A"}
    lex = ed.lexicon(data)
    assert lex["nlawej"] == ["نلوج"] and lex["3la"] == ["على"] and lex["bech"] == ["باش"] and lex["ard"] == ["أرض"]
    assert "terrain" not in lex and "na3mel" not in lex  # a translation or another word, not a spelling


def test_the_page_opens_with_a_query_string(ed, monkeypatch):
    srv, base, _ = serve(monkeypatch)
    body = urllib.request.urlopen(base + "/?v=2").read()
    srv.shutdown()
    assert b'id="pop"' in body and b'id="yamli"' in body
