"""Arabic/English text normalization shared by classification and retrieval."""

from __future__ import annotations

import re
import unicodedata

TOKEN_RE = re.compile(r"[\w\u0600-\u06ff]+", re.UNICODE)
DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0670]")
TATWEEL = "\u0640"

ARABIC_STOPWORDS = {
    "في",
    "من",
    "إلى",
    "الى",
    "على",
    "عن",
    "أن",
    "ان",
    "إن",
    "ما",
    "لا",
    "لم",
    "لن",
    "هو",
    "هي",
    "نحن",
    "أنا",
    "انا",
    "مع",
    "بعد",
    "قبل",
    "عند",
    "لدى",
    "بين",
    "غير",
    "هذا",
    "هذه",
    "ذلك",
    "التي",
    "الذي",
    "كان",
    "يكون",
    "تم",
    "يتم",
    "أو",
    "او",
    "و",
}
ENGLISH_STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "to",
    "of",
    "in",
    "on",
    "for",
    "with",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "i",
    "we",
    "you",
    "our",
    "your",
    "this",
    "that",
    "it",
}
STOPWORDS = ARABIC_STOPWORDS | ENGLISH_STOPWORDS

# A deliberately small bilingual bridge for the local retrieval baseline.
# It is not a translation model; transformer embeddings replace this effect.
SYNONYMS = {
    "refund": "استرداد",
    "استرداد": "refund",
    "invoice": "فاتورة",
    "فاتورة": "invoice",
    "payment": "دفع",
    "دفع": "payment",
    "meeting": "اجتماع",
    "اجتماع": "meeting",
    "support": "دعم",
    "دعم": "support",
    "delivery": "توصيل",
    "توصيل": "delivery",
    "price": "سعر",
    "pricing": "سعر",
    "سعر": "price",
    "login": "دخول",
    "دخول": "login",
    "password": "مرور",
    "مرور": "password",
    "return": "استرجاع",
    "استرجاع": "return",
    "exchange": "استبدال",
    "استبدال": "exchange",
    "wallet": "محفظة",
    "محفظة": "wallet",
    "router": "راوتر",
    "راوتر": "router",
    "bundle": "باقة",
    "signal": "شبكة",
    "شبكة": "signal",
    "warranty": "ضمان",
    "ضمان": "warranty",
    "repair": "صيانة",
    "صيانة": "repair",
}


def normalize_text(text: str) -> str:
    """Normalize Arabic orthography while preserving the original elsewhere."""
    text = unicodedata.normalize("NFKC", text).lower().replace(TATWEEL, "")
    text = DIACRITICS_RE.sub("", text)
    replacements = {
        "إ": "ا",
        "أ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",
        "ة": "ه",
        "ؤ": "و",
        "ئ": "ي",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text


def tokenize(text: str, *, remove_stopwords: bool = True) -> list[str]:
    tokens = TOKEN_RE.findall(normalize_text(text))
    # Light definite-article stripping improves Arabic keyword matching.
    tokens = [token[2:] if token.startswith("ال") and len(token) > 4 else token for token in tokens]
    if remove_stopwords:
        tokens = [token for token in tokens if token not in STOPWORDS]
    return tokens


def expand_synonyms(tokens: list[str]) -> list[str]:
    expanded: list[str] = []
    for token in tokens:
        expanded.append(token)
        synonym = SYNONYMS.get(token)
        if synonym:
            expanded.append(normalize_text(synonym))
    return expanded


def detect_language(text: str) -> str:
    arabic = len(re.findall(r"[\u0600-\u06ff]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if arabic == 0 and latin == 0:
        return "unknown"
    if arabic and latin and min(arabic, latin) / max(arabic, latin) > 0.35:
        return "mixed"
    return "ar" if arabic > latin else "en"
