"""The 12B gate (ADR 0002): the 12B replaces the 31B only if it reaches about 90 % of the 31B on the checked golden lines, with figures and tags at 100 %.

`python -m dalila.eval.run --json runs/31b.json` and the same on the 12B, then `python -m dalila.eval.gate runs/31b.json runs/12b.json`.
Only lines a person checked count. German and Turkish are indicative (nobody on the team reads them), so they are left out of the decision and shown apart.
"""
from __future__ import annotations

import json
import sys

RATIO = 0.90
INDICATIVE = {"de", "tr"}
DECISION_CHECKS = ("tool", "language", "script")  # what « the right answer » means here; latency depends on the machine


def _rows(rows, indicative=False):
    return [r for r in rows if r["q"].get("checked") and ((r["q"]["lang"] in INDICATIVE) == indicative)]


def quality(rows) -> float | None:
    """Share of lines where every applicable decision check passed."""
    if not rows:
        return None
    return sum(all(r["checks"].get(c) is not False for c in DECISION_CHECKS) for r in rows) / len(rows)


def rate(rows, check) -> float | None:
    vals = [r["checks"][check] for r in rows if r["checks"].get(check) is not None]
    return sum(vals) / len(vals) if vals else None


def decide(base_rows, cand_rows, ratio: float = RATIO) -> dict:
    b, c = _rows(base_rows), _rows(cand_rows)
    qb, qc = quality(b), quality(c)
    out = {"lines": len(c), "base_quality": qb, "cand_quality": qc, "ratio": (qc / qb) if qb and qc is not None else None,
           "figures": rate(c, "figures"), "tags": rate(c, "tags"),
           "indicative": {"base": quality(_rows(base_rows, True)), "cand": quality(_rows(cand_rows, True))}, "reasons": []}
    if not c or qb is None:
        out["reasons"].append("no checked golden lines to compare on")
    else:
        if out["ratio"] is None or out["ratio"] < ratio:
            out["reasons"].append(f"quality {qc:.2f} is below {ratio:.0%} of the 31B's {qb:.2f}")
        for k in ("figures", "tags"):
            if out[k] is not None and out[k] < 1.0:
                out["reasons"].append(f"{k} at {out[k]:.0%}, must be 100%")
    out["pass"] = not out["reasons"]
    return out


def main(argv=None):
    base, cand = (argv or sys.argv[1:])[:2]
    load = lambda p: json.loads(open(p, encoding="utf-8").read())["rows"]
    d = decide(load(base), load(cand))
    print(json.dumps(d, ensure_ascii=False, indent=1))
    print("GATE:", "PASS, the 12B can replace the 31B" if d["pass"] else "FAIL, keep the 31B: " + "; ".join(d["reasons"]))
    return 0 if d["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
