"""Multilingual detection and mid-call language switching for English, Tamil, and Hindi."""

from __future__ import annotations

import re

LANGUAGE_NAMES = {
    "en": "English",
    "ta": "Tamil",
    "hi": "Hindi",
}

LANGUAGE_LOCALES = {
    "en": "en-IN",
    "ta": "ta-IN",
    "hi": "hi-IN",
}

_TAMIL_RANGE = re.compile(r"[\u0B80-\u0BFF]")
_DEVANAGARI_RANGE = re.compile(r"[\u0900-\u097F]")

_TANGLISH_CUES = {
    "vanakkam", "nandri", "sollunga", "pesunga", "venum", "vilai", "thuni",
    "sattai", "kadai", "latcham", "aayiram", "enakku", "naan", "ungal",
    "tamil", "tamizh", "puriyala", "appuram", "naalai", "kaalai", "maalai",
    "pannunga", "kudunga", "vaanga", "vendaam", "illa", "aama", "seri",
    "peru", "konjam", "delivery", "order",
}

_HINGLISH_CUES = {
    "namaste", "namaskar", "dhanyawad", "shukriya", "baat", "kariye", "boliye",
    "chahiye", "chaiye", "kijiye", "kharidna", "kitna", "daam", "keemat",
    "kapde", "joota", "samajh", "nahi", "haan", "theek", "aap", "mera",
    "mujhe", "kal", "aaj", "subah", "shaam", "baje", "hindi", "bataiye",
    "hazar", "lakh", "bhejiye",
}

_SWITCH_PATTERNS: list[tuple[str, list[str]]] = [
    ("ta", [r"\btamil\b", r"\btamizh\b", r"தமிழ்", r"தமிழில்", r"தமிழ்ல", r"tamil\s*la", r"in\s+tamil"]),
    ("hi", [r"\bhindi\b", r"हिन्दी", r"हिंदी", r"hindi\s*mein", r"in\s+hindi"]),
    ("en", [r"\benglish\b", r"ஆங்கிலம்", r"இங்கிலீஷ்", r"अंग्रेजी", r"इंग्लिश", r"in\s+english"]),
]


def detect_explicit_language_switch(text: str) -> str | None:
    lowered = text.lower().strip()
    switch_verbs = (
        "speak", "talk", "switch", "change", "continue", "prefer", "use",
        "pesunga", "pesalam", "sollunga", "maathunga", "பேசு", "பேசலாம்",
        "baat", "boliye", "bolo", "bataiye", "बोलिए", "बात", "please", "la ", "mein",
    )
    for lang, patterns in _SWITCH_PATTERNS:
        for pat in patterns:
            if re.search(pat, lowered):
                if len(lowered.split()) <= 4 or any(v in lowered for v in switch_verbs):
                    return lang
    return None


def detect_language(text: str, current_language: str = "en") -> tuple[str, bool]:
    explicit = detect_explicit_language_switch(text)
    if explicit:
        return explicit, explicit != current_language
    if _TAMIL_RANGE.search(text):
        return "ta", current_language != "ta"
    if _DEVANAGARI_RANGE.search(text):
        return "hi", current_language != "hi"

    tokens = set(re.findall(r"[a-zA-Z]+", text.lower()))
    ta_hits = len(tokens & _TANGLISH_CUES)
    hi_hits = len(tokens & _HINGLISH_CUES)
    if ta_hits > hi_hits and ta_hits >= 1:
        return "ta", current_language != "ta"
    if hi_hits > ta_hits and hi_hits >= 1:
        return "hi", current_language != "hi"
    return current_language, False
