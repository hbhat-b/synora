"""Steps of the narration-to-video mapping job, kept separate from persistence."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.providers.embeddings.local import get_embedder
from app.providers.stt.base import TranscriptionOptions
from app.providers.stt.registry import get_stt_provider
from app.services.sync.matching import SceneAssignment, assign_units, scene_confidence
from app.services.sync.timing import ScenePlan, Span, narration_spans, plan_timing


@dataclass(frozen=True)
class TimedText:
    start: float
    end: float
    text: str


@dataclass
class MappingResult:
    assignments: list[SceneAssignment]
    plans: list[ScenePlan]
    scene_texts: list[str]
    semantic: bool
    notes: list[str]


def transcribe(
    model_id: str, audio: Path, language: str | None, progress: Any, cancelled: Any
) -> list[TimedText]:
    result = get_stt_provider(model_id).transcribe(
        audio, TranscriptionOptions(language=language, word_timestamps=False), progress, cancelled
    )
    return [TimedText(s.start, s.end, s.text) for s in result.segments if s.text.strip()]


def scene_texts(
    scenes: list[Span], original: list[TimedText], descriptions: dict[int, str]
) -> list[str]:
    """Original narration overlapping each scene (by segment midpoint) plus user descriptions."""
    texts: list[list[str]] = [[] for _ in scenes]
    for segment in original:
        middle = (segment.start + segment.end) / 2
        for index, scene in enumerate(scenes):
            if scene.start <= middle < scene.end or (
                index == len(scenes) - 1 and middle >= scene.start
            ):
                texts[index].append(segment.text)
                break
    return [" ".join([*texts[i], descriptions.get(i, "")]).strip() for i in range(len(scenes))]


def anchor_units(units: list[TimedText], anchors: list[dict[str, Any]]) -> dict[int, int]:
    mapped: dict[int, int] = {}
    for anchor in anchors:
        time = float(anchor["narration_seconds"])
        index = next((i for i, u in enumerate(units) if u.start <= time < u.end), None)
        if index is None and units:
            index = min(range(len(units)), key=lambda i: abs(units[i].start - time))
        if index is not None:
            mapped[index] = int(anchor["scene"])
    return mapped


def map_narration(
    scenes: list[Span],
    original: list[TimedText],
    replacement: list[TimedText],
    replacement_total: float,
    descriptions: dict[int, str],
    anchors: list[dict[str, Any]],
) -> MappingResult:
    notes: list[str] = []
    texts = scene_texts(scenes, original, descriptions)
    has_text = [bool(text) for text in texts]
    embedder = get_embedder()
    similarity = None
    if any(has_text) and replacement and embedder.available:
        matrix = embedder.similarity([u.text for u in replacement], [t or " " for t in texts])
        for column, present in enumerate(has_text):
            if not present:
                matrix[:, column] = 0.0
        similarity = matrix
    elif not embedder.available:
        notes.append(
            "Semantic matching unavailable: embedding model not installed; using temporal order."
        )
    elif not any(has_text):
        notes.append(
            "No original narration or scene descriptions; mapping uses temporal order only."
        )
    if not original:
        notes.append("The source video has no transcribable original narration.")
    anchored = anchor_units(replacement, anchors)
    assignment = assign_units(similarity, len(replacement), len(scenes), anchored)
    assignments = scene_confidence(similarity, assignment, len(scenes), has_text, set(anchored))
    spans = narration_spans(
        [Span(u.start, u.end) for u in replacement], assignment, len(scenes), replacement_total
    )
    return MappingResult(
        assignments, plan_timing(scenes, spans), texts, similarity is not None, notes
    )
