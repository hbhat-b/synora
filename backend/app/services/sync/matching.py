"""Order-preserving assignment of replacement narration units to video scenes.

Each narration unit (a sentence of the replacement transcript) is assigned to one scene so that
scene indices never decrease. Dynamic programming maximizes semantic similarity plus a temporal
prior, while user anchors force specific units onto specific scenes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import numpy.typing as npt

TEMPORAL_WEIGHT = 0.35
AMBIGUOUS_MARGIN = 0.05
LOW_SIMILARITY = 0.30
FORBIDDEN = -1e9

Matrix = npt.NDArray[np.float64]


@dataclass
class SceneAssignment:
    scene: int
    units: list[int]
    confidence: float
    ambiguous: bool
    detail: dict[str, Any] = field(default_factory=dict)


def temporal_prior(units: int, scenes: int) -> Matrix:
    """Similarity bonus for units whose relative position matches the scene's relative position."""
    unit_pos = (np.arange(units) + 0.5) / units
    scene_pos = (np.arange(scenes) + 0.5) / scenes
    return 1.0 - np.abs(unit_pos[:, None] - scene_pos[None, :])


def assign_units(
    similarity: Matrix | None,
    units: int,
    scenes: int,
    anchors: dict[int, int] | None = None,
) -> list[int]:
    """Return the scene index for each unit; scene indices are non-decreasing."""
    if units == 0 or scenes == 0:
        return []
    prior = temporal_prior(units, scenes)
    semantic = similarity if similarity is not None else np.zeros((units, scenes))
    score = semantic + TEMPORAL_WEIGHT * prior
    for unit, scene in (anchors or {}).items():
        if 0 <= unit < units and 0 <= scene < scenes:
            mask = np.full(scenes, FORBIDDEN)
            mask[scene] = 0.0
            score[unit] = score[unit] + mask
    best = np.full((units, scenes), FORBIDDEN)
    back = np.zeros((units, scenes), dtype=int)
    best[0] = score[0]
    for unit in range(1, units):
        running_max, running_arg = FORBIDDEN, 0
        for scene in range(scenes):
            if best[unit - 1, scene] > running_max:
                running_max, running_arg = best[unit - 1, scene], scene
            best[unit, scene] = running_max + score[unit, scene]
            back[unit, scene] = running_arg
    path = [int(np.argmax(best[-1]))]
    for unit in range(units - 1, 0, -1):
        path.append(int(back[unit, path[-1]]))
    return list(reversed(path))


def scene_confidence(
    similarity: Matrix | None,
    assignment: list[int],
    scenes: int,
    scene_has_text: list[bool],
    anchored_units: set[int],
) -> list[SceneAssignment]:
    """Explainable confidence: mean similarity of a scene's units and their margin over the best
    alternative scene. Scenes without textual evidence or units are always flagged."""
    results: list[SceneAssignment] = []
    for scene in range(scenes):
        units = [index for index, value in enumerate(assignment) if value == scene]
        detail: dict[str, Any] = {
            "units": len(units),
            "anchored": any(u in anchored_units for u in units),
        }
        if not units:
            results.append(
                SceneAssignment(
                    scene,
                    [],
                    0.0,
                    True,
                    {
                        **detail,
                        "method": "none",
                        "explanation": "No replacement narration was assigned to this scene.",
                    },
                )
            )
            continue
        if similarity is None or not scene_has_text[scene]:
            detail.update(
                method="temporal_order",
                explanation=(
                    "No original narration or description for this scene; "
                    "placed by temporal order only."
                ),
            )
            results.append(SceneAssignment(scene, units, 0.25, True, detail))
            continue
        own = float(np.mean(similarity[units, scene]))
        others = (
            np.delete(similarity[units], scene, axis=1) if scenes > 1 else np.zeros((len(units), 1))
        )
        alternative = float(np.max(np.mean(others, axis=0))) if others.size else 0.0
        margin = own - alternative
        confidence = float(
            np.clip(0.5 * max(own, 0.0) + 0.5 * np.clip(margin * 4 + 0.5, 0, 1), 0, 1)
        )
        if detail["anchored"]:
            confidence = max(confidence, 0.9)
        ambiguous = not detail["anchored"] and (margin < AMBIGUOUS_MARGIN or own < LOW_SIMILARITY)
        detail.update(
            method="semantic+temporal",
            semantic_similarity=round(own, 3),
            best_alternative=round(alternative, 3),
            margin=round(margin, 3),
            explanation=(
                "confidence = 0.5 x mean cosine similarity to this scene + "
                "0.5 x normalized margin over the "
                "next best scene; anchors raise confidence to at least 0.9."
            ),
        )
        results.append(SceneAssignment(scene, units, round(confidence, 3), ambiguous, detail))
    return results
