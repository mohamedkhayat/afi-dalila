"""Learning cycle. H1 stubs: canned rows with the shapes the agent de l'AFI page reads."""


def journal() -> list[dict]:
    return [{"version": 1, "what": "synonyme « 9at3a » = terrain", "why": "3 sessions", "support": 3, "source": "dump:lots",
             "date": "2026-11-28", "checks": ["support", "source", "no_figure", "ontology", "golden"], "status": "publiée"}]


def undo(version: int) -> dict:
    return {"undone": version, "active_version": max(version - 1, 0)}


def candidates() -> list[dict]:
    return [{"id": "c1", "what": "synonyme « 5edma » = service", "support": 1, "status": "rejetée", "failed_check": "support"}]


def needs() -> list[dict]:
    return [{"besoin": "attestation de non-redevance", "count": 2, "last_seen": "2026-11-28"}]


def misunderstood() -> list[dict]:
    return [{"question": "n7eb na3mel 9otta", "lang": "tn", "script": "arabizi", "count": 4}]
