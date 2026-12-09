"""Deterministic pronunciation substitution that keeps display and synthesis text separate."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class PronunciationRule:
    term: str
    alias: str
    language: str = "*"
    case_sensitive: bool = False
    whole_word: bool = True
    phonetic: str | None = None
    priority: int = 0
    rule_id: str | None = None

    def sort_key(self) -> tuple[int, int, str, str]:
        return (-self.priority, -len(self.term), self.term.casefold(), self.term)


@dataclass(frozen=True)
class Replacement:
    display_start: int
    display_end: int
    synthesis_start: int
    synthesis_end: int
    term: str
    spoken: str
    phonetic: str | None
    rule_id: str | None


@dataclass
class NormalizedText:
    display: str
    synthesis: str
    replacements: list[Replacement] = field(default_factory=list)

    def replacements_json(self) -> list[dict[str, object]]:
        return [asdict(item) for item in self.replacements]


def is_word_character(character: str) -> bool:
    """Letters, digits, underscore and combining marks (needed for Indic scripts)."""
    if character.isalnum() or character == "_":
        return True
    return unicodedata.category(character).startswith("M")


def language_matches(rule_language: str, requested: str) -> bool:
    if rule_language in ("*", ""):
        return True
    rule = rule_language.lower()
    target = requested.lower()
    return target == rule or target.startswith(f"{rule}-") or rule.startswith(f"{target}-")


def _has_boundaries(text: str, start: int, end: int) -> bool:
    before_ok = start == 0 or not is_word_character(text[start - 1])
    after_ok = end == len(text) or not is_word_character(text[end])
    return before_ok and after_ok


def _find_matches(text: str, rule: PronunciationRule) -> list[tuple[int, int]]:
    if not rule.term:
        return []
    flags = 0 if rule.case_sensitive else re.IGNORECASE
    pattern = re.compile(re.escape(rule.term), flags)
    matches: list[tuple[int, int]] = []
    for match in pattern.finditer(text):
        start, end = match.span()
        if rule.whole_word and not _has_boundaries(text, start, end):
            continue
        matches.append((start, end))
    return matches


def _overlaps(span: tuple[int, int], taken: list[tuple[int, int]]) -> bool:
    return any(span[0] < other[1] and other[0] < span[1] for other in taken)


def apply_rules(text: str, rules: list[PronunciationRule], language: str) -> NormalizedText:
    """Apply rules in priority order; earlier (higher priority, longer) matches win overlaps."""
    applicable = sorted(
        (rule for rule in rules if language_matches(rule.language, language)),
        key=PronunciationRule.sort_key,
    )
    accepted: list[tuple[int, int, PronunciationRule]] = []
    taken: list[tuple[int, int]] = []
    for rule in applicable:
        for span in _find_matches(text, rule):
            if not _overlaps(span, taken):
                taken.append(span)
                accepted.append((span[0], span[1], rule))
    accepted.sort(key=lambda item: item[0])
    pieces: list[str] = []
    replacements: list[Replacement] = []
    cursor = 0
    length = 0
    for start, end, rule in accepted:
        unchanged = text[cursor:start]
        pieces.append(unchanged)
        length += len(unchanged)
        spoken = rule.alias
        pieces.append(spoken)
        replacements.append(
            Replacement(
                display_start=start,
                display_end=end,
                synthesis_start=length,
                synthesis_end=length + len(spoken),
                term=text[start:end],
                spoken=spoken,
                phonetic=rule.phonetic,
                rule_id=rule.rule_id,
            )
        )
        length += len(spoken)
        cursor = end
    pieces.append(text[cursor:])
    return NormalizedText(display=text, synthesis="".join(pieces), replacements=replacements)


def render_with_phonemes(normalized: NormalizedText, template: str) -> str:
    """Re-render synthesis text using provider phoneme markup where rules carry phonetics.

    `template` receives `{spoken}` and `{phonetic}`, e.g. Kokoro's "[{spoken}](/{phonetic}/)".
    """
    if not any(item.phonetic for item in normalized.replacements):
        return normalized.synthesis
    pieces: list[str] = []
    cursor = 0
    text = normalized.synthesis
    for item in normalized.replacements:
        pieces.append(text[cursor : item.synthesis_start])
        if item.phonetic:
            pieces.append(template.format(spoken=item.spoken, phonetic=item.phonetic))
        else:
            pieces.append(item.spoken)
        cursor = item.synthesis_end
    pieces.append(text[cursor:])
    return "".join(pieces)


def rules_fingerprint(rules: list[PronunciationRule]) -> str:
    """Stable hash of the effective rule set, used in synthesis cache keys."""
    ordered = sorted(rules, key=PronunciationRule.sort_key)
    payload = json.dumps([asdict(rule) for rule in ordered], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
