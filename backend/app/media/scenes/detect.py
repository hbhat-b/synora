"""Scene detection tuned for screen recordings: page changes count, cursor movement does not."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.media.ffmpeg.runner import run_ffmpeg

DEFAULT_THRESHOLD = 27.0
MIN_SCENE_SECONDS = 1.5
MOTION_SAMPLES_PER_SECOND = 2


@dataclass(frozen=True)
class DetectedScene:
    start: float
    end: float
    motion: float


def detect_scenes(
    path: Path,
    duration: float,
    fps: float,
    threshold: float = DEFAULT_THRESHOLD,
    min_seconds: float = MIN_SCENE_SECONDS,
) -> list[tuple[float, float]]:
    from scenedetect import ContentDetector, detect

    min_frames = max(1, round(min_seconds * fps))
    found = detect(str(path), ContentDetector(threshold=threshold, min_scene_len=min_frames))
    spans = [(round(start.get_seconds(), 3), round(end.get_seconds(), 3)) for start, end in found]
    if not spans:
        return [(0.0, round(duration, 3))]
    spans[-1] = (spans[-1][0], round(max(spans[-1][1], duration), 3))
    return spans


def motion_ratio(path: Path, start: float, end: float) -> float:
    """Mean fraction of pixels that change between sampled frames; low values mean static scenes."""
    import cv2
    import numpy as np

    capture = cv2.VideoCapture(str(path))
    try:
        times = np.arange(start, end, 1 / MOTION_SAMPLES_PER_SECOND)
        previous = None
        changes: list[float] = []
        for time in times:
            capture.set(cv2.CAP_PROP_POS_MSEC, float(time) * 1000)
            ok, frame = capture.read()
            if not ok:
                break
            gray = cv2.cvtColor(cv2.resize(frame, (320, 180)), cv2.COLOR_BGR2GRAY)
            if previous is not None:
                changes.append(float(np.mean(cv2.absdiff(gray, previous) > 18)))
            previous = gray
        return round(float(np.mean(changes)) if changes else 0.0, 4)
    finally:
        capture.release()


def thumbnail(path: Path, at: float, destination: Path) -> Path:
    run_ffmpeg(
        [
            "-ss",
            f"{at:.3f}",
            "-i",
            path,
            "-frames:v",
            "1",
            "-vf",
            "scale=320:-2",
            "-q:v",
            "4",
            destination,
        ],
        timeout=60,
    )
    return destination


def analyze(
    path: Path,
    duration: float,
    fps: float,
    work: Path,
    threshold: float,
    on_progress: Callable[[float], None],
) -> list[tuple[DetectedScene, Path]]:
    spans = detect_scenes(path, duration, fps, threshold)
    on_progress(0.5)
    results: list[tuple[DetectedScene, Path]] = []
    for index, (start, end) in enumerate(spans):
        image = thumbnail(
            path, start + min(0.5, (end - start) / 2), work / f"scene-{index:04d}.jpg"
        )
        results.append((DetectedScene(start, end, motion_ratio(path, start, end)), image))
        on_progress(0.5 + 0.5 * (index + 1) / len(spans))
    return results
