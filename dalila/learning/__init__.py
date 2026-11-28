"""Learning cycle: the functions Product's agent de l'AFI page calls (SPEC: The two tracks).

`journal`, `undo`, `candidates`, `needs`, `misunderstood` keep the shapes of the H1 stubs.
"""
from dalila.learning import store
from dalila.learning.cycle import Candidate, restore as _restore, run_cycle, set_active as _set_active, submit, undo as _undo
from dalila.learning.store import log_turn, rate, record_need


def journal() -> list[dict]:
    """Every published, undone and rejected addition, newest first: what, why, support, source, date, checks."""
    rows = [store.entry(r, "publiée" if r["status"] == "active" else "annulée") for r in store.rows("SELECT * FROM additions")]
    rows += [store.entry(r, "rejetée") for r in store.rows("SELECT * FROM rejected")]
    return sorted(rows, key=lambda e: e["date"], reverse=True)


def undo(version: int) -> dict:
    """Restore the previous state; the next answer no longer uses the addition."""
    return _undo(version)


def knowledge() -> list[dict]:
    """Every connaissance, concept and synonym, active or not, newest first (story 89)."""
    return [{"id": r["version"], "kind": r["kind"], "concept": r["concept"], "label": r["label"], "text": r["text"], "source": r["source"],
             "active": r["status"] == "active", "version": r["version"], "by": r["par"] or "apprentissage", "date": r["ts"]}
            for r in store.rows("SELECT * FROM additions ORDER BY version DESC")]


def add_manual(kind: str, concept: str, label: str, text: str, source: str, by: str, sources=()) -> dict:
    """A person's addition: same checks as a learned one, minus the three-session support. Published or rejected, like `submit`."""
    return submit(Candidate(kind=kind, concept=concept, label=label, text=text, source=source, why=f"ajout manuel par {by}"), sources, by=by)


def set_active(id: int, active: bool) -> dict:
    return _set_active(id, active)


def restore(version: int) -> dict:
    return _restore(version)


ANALYSIS_KEYS = ("profil", "intention", "stade", "sentiment", "questions_sans_reponse", "besoin")


def analyses() -> list[dict]:
    """Per conversation: what the model made of it. Empty fields until `analyse_pending` has run (N2 fills them)."""
    return [{"session": r["session"], **dict.fromkeys(ANALYSIS_KEYS)} for r in store.rows("SELECT DISTINCT session FROM turns WHERE session != ''")]


def analyse_pending() -> dict:
    """Fill the analyses with the model, one conversation at a time, when the GPU rules allow. Stub: does nothing yet."""
    return {"analysed": 0}


def candidates() -> list[dict]:
    """Rejected candidates with the check that failed (story 78)."""
    return [store.entry(r, "rejetée") for r in store.rows("SELECT * FROM rejected ORDER BY id DESC")]


def needs() -> list[dict]:
    """Requests with no matching service or no data (BF24)."""
    return store.rows("SELECT besoin, COUNT(*) AS count, MAX(ts) AS last_seen FROM needs GROUP BY besoin ORDER BY count DESC")


def misunderstood() -> list[dict]:
    """Badly understood dialect questions (BF12)."""
    return store.rows("SELECT text AS question, lang, script, COUNT(*) AS count FROM turns WHERE understood=0 AND lang IN ('tn','dz','ly') "
                      "GROUP BY text, lang, script ORDER BY count DESC")


__all__ = ["journal", "undo", "knowledge", "add_manual", "set_active", "restore", "analyses", "analyse_pending", "candidates", "needs", "misunderstood", "log_turn", "rate", "record_need", "Candidate", "submit", "run_cycle"]
