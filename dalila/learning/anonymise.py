"""Strip personal data before anything is analysed or stored for learning (BNF16): phones, CIN, RNE, emails, self-introduced names."""
import re

from dalila.agent.guards import _ARABIC_DIGITS

_PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email]"),
    (re.compile(r"(?<!\d)(?:\+?216[\s.-]?)?(?:\d[\s.-]?){8}(?!\d)"), "[tel]"),   # 8 digits, optional +216: phone or CIN
    (re.compile(r"(?<!\d)\d{7}\s?[A-Za-z](?:\s?/?\s?[A-Za-z]\s?/?\s?[A-Za-z]\s?/?\s?\d{3})?(?![\w])"), "[rne]"),
    (re.compile(r"(?<!\d)(?:\d[\s.-]?){9,}(?!\d)"), "[num]"),  # cards, IBAN, passport: any long digit run left over
    (re.compile(r"(?i)\b(?:je m'appelle|mon nom est|je suis|my name is|i am|ich heiße|ben|esmi|ismi|ana|smiti)\s+(?-i:[A-ZÀ-Ý][\wÀ-ÿ'-]+)(?:\s+(?-i:[A-ZÀ-Ý][\wÀ-ÿ'-]+)){0,3}"), "[nom]"),
    (re.compile(r"(?:[اإأآ]سمي|[اإأآ]سمى|[اإأآ]نا|[اإأآ]سمي)\s+[؀-ۿ]+(?:\s+[؀-ۿ]+){0,3}"), "[nom]"),
]


def anonymise(text: str) -> str:
    text = text.translate(_ARABIC_DIGITS)
    for pat, tag in _PATTERNS:
        text = pat.sub(tag, text)
    return text
