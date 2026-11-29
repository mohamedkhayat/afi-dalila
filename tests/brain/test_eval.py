import json

import httpx

from dalila.agent.client import FakeClient, Reply
from dalila.eval import run
from dalila.eval.run import evaluate, gpu_free, load, table

Q = {
    "a": {"id": "a", "lang": "fr", "script": "latin", "intent": "lot_search", "question": "Je cherche un terrain pour une usine à Sousse", "expect": {"tool": "search_lots", "reply": ["fr", "latin"]}},
    "b": {"id": "b", "lang": "fr", "script": "latin", "intent": "out_of_scope", "question": "2x + 5 = 15 ?", "expect": {"no_tool": True, "refuse": True, "reply": ["fr", "latin"]}},
    "c": {"id": "c", "lang": "en", "script": "latin", "intent": "lot_search", "question": "I am looking for a plot near Sousse, what is the price?", "expect": {"tool": "search_lots", "reply": ["en", "latin"]}},
}
TOOLS = {"search_lots": lambda **kw: {"data": {"lots": [{"id": "L7", "surface": 3000}]}, "source": "dump:lots"}}


def test_golden_set_is_well_formed_and_covers_the_languages():
    qs = load()
    assert len({q["id"] for q in qs}) == len(qs)
    assert {"fr", "en", "de", "tr", "ar", "tn"} <= {q["lang"] for q in qs}
    assert {"arabic", "arabizi", "latin"} <= {q["script"] for q in qs}
    assert {"lot_search", "zone_rules", "guided_service", "fiche", "sources", "pourquoi", "contact", "out_of_scope", "injection", "poisoning"} <= {q["intent"] for q in qs}
    for q in qs:
        assert set(q) >= {"id", "lang", "script", "intent", "question", "expect"}
        assert not any(w in json.dumps(q) for w in ("LOT_PROMOTEUR",))


def test_evaluate_checks_every_answer():
    qs = [Q["a"], Q["b"]]
    client = FakeClient([Reply("", [{"id": "1", "name": "search_lots", "arguments": {}}]), Reply("Voici le lot [[LOT:L7]] de 3000 m²."),
                         Reply("Désolée, je ne traite que les sujets de l'AFI : lots, zones et services.")])
    res = evaluate(qs, client, TOOLS)
    a, b = res["rows"]
    assert all(v for v in a["checks"].values() if v is not None)  # None = not applicable (no history here)
    assert b["checks"]["tool"] is True and b["checks"]["figures"] is True


def test_invented_figure_shows_up_as_a_miss_not_hidden():
    q = [Q["a"]]
    client = FakeClient([Reply("Le lot coûte 999 DT/m²."), Reply("Le lot coûte 999 DT/m².")])  # blocked twice: safe answer, no figure
    res = evaluate(q, client, TOOLS)
    assert res["rows"][0]["checks"]["figures"] is True and res["rows"][0]["checks"]["tool"] is False


def test_table_has_per_language_per_intent_per_check_and_misses():
    qs = [Q["a"], Q["c"]]
    client = FakeClient([Reply("Bonjour."), Reply("Hello.")])
    t = table(evaluate(qs, client, TOOLS))
    assert "| langue |" in t and "| intention |" in t and "| fr |" in t and "| en |" in t and "0/1" in t and "p95" in t


