"""Turn scene/narration assignments into a timing plan that never removes video content.

When a scene's narration runs longer than the scene, the last frame is held (freeze frame).
When it is shorter, the narration simply ends early and the scene plays out in full.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass
class ScenePlan:
    scene: int
    video: Span
    narration: Span | None
    proposed: Span
    hold_seconds: float
    narration_offset: float


def narration_spans(
    unit_spans: list[Span], assignment: list[int], scenes: int, total: float
) -> list[Span | None]:
    """Contiguous narration ranges per scene: from its first unit to the next scene's first unit."""
    firsts: dict[int, float] = {}
    for unit, scene in enumerate(assignment):
        firsts.setdefault(scene, unit_spans[unit].start)
    ordered = sorted(firsts)
    spans: list[Span | None] = [None] * scenes
    for position, scene in enumerate(ordered):
        start = 0.0 if position == 0 else firsts[scene]
        end = firsts[ordered[position + 1]] if position + 1 < len(ordered) else total
        spans[scene] = Span(round(start, 3), round(end, 3))
    return spans


def plan_timing(
    scene_spans: list[Span], narration: list[Span | None], max_hold: float = 30.0
) -> list[ScenePlan]:
    plans: list[ScenePlan] = []
    cursor = 0.0
    for index, video in enumerate(scene_spans):
        span = narration[index]
        needed = span.duration if span else 0.0
        hold = min(max(0.0, needed - video.duration), max_hold)
        length = video.duration + hold
        plans.append(
            ScenePlan(
                index,
                video,
                span,
                Span(round(cursor, 3), round(cursor + length, 3)),
                round(hold, 3),
                0.0,
            )
        )
        cursor += length
    return plans
