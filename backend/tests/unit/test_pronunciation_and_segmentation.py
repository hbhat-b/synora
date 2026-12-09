from __future__ import annotations

from app.services.pronunciation.engine import (
    PronunciationRule,
    apply_rules,
    render_with_phonemes,
    rules_fingerprint,
)
from app.services.tts.segmentation import estimate_seconds, segment_script

RULES = [
    PronunciationRule("Dhimath", "Dhee-math"),
    PronunciationRule("AI", "A. I.", case_sensitive=True),
    PronunciationRule("RBI", "R. B. I.", case_sensitive=True),
    PronunciationRule("UPI", "U. P. I.", case_sensitive=True),
    PronunciationRule("LLM", "L. L. M.", case_sensitive=True),
    PronunciationRule("API", "A. P. I.", case_sensitive=True),
    PronunciationRule("Dataraft", "Data raft"),
]


def test_substitutes_terms_and_keeps_display_text() -> None:
    text = "Dhimath uses AI and UPI via the RBI API."
    result = apply_rules(text, RULES, "en")
    assert result.display == text
    assert result.synthesis == "Dhee-math uses A. I. and U. P. I. via the R. B. I. A. P. I.."
    assert [item.term for item in result.replacements] == ["Dhimath", "AI", "UPI", "RBI", "API"]
    for item in result.replacements:
        assert text[item.display_start : item.display_end] == item.term
        assert result.synthesis[item.synthesis_start : item.synthesis_end] == item.spoken


def test_does_not_replace_inside_unrelated_words() -> None:
    result = apply_rules("FAIR and AIM and maid", RULES, "en")
    assert result.synthesis == "FAIR and AIM and maid"
    assert result.replacements == []


def test_case_sensitivity_is_respected() -> None:
    assert apply_rules("ai is lowercase", RULES, "en").synthesis == "ai is lowercase"
    assert apply_rules("dataraft rocks", RULES, "en").synthesis == "Data raft rocks"


def test_priority_and_length_resolve_overlaps_deterministically() -> None:
    rules = [
        PronunciationRule("New York", "Noo York", priority=0),
        PronunciationRule("New", "Nyoo", priority=0),
        PronunciationRule("York", "Yawk", priority=5),
    ]
    result = apply_rules("New York is new", rules, "en")
    assert result.synthesis == "Nyoo Yawk is Nyoo"


def test_language_scoping() -> None:
    rules = [PronunciationRule("UPI", "यू पी आई", language="hi")]
    assert apply_rules("UPI", rules, "en").synthesis == "UPI"
    assert apply_rules("UPI", rules, "hi").synthesis == "यू पी आई"


def test_indic_word_boundaries_include_combining_marks() -> None:
    rules = [PronunciationRule("कर", "kar")]
    assert apply_rules("करना", rules, "hi").synthesis == "करना"
    assert apply_rules("काम कर दो", rules, "hi").synthesis == "काम kar दो"


def test_phoneme_rendering_for_supporting_providers() -> None:
    rules = [PronunciationRule("Synora", "Synora", phonetic="sɪnˈɔːɹə")]
    normalized = apply_rules("Hello Synora.", rules, "en")
    rendered = render_with_phonemes(normalized, "[{spoken}](/{phonetic}/)")
    assert rendered == "Hello [Synora](/sɪnˈɔːɹə/)."


def test_fingerprint_is_order_independent() -> None:
    assert rules_fingerprint(RULES) == rules_fingerprint(list(reversed(RULES)))
    assert rules_fingerprint(RULES) != rules_fingerprint(RULES[:-1])


def test_segmentation_respects_paragraphs_and_abbreviations() -> None:
    script = "Dr. Rao met Mr. Iyer. They shipped v2.5 today!\n\nNext paragraph here. Done."
    segments = segment_script(script)
    assert [segment.text for segment in segments] == [
        "Dr. Rao met Mr. Iyer.",
        "They shipped v2.5 today!",
        "Next paragraph here.",
        "Done.",
    ]
    assert [segment.paragraph_index for segment in segments] == [0, 0, 1, 1]
    for segment in segments:
        assert script[segment.display_start : segment.display_end] == segment.text


def test_segmentation_handles_devanagari_danda() -> None:
    segments = segment_script("नमस्ते। आपका ऑर्डर कल पहुँच जाएगा।")
    assert [segment.text for segment in segments] == ["नमस्ते।", "आपका ऑर्डर कल पहुँच जाएगा।"]


def test_long_sentences_split_at_clause_boundaries() -> None:
    sentence = ", ".join(["this clause has several words in it"] * 20) + "."
    segments = segment_script(sentence, max_chars=120)
    assert len(segments) > 1
    assert all(len(segment.text) <= 120 for segment in segments)
    assert " ".join(segment.text for segment in segments).replace(" ,", ",") == sentence


def test_estimate_seconds() -> None:
    assert estimate_seconds(" ".join(["word"] * 150)) == 60.0
