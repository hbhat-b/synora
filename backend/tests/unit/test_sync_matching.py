from __future__ import annotations

import numpy as np

from app.services.sync.matching import assign_units, scene_confidence
from app.services.sync.timing import Span, narration_spans, plan_timing


def test_assignment_is_monotonic_and_follows_similarity() -> None:
    similarity = np.array(
        [
            [0.9, 0.1, 0.0],
            [0.8, 0.2, 0.1],
            [0.1, 0.85, 0.1],
            [0.0, 0.1, 0.9],
        ]
    )
    assert assign_units(similarity, 4, 3) == [0, 0, 1, 2]


def test_order_is_preserved_even_against_similarity() -> None:
    similarity = np.array([[0.0, 0.0, 0.95], [0.9, 0.0, 0.0]])
    path = assign_units(similarity, 2, 3)
    assert path == sorted(path)


def test_anchor_overrides_similarity() -> None:
    similarity = np.array([[0.9, 0.0], [0.9, 0.0], [0.0, 0.9]])
    assert assign_units(similarity, 3, 2, anchors={1: 1}) == [0, 1, 1]


def test_temporal_fallback_without_similarity() -> None:
    assert assign_units(None, 4, 2) == [0, 0, 1, 1]


def test_confidence_flags_ambiguity_and_missing_evidence() -> None:
    similarity = np.array([[0.8, 0.1], [0.42, 0.40]])
    results = scene_confidence(similarity, [0, 1], 2, [True, True], set())
    assert results[0].ambiguous is False and results[0].confidence > 0.6
    assert results[1].ambiguous is True
    no_text = scene_confidence(None, [0, 1], 2, [False, False], set())
    assert all(item.ambiguous and item.detail["method"] == "temporal_order" for item in no_text)
    empty = scene_confidence(similarity, [0, 0], 2, [True, True], set())
    assert empty[1].units == [] and empty[1].ambiguous


def test_timing_holds_frames_instead_of_cutting_video() -> None:
    scenes = [Span(0, 4), Span(4, 6), Span(6, 10)]
    units = [Span(0, 3), Span(3.2, 6.5), Span(7, 9)]
    narration = narration_spans(units, [0, 1, 2], 3, total=9.5)
    assert narration[1] == Span(3.2, 7.0)
    plans = plan_timing(scenes, narration)
    assert plans[1].hold_seconds == 1.8
    assert plans[1].proposed == Span(4.0, 7.8)
    assert all(plan.video.duration <= plan.proposed.duration for plan in plans)
    assert plans[0].hold_seconds == 0 and plans[2].hold_seconds == 0
