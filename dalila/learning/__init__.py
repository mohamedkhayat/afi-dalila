"""Learning cycle: the functions Product's agent de l'AFI page calls (SPEC: The two tracks).

`journal`, `undo`, `candidates`, `needs`, `misunderstood` keep the shapes of the H1 stubs.
"""
from dalila.learning import store
from dalila.learning.cycle import Candidate, run_cycle, submit, undo as _undo
from dalila.learning.store import log_turn, rate, record_need


def journal() -> list[dict]:
    """Every published, undone and rejected addition, newest first: what, why, support, source, date, checks."""
    rows = [store.entry(r, "publiée" if r["status"] == "active" else "annulée") for r in store.rows("SELECT * FROM additions")]
    rows += [store.entry(r, "rejetée") for r in store.rows("SELECT * FROM rejected")]
    return sorted(rows, key=lambda e: e["date"], reverse=True)


def undo(version: int) -> dict:
    """Restore the previous state; the next answer no longer uses the addition."""
    return _undo(version)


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


__all__ = ["journal", "undo", "candidates", "needs", "misunderstood", "log_turn", "rate", "record_need", "Candidate", "submit", "run_cycle"]