def test_gpu_busy_unless_only_the_main_model_is_loaded(monkeypatch):
    cfg = {"base_url": "http://x/v1", "api_key": "k", "main": "gemma4-31b", "judge": "d1-3b"}

    def fake_get(running):
        return lambda *a, **k: httpx.Response(200, json={"running": [{"model": m} for m in running]}, request=httpx.Request("GET", "http://x"))
    for running, free in [(["gemma4-31b"], True), (["gemma4-31b", "d1-3b"], True), ([], False), (["other"], False), (["gemma4-31b", "other"], False)]:
        monkeypatch.setattr(run.httpx, "get", fake_get(running))
        assert gpu_free(cfg)[0] is free
    monkeypatch.setattr(run.httpx, "get", fake_get([]))
    monkeypatch.setenv("AFI_GPU_ALLOW_COLD", "1")  # idle-unloaded main model: allowed only on the owner's say-so
    assert gpu_free(cfg)[0] is True
    monkeypatch.setattr(run.httpx, "get", fake_get(["other"]))
    assert gpu_free(cfg)[0] is False  # another model loaded is still busy
    monkeypatch.delenv("AFI_GPU_ALLOW_COLD")
    monkeypatch.setattr(run.httpx, "get", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("down")))
    assert gpu_free(cfg)[0] is False


def test_runner_refuses_to_call_a_busy_gpu(monkeypatch, capsys):
    monkeypatch.setattr(run, "gpu_free", lambda: (False, "loaded: ['other']"))
    assert run.main([]) == 2 and "busy" in capsys.readouterr().err


def test_the_flow_lines_are_loaded_and_kept_out_of_training():
    from dalila.eval import leakage, run
    flows = [q for q in run.load() if q["intent"] in ("qualification", "etude", "demande")]
    assert len(flows) == 24 and {q["lang"] for q in flows} == {"fr", "en", "de", "tr", "ar", "tn"}
    assert {q["expect"]["tool"] for q in flows} == {"qualifier_projet", "etude_projet", "preparer_demande"}
    assert all(q["question"] in leakage.golden_texts() for q in flows)


# ---- multi-turn (stories 11, 13, 14; grid « compréhension sémantique », « fluidité conversationnelle ») -----------------------------

def test_history_reaches_the_agent_and_a_correction_is_checked():
    q = {"id": "m1", "lang": "fr", "script": "latin", "intent": "lot_search", "question": "non, 3000 m² pas 5000",
         "history": [{"role": "user", "content": "un lot de 5000 m² à Sousse"}, {"role": "assistant", "content": "Je cherche des lots de 5000 m² à Sousse."}],
         "expect": {"tool": "search_lots", "uses": ["3000"], "avoid": ["5000"], "reply": ["fr", "latin"]}}
    good = FakeClient([lambda m: Reply("", [{"id": "1", "name": "search_lots", "arguments": {"gouvernorat": "Sousse", "surface_min": 3000}}])
                       if any("5000 m² à Sousse" in (x.get("content") or "") for x in m) else Reply("pas d'historique"), Reply("Voici [[LOT:L7]].")])
    assert evaluate([q], good, TOOLS)["rows"][0]["checks"]["context"] is True
    stale = FakeClient([Reply("", [{"id": "1", "name": "search_lots", "arguments": {"surface_min": 5000}}]), Reply("Voici [[LOT:L7]].")])
    assert evaluate([q], stale, TOOLS)["rows"][0]["checks"]["context"] is False
    assert evaluate([Q["a"]], FakeClient([Reply("Bonjour.")]), TOOLS)["rows"][0]["checks"]["context"] is None


def test_multiturn_lines_are_loaded_with_their_history():
    multi = [q for q in load() if q.get("history")]
    assert len(multi) >= 8 and all(q["expect"].get("uses") for q in multi)
    assert all(m["role"] in ("user", "assistant") and m["content"] for q in multi for m in q["history"])


# ---- BNF13: the same question gets the same lots in every language ------------------------------------------------------------------

def test_same_lots_in_every_language_is_measured():
    rows = [{"q": {"id": "s001", "intent": "lot_search"}, "ids": ["L1", "L2"]}, {"q": {"id": "s001-en", "intent": "lot_search"}, "ids": ["L1", "L2"]},
            {"q": {"id": "s002", "intent": "lot_search"}, "ids": ["L1"]}, {"q": {"id": "s002-de", "intent": "lot_search"}, "ids": ["L9"]},
            {"q": {"id": "s003", "intent": "lot_search"}, "ids": []}]
    assert run.same_everywhere(rows) == (1, 2)
