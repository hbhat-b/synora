"""Built-in Maya 2 Native voices and languages as documented in the upstream README."""

from __future__ import annotations

LANGUAGES = {
    "as": "Assamese",
    "bn": "Bengali",
    "en": "English",
    "gu": "Gujarati",
    "hi": "Hindi",
    "kn": "Kannada",
    "ml": "Malayalam",
    "mr": "Marathi",
    "or": "Odia",
    "pa": "Punjabi",
    "ta": "Tamil",
    "te": "Telugu",
}

_ALL = list(LANGUAGES)
_ALL_BUT_PA = [code for code in _ALL if code != "pa"]


def _voice(name: str, gender: str, style: str, trained: list[str]) -> dict[str, object]:
    return {
        "id": name,
        "name": name,
        "gender": gender,
        "description": f"{style}. Synthetic persona; trained on {', '.join(trained)}.",
        "languages": trained,
        "cloned": False,
    }


VOICE_TABLE = [
    _voice("Ahana", "female", "Bright, youthful", _ALL),
    _voice("Vaidehi", "female", "Calm, gentle", _ALL),
    _voice("Malini", "female", "Steady narrator", _ALL),
    _voice("Charvi", "female", "Energetic, upbeat", _ALL),
    _voice("Jahnavi", "female", "Warm, friendly", _ALL_BUT_PA),
    _voice("Anirban", "male", "Steady narrator", _ALL),
    _voice("Nakul", "male", "Bright, youthful", _ALL),
    _voice("Vasant", "male", "Steady narrator", _ALL_BUT_PA),
    _voice("Siddhant", "male", "Clear, professional", _ALL),
    _voice("Satvik", "male", "Warm, friendly", _ALL),
    _voice("Abhay", "male", "Natural conversational", ["en", "hi"]),
    _voice("Nivedita", "female", "Natural conversational", ["en", "hi"]),
    _voice("Ishwari", "female", "Natural conversational", ["hi"]),
    _voice("Ritvik", "male", "Natural conversational", ["hi"]),
    _voice("Vrinda", "female", "Natural conversational", ["hi"]),
    _voice("Sreekar", "male", "Natural conversational", ["en", "hi", "te"]),
    _voice("Kayal", "female", "Natural conversational", ["en", "ta"]),
    _voice("Shaunak", "male", "Natural conversational", ["en", "hi"]),
    _voice("Akshat", "male", "Natural conversational", ["en", "hi"]),
    _voice("Tanushree", "female", "Natural conversational", ["en", "hi"]),
]
