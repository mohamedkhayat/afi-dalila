"""Language and script detection: deterministic, no model.

lang: fr, en, ar (MSA), tn, dz, ly, de, tr.  script: arabic, latin, arabizi, mixed.
"""
import re

ARABIC = re.compile(r"[؀-ۿݐ-ݿ]")
LATIN_WORD = re.compile(r"[a-zA-ZÀ-ÿğışçöüĞİŞÇÖÜ0-9']+")
# arabizi: a digit standing for a letter inside a Latin word (n7eb, 3andi, 9at3a, 5edma)
ARABIZI_DIGIT = re.compile(r"(?i)(?:[a-z][235789]|[235789][a-z])")

# Dialect markers, Arabic script. ponytail: word lists, extend from misunderstood() as the golden set grows.
TN_AR = {"نحب", "نحبو", "باش", "برشا", "برشة", "شنوة", "شنوا", "شنية", "فما", "توا", "كيفاش", "ياسر", "هاذي", "هاذا", "موش", "مش",
         "نجم", "نجمو", "علاش", "وقتاش", "قداش", "بش", "حاجة", "عندي", "نحل", "زادة", "زادا", "ملي", "اللي", "متاع", "متاعي", "بالحق", "يعيشك",
         "وين", "حتى", "كان", "جيراني", "جيرانو", "قبل", "مشروعي"}
DZ_AR = {"راني", "واش", "بزاف", "كاش", "نتاع", "ديالي", "حنا", "تاع", "نحوس", "درك", "بصح", "واقيلا"}
LY_AR = {"نبي", "نبو", "شن", "هلبا", "باهي", "توة", "زعمة", "قداه", "وخيكم", "مازال", "امتاع"}
TN_LAT = {"n7eb", "nheb", "n7ebb", "bech", "besh", "barcha", "barsha", "chnoua", "chnowa", "famma", "fama", "taw", "tawa", "kifech", "kifeh",
          "yesser", "mouch", "mich", "najem", "nejem", "3andi", "andi", "9at3a", "9a3a", "el", "elli", "illi", "mta3", "mte3", "w", "f", "fi",
          "ena", "ana", "9bal", "jiranou", "jirani", "chkoun", "chkon", "zeda", "zada", "chwaya", "brabi", "3aychek", "ya3tik", "saha",
          "wa9tech", "9adech", "9addech", "nchri", "n7el", "nebni", "ma3sra", "ard", "terrain", "projet", "lot", "ama", "wala", "kol", "bel"}
DZ_LAT = {"rani", "wesh", "wach", "bezzaf", "bzaf", "kach", "ntaa", "nta3", "dork", "bessah", "nhawes", "hna"}
LY_LAT = {"nbi", "nebi", "shen", "chen", "halba", "bahi", "tawwa", "zaama", "gadah"}
FR = {"le", "la", "les", "un", "une", "des", "de", "du", "je", "veux", "pour", "est", "et", "dans", "sur", "avec", "quel", "quelle", "quels",
      "terrain", "zone", "prix", "combien", "près", "pres", "région", "moins", "cher", "possible", "voudrais", "cherche", "mon", "ma", "mes",
      "pas", "non", "oui", "bonjour", "merci", "comment", "où", "ou", "lot", "usine", "installer", "résume", "étapes", "acheter", "ce", "en",
      "tableau", "qui", "que", "quoi", "il", "elle", "nous", "vous", "avez", "j'ai", "c'est", "d'un", "l'usine", "me", "papier", "banque"}
EN = {"the", "a", "an", "i", "want", "to", "for", "is", "and", "in", "on", "with", "what", "which", "land", "plot", "price", "how", "much",
      "near", "cheapest", "need", "looking", "my", "of", "factory", "industrial", "where", "can", "do", "you", "hello", "please", "build"}
DE = {"der", "die", "das", "ein", "eine", "ich", "möchte", "moechte", "für", "fuer", "ist", "und", "mit", "wie", "viel", "grundstück",
      "grundstueck", "fabrik", "preis", "nahe", "suche", "brauche", "einen", "einem", "wo", "kann", "nicht", "bitte", "hallo", "industriegebiet"}
TR = {"bir", "ve", "için", "icin", "arsa", "fabrika", "istiyorum", "fiyat", "ne", "kadar", "yakın", "yakin", "nerede", "bu", "çok", "cok",
      "merhaba", "lütfen", "lutfen", "arıyorum", "ariyorum", "sanayi", "bölgesi", "bolgesi", "kurmak", "mı", "mi", "var"}
