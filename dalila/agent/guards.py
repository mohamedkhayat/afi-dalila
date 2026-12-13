"""Tag guard and figure guard: enforced in code, not left to the prompt."""
from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation

TAG = re.compile(r"\[\[(ZONE|LOT|CHOIX|PDF):([^\]]*)\]\]")
ANY_TAG = re.compile(r"\[\[[^\]]*\]\]")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_SEP = r"[   .,]"
NUMBER = re.compile(rf"\d{{1,3}}(?:{_SEP}\d{{3}})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?")
LIST_MARKER = re.compile(r"(?m)^\s*(?:[-*•]\s*)?\d{1,2}[.)]\s")


def strip_tags(text: str) -> str:
    """Remove every [[...]] from untrusted text (tool strings, source pages)."""
    return ANY_TAG.sub("", text)


def _canon(s: str) -> Decimal | None:
    try:
        d = Decimal(s)
    except InvalidOperation:
        return None
    return d.normalize() if d != d.to_integral() else Decimal(int(d))


def numbers(text: str) -> list[set[Decimal]]:
    """Each number token in `text` as the set of its plausible values (1.234 may be 1.234 or 1234)."""
    return [alts for _, alts in _figures(text)]


def _figures(text: str) -> list[tuple[str, set[Decimal]]]:
    """(token, plausible values) for each number in `text`."""
    out = []
    text = text.translate(_ARABIC_DIGITS)
    for m in NUMBER.finditer(text):
        tok = m.group(0)
        before, after = text[m.start() - 1: m.start()], text[m.end(): m.end() + 1]
        if len(tok) == 1 and tok in "235789" and (before.isalpha() or after.isalpha()) and not before.isdigit():
            continue  # arabizi: a lone digit standing for a letter (n7eb, 3tini, 9a3ed), or a unit's exponent (m2), not a figure
        alts = set()
        grouped = re.sub(r"[   .,](?=\d{3}(?:\D|$))", "", tok)  # read separators as thousands
        for cand in (grouped, tok.replace(",", ".")):
            if re.fullmatch(r"\d+(?:\.\d+)?", cand) and (d := _canon(cand)) is not None:
                alts.add(d)
        if " " in tok or " " in tok or " " in tok:  # a space is never a decimal point
            alts = {a for a in alts if a == _canon(grouped)}
        if alts:
            out.append((tok, alts))
    return out


def _leaves(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _leaves(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _leaves(v)
    elif obj is not None:
        yield obj


def clean_result(obj):
    """Tool result with tags stripped from every string (a source page cannot plant a tag)."""
    if isinstance(obj, dict):
        return {k: clean_result(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [clean_result(v) for v in obj]
    return strip_tags(obj) if isinstance(obj, str) else obj


def allowed_numbers(results: list, extra_texts: list[str] = ()) -> set[Decimal]:
    """Every value a tool returned this turn, plus numbers the visitor themself gave."""
    ok: set[Decimal] = set()
    texts = [str(v) for r in results for v in _leaves(r)] + list(extra_texts)
    for t in texts:
        for alts in numbers(t):
            ok |= alts
    return ok


def bad_figures(reply: str, results: list, extra_texts: list[str] = ()) -> list[str]:
    """Numbers in the reply that no tool returned this turn (and the visitor did not say)."""
    body = LIST_MARKER.sub("", ANY_TAG.sub("", reply))
    ok = allowed_numbers(results, extra_texts)
    return [tok for tok, alts in _figures(body) if not (alts & ok)]


def returned_ids(results: list) -> set[str]:
    return {str(v) for r in results for v in _leaves(r) if isinstance(v, (str, int))}


def pdf_url(arg: str) -> str:
    """The link of a PDF tag: the brief's [[PDF:url:libellé]] or [[PDF:url|libellé]]. The label starts at the last « : » after the host
    that is not followed by a « / » (a port or a path never contains one there)."""
    arg = arg.split("|", 1)[0].strip()
    scheme, sep, rest = arg.partition("://")
    if sep and ":" in rest:
        head, _, label = rest.rpartition(":")
        if "/" not in label:
            return f"{scheme}://{head}".strip()
    return arg


def guard_tags(reply: str, results: list) -> str:
    """ZONE/LOT tags whose id no tool returned become their plain name (no link); PDF tags whose link no tool returned are dropped."""
    ids = returned_ids(results)

    def keep(m):
        kind, arg = m.group(1), m.group(2)
        if kind in ("ZONE", "LOT"):  # the brief's [[ZONE:id:nom]] and the short [[ZONE:id]]
            if arg.split(":", 1)[0].strip() in ids:
                return m.group(0)
            return arg.split(":", 1)[1].strip() if ":" in arg else ""  # no link without a verified id, but the sentence keeps its name
        if kind == "PDF":
            url = pdf_url(arg)
            return m.group(0) if url.startswith("https://") and url in ids else ""
        return m.group(0)

    return TAG.sub(keep, reply)


def dumps(result) -> str:
    return json.dumps(result, ensure_ascii=False, default=str)
