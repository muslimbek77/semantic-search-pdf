"""Small local Uzbek domain vocabulary expansion for labor documents."""
import re
import unicodedata

_SYNONYM_GROUPS = [
    (
        ("ish haqi", "ish haqqi", "mehnat haqi", "maosh", "oylik", "daromad", "qancha pul", "pul oladi", "зарплата", "иш ҳақи", "маош", "ойлик"),
        "ish haqi oylik maosh mehnat haqi to'lov hisob-kitob to'lanadi",
        ("ish haqi", "ish haqqi", "mehnat haqi", "maosh", "maoshni", "maoshi", "maoshning", "maoshga", "oylik", "to'lov", "hisob-kitob", "hisoblash", "hisoblab", "hisoblanadi"),
    ),
    (
        ("ta'til", "taʼtil", "ta’til", "ta'tilga chiq", "dam olish", "dam oladi", "necha kun dam", "отпуск", "отдых", "ta'til kunlari"),
        "mehnat ta'tili yillik ta'til ta'til muddati ta'til kunlari dam olish huquqi",
        ("mehnat ta'tili", "yillik ta'til", "ta'til", "ta'tilga", "ta'tilni", "ta'til kunlari", "dam olish", "hordiq"),
    ),
    (
        ("ish vaqti", "kunlik ish", "kun davomida", "qancha vaqt ishlash", "smena", "рабочее время", "ish soati"),
        "ish vaqti kunlik ish davomiyligi smena ish boshlanishi ish jadvali",
        ("ish vaqti", "ish jadvali", "smena", "tanaffus", "ish soati", "ish kuni", "davomiyligi"),
    ),
    (
        ("mehnat shartnomasi", "ish shartnomasi", "shartnoma", "трудовой договор"),
        "mehnat shartnomasi ishga qabul qilish kelishuv lavozim vazifalar",
        ("mehnat shartnomasi", "shartnoma", "kelishuv", "ishga qabul", "lavozim", "vazifalar"),
    ),
    (
        ("majburiyat", "majburiyatlari", "huquqlari", "mas'uliyati", "vazifalari", "обязанности"),
        "xodim huquqlari ish beruvchi majburiyatlari vazifalari mas'uliyati",
        ("huquq", "huquqlari", "majburiyat", "majburiyatlari", "mas'uliyat", "vazifalar"),
    ),
]

def _canonical(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return text.translate(str.maketrans({"ʻ": "'", "‘": "'", "’": "'", "ʼ": "'"}))

def expand_uzbek_query(query: str) -> str:
    """Append related local domain terms when a known Uzbek intent is present.

    The original query stays first and unchanged. Expansions are used for the
    lexical candidate ranker; E5 still embeds the user's exact query.
    """
    canonical = _canonical(query)
    additions = []
    for triggers, synonyms, _ in _SYNONYM_GROUPS:
        if any(_canonical(trigger) in canonical for trigger in triggers):
            additions.append(synonyms)
    if not additions:
        return query
    return f"{query} {' '.join(dict.fromkeys(additions))}"

def highlight_terms_for_query(query: str) -> list[str]:
    """Return recognized Uzbek synonym variants to mark in retrieved passages."""
    canonical = _canonical(query)
    terms = []
    for triggers, _, highlight_terms in _SYNONYM_GROUPS:
        if any(_canonical(trigger) in canonical for trigger in triggers):
            terms.extend(highlight_terms)
    return list(dict.fromkeys(terms))

def tokenize(text: str) -> list[str]:
    """Tokenize Uzbek Latin/Cyrillic words consistently for BM25."""
    return re.findall(r"[\w]+", _canonical(text), flags=re.UNICODE)
