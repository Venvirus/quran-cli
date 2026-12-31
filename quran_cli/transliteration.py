"""Convert common Latin-letter Quranic transliterations to Arabic search text.

This is a search convenience, not a scholarly transliteration system. It does
not create or redistribute a transliteration edition and never changes stored
Quran text. Common religious terms are handled explicitly; other words use a
conservative letter mapping.
"""
from __future__ import annotations

import re
import unicodedata


_COMMON = {
    "allah": "الله",
    "ar rahman": "الرحمن",
    "al rahman": "الرحمن",
    "arrahman": "الرحمن",
    "alrahman": "الرحمن",
    "rahman": "الرحمن",
    "ar raheem": "الرحيم",
    "al raheem": "الرحيم",
    "ar rahim": "الرحيم",
    "al rahim": "الرحيم",
    "arrahim": "الرحيم",
    "alrahim": "الرحيم",
    "rahim": "الرحيم",
    "bismillah": "بسم الله",
    "alhamdulillah": "الحمد لله",
    "subhanallah": "سبحان الله",
    "astaghfirullah": "استغفر الله",
    "inshallah": "ان شاء الله",
    "in sha allah": "ان شاء الله",
    "mashallah": "ما شاء الله",
    "masha allah": "ما شاء الله",
}

_DIGRAPHS = (
    ("kh", "خ"), ("gh", "غ"), ("sh", "ش"), ("th", "ث"),
    ("dh", "ذ"), ("aa", "ا"), ("ee", "ي"), ("ii", "ي"),
    ("oo", "و"), ("uu", "و"), ("aw", "او"), ("ay", "اي"),
)
_LETTERS = {
    "b": "ب", "t": "ت", "j": "ج", "h": "ه", "d": "د",
    "r": "ر", "z": "ز", "s": "س", "f": "ف", "q": "ق",
    "k": "ك", "l": "ل", "m": "م", "n": "ن", "w": "و",
    "y": "ي", "g": "ج", "c": "ك", "p": "ب", "v": "ف",
    "x": "كس",
}


def _plain_latin(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in text if not unicodedata.combining(char))


def _convert_word(word: str) -> str:
    if word == "al":
        return "ال"
    result = []
    index = 0
    while index < len(word):
        match = next(
            ((latin, arabic) for latin, arabic in _DIGRAPHS
             if word.startswith(latin, index)),
            None,
        )
        if match:
            latin, arabic = match
            result.append(arabic)
            index += len(latin)
            continue
        char = word[index]
        if char in _LETTERS:
            result.append(_LETTERS[char])
        elif char in "aiu":
            pass
        elif char in "0123456789":
            return ""
        else:
            return ""
        index += 1
    return "".join(result)


def transliteration_to_arabic(query: str) -> str:
    """Return FTS-safe Arabic terms for common Latin-letter transliteration."""
    plain = _plain_latin(query)
    normalized = re.sub(r"[^a-z0-9]+", " ", plain).strip()
    if not normalized:
        return ""
    if normalized in _COMMON:
        return _COMMON[normalized]
    if normalized.startswith("ar "):
        normalized = "al " + normalized[3:]
    words = [_convert_word(word) for word in normalized.split()]
    if not words or any(not word for word in words):
        return ""
    return " ".join(words)