TR_CHARS = re.compile(r"[ğışĞİŞ]")
DE_CHARS = re.compile(r"[äßÄ]")


def _words(text):
    return [w.lower().strip("'") for w in LATIN_WORD.findall(text)]


def detect(text: str) -> tuple[str, str]:
    """Return (lang, script) for one message."""
    text = re.sub(r"\[\[[^\]]*\]\]", " ", text or "")  # tags and ids are not language
    n_ar = len(ARABIC.findall(text))
    words = _words(text)
    latin_words = [w for w in words if not w.isdigit()]
    n_lat = sum(len(w) for w in latin_words)
    raw = LATIN_WORD.findall(text)
    # not ids: ZONE12, lot 52B, 12a, A3B (arabizi words carry lowercase letters around the digit: 3andi, n7eb, 9at3a)
    arabizi = sum(1 for w in raw if len(w) >= 3 and ARABIZI_DIGIT.search(w) and not re.fullmatch(r"[A-Z]*\d+[A-Z]*|\d+[a-z]", w))

    if n_ar and n_lat >= 3 and n_lat >= 0.15 * (n_ar + n_lat):
        script = "mixed"
    elif n_ar:
        script = "arabic"
    elif arabizi or (derja := _score(latin_words, TN_LAT | DZ_LAT | LY_LAT, strong=True)) >= 2 or (
            derja == 1 and derja >= max(_score(latin_words, FR), _score(latin_words, EN))):
        script = "arabizi"
    else:
        script = "latin"

    if script in ("arabic", "mixed"):
        ar_words = set(re.findall(r"[؀-ۿ]+", text))
        tn, dz, ly = len(ar_words & TN_AR), len(ar_words & DZ_AR), len(ar_words & LY_AR)
        if script == "mixed" and not (tn or dz or ly):
            return "tn", script  # Arabic and French in one message: code-switching, the Tunisian way
        if max(tn, dz, ly) == 0:
            return "ar", script
        return max((tn, "tn"), (dz, "dz"), (ly, "ly"))[1], script

    if script == "arabizi":
        dz, ly = _score(latin_words, DZ_LAT), _score(latin_words, LY_LAT)
        if dz > max(ly, 0) and dz >= _score(latin_words, TN_LAT, strong=True):
            return "dz", script
        if ly > max(dz, 0) and ly >= _score(latin_words, TN_LAT, strong=True):
            return "ly", script
        return "tn", script

    if TR_CHARS.search(text):
        return "tr", script
    scores = {"fr": _score(latin_words, FR), "en": _score(latin_words, EN), "de": _score(latin_words, DE), "tr": _score(latin_words, TR)}
    if DE_CHARS.search(text):
        scores["de"] += 2
    if re.search(r"[éèêàçù]", text):
        scores["fr"] += 1
    best = max(scores, key=scores.get)
    return (best if scores[best] else "fr"), script


# words shared with French that must not count as derja evidence on their own
_SHARED = {"terrain", "projet", "lot", "el", "w", "f", "fi", "ana", "ena", "bel", "kol", "wala", "ama"}


def _score(words, lexicon, strong=False):
    return sum(1 for w in words if w in lexicon and not (strong and w in _SHARED))


REPLY_RULE = {
    ("tn", "arabizi"): "Réponds en tunisien (derja) écrit en arabizi (lettres latines et chiffres 3, 7, 9…), comme le visiteur.",
    ("tn", "arabic"): "Réponds en tunisien (derja) écrit en lettres arabes, comme le visiteur.",
    ("tn", "mixed"): "Réponds en tunisien mêlé de français, comme le visiteur : derja en lettres arabes, termes techniques en français.",
    ("dz", None): "Réponds en arabe simple, proche du dialecte algérien du visiteur, dans son écriture.",
    ("ly", None): "Réponds en arabe simple, proche du dialecte libyen du visiteur, dans son écriture.",
    ("ar", None): "Réponds en arabe standard (MSA), en lettres arabes.",
    ("fr", None): "Réponds en français.",
    ("en", None): "Answer in English.",
    ("de", None): "Antworte auf Deutsch.",
    ("tr", None): "Türkçe cevap ver.",
}


def reply_rule(lang: str, script: str) -> str:
    return REPLY_RULE.get((lang, script)) or REPLY_RULE.get((lang, None)) or REPLY_RULE[("fr", None)]
