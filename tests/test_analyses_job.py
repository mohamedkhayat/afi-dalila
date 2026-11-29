"""« Analyser les nouvelles conversations » runs in the background, one conversation at a time (Brain's analyse_pending checks the GPU each
time), and the agent de l'AFI follows it: done / total, the GPU busy, a conversation the model could not read. The click returns at once."""
import time
from types import SimpleNamespace

H = {"X-Agent-Token": "test-token"}


def learning(results, pending=3):
    calls = []

    def analyse_pending(client=None, limit=None):
        calls.append(limit)
        time.sleep(0.01)
        return results.pop(0) if results else {"analysed": 0}

    rows = [{"session": f"s{i}", "profil": None, "intention": None, "stade": None, "sentiment": None, "besoin": None, "questions_sans_reponse": None}
            for i in range(pending)]
    return SimpleNamespace(analyse_pending=analyse_pending, analyses=lambda: rows), calls


def wait(c):
    for _ in range(200):
        st = c.get("/agent-afi/analyses/etat", headers=H).json()
        if not st["en_cours"]:
            return st
        time.sleep(0.02)
    raise AssertionError("still running")


def test_the_analysis_runs_in_the_background_one_conversation_at_a_time(make_client):
    ns, calls = learning([{"analysed": 1}, {"analysed": 1}, {"analysed": 1}])
    c = make_client(learning=ns)
    r = c.post("/agent-afi/analyses/lancer", headers=H).json()
    assert r["en_cours"] is True and r["total"] == 3
    st = wait(c)
    assert st["faites"] == 3 and st["busy"] is None and st["non_lues"] == 0 and set(calls) == {1}


def test_a_busy_gpu_stops_the_analysis_and_says_why(make_client):
    ns, _ = learning([{"analysed": 1}, {"analysed": 0, "busy": "loaded: ['dalila-12b']"}])
    c = make_client(learning=ns)
    c.post("/agent-afi/analyses/lancer", headers=H)
    st = wait(c)
    assert st["faites"] == 1 and "dalila-12b" in st["busy"]


def test_a_conversation_the_model_could_not_read_is_counted(make_client):
    ns, _ = learning([{"analysed": 1}, {"analysed": 0}])
    c = make_client(learning=ns)
    c.post("/agent-afi/analyses/lancer", headers=H)
    st = wait(c)
    assert st["faites"] == 1 and st["non_lues"] == 2


def test_the_status_is_behind_the_agent_token(make_client):
    assert make_client().get("/agent-afi/analyses/etat", headers={"X-Agent-Token": "wrong"}).status_code == 401
