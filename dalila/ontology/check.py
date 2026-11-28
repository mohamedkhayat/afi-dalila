"""Ontology consistency check. HermiT (through owlready2) when a JRE is present; otherwise the OWL-RL closure.

The result names its engine, so the journal says which one ran. ponytail: OWL-RL is a fallback for machines without Java, the spec names HermiT.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from rdflib import Graph


def _hermit(g: Graph) -> tuple[bool, list[str]]:
    import owlready2
    import owlready2.reasoning
    owlready2.reasoning.JAVA_MEMORY = 512  # the default 2000 MB fails on a 32-bit JVM; this ontology is tiny
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        p = Path(d) / "o.owl"
        g.serialize(p, format="xml")
        # A fresh world for each check: HermiT reasons over the whole world it is given, and owlready2's default world keeps
        # every ontology ever loaded, so one inconsistent candidate would make every later check inconsistent too.
        world = owlready2.World()
        onto = world.get_ontology("file://" + p.as_posix()).load()  # as_uri() breaks on Windows paths
        with onto:
            try:
                owlready2.sync_reasoner_hermit(world, infer_property_values=False)
            except owlready2.OwlReadyInconsistentOntologyError:
                return False, ["inconsistent (HermiT)"]
        return True, []


def _owlrl(g: Graph) -> tuple[bool, list[str]]:
    import owlrl
    work = Graph()
    for t in g:
        work.add(t)
    sem = owlrl.OWLRL_Semantics(work, False, False, False)
    sem.closure()
    sem.flush_stored_triples()
    return not sem.error_messages, list(sem.error_messages)


def check(g: Graph) -> dict:
    """{'consistent': bool, 'issues': [...], 'engine': 'hermit'|'owlrl'}"""
    if shutil.which("java"):
        try:
            ok, issues = _hermit(g)
            return {"consistent": ok, "issues": issues, "engine": "hermit"}
        except Exception as e:  # Java present but the reasoner could not run: say so, fall back
            ok, issues = _owlrl(g)
            return {"consistent": ok, "issues": issues, "engine": f"owlrl (hermit failed: {type(e).__name__})"}
    ok, issues = _owlrl(g)
    return {"consistent": ok, "issues": issues, "engine": "owlrl"}
