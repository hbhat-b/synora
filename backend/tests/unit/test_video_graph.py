from __future__ import annotations

import uuid
from pathlib import Path

import pytest

from app.media.video.graph import SourceMedia, build_render_graph, fit_within
from app.schemas.timeline import TimelineDocument

VIDEO, NARRATION = str(uuid.uuid4()), str(uuid.uuid4())
SOURCES = {
    VIDEO: SourceMedia(Path("/media/video.mp4"), has_audio=True, has_video=True),
    NARRATION: SourceMedia(Path("/media/narration.wav"), has_audio=True, has_video=False),
}


def _document(**overrides: object) -> TimelineDocument:
    tracks = [
        {
            "id": "video",
            "kind": "video",
            "name": "V",
            "clips": [
                {
                    "type": "media",
                    "id": "c1",
                    "asset_id": VIDEO,
                    "source_start": 0,
                    "source_end": 4,
                    "timeline_start": 0,
                    "hold_seconds": 1.5,
                },
                {
                    "type": "media",
                    "id": "c2",
                    "asset_id": VIDEO,
                    "source_start": 6,
                    "source_end": 8,
                    "timeline_start": 7,
                },
            ],
        },
        {
            "id": "original_audio",
            "kind": "original_audio",
            "name": "A",
            "muted": True,
            "clips": [
                {
                    "type": "media",
                    "id": "a1",
                    "asset_id": VIDEO,
                    "source_start": 0,
                    "source_end": 4,
                    "timeline_start": 0,
                },
            ],
        },
        {
            "id": "narration",
            "kind": "narration",
            "name": "N",
            "clips": [
                {
                    "type": "media",
                    "id": "n1",
                    "asset_id": NARRATION,
                    "source_start": 0,
                    "source_end": 5,
                    "timeline_start": 0.5,
                },
            ],
        },
        {
            "id": "text",
            "kind": "text_overlay",
            "name": "T",
            "clips": [
                {
                    "type": "text",
                    "id": "t1",
                    "text": 'It\'s 50% off: "quoted"',
                    "timeline_start": 1,
                    "duration": 2,
                },
            ],
        },
    ]
    return TimelineDocument.model_validate(
        {"width": 1280, "height": 720, "fps": 25, "tracks": tracks, **overrides}
    )


def test_graph_fills_gaps_holds_frames_and_preserves_aspect() -> None:
    graph = build_render_graph(_document(), SOURCES, 1280, 720)
    assert graph.duration == 9.0
    assert "tpad=stop_mode=clone:stop_duration=1.500" in graph.filter_complex
    assert "color=c=black:s=1280x720:r=25.0:d=1.500" in graph.filter_complex
    assert "force_original_aspect_ratio=decrease,pad=1280:720" in graph.filter_complex
    assert "crop" not in graph.filter_complex
    video_inputs = [i for i in graph.inputs if i.path == Path("/media/video.mp4")]
    assert [i.options for i in video_inputs] == [
        ("-ss", "0.000", "-t", "4.000"),
        ("-ss", "6.000", "-t", "2.000"),
    ]
    assert "trim=start" not in graph.filter_complex


def test_muted_tracks_are_excluded_and_narration_is_delayed() -> None:
    graph = build_render_graph(_document(), SOURCES, 1280, 720)
    assert "adelay=500:all=1" in graph.filter_complex
    assert graph.filter_complex.count("asetpts=PTS-STARTPTS,aresample") == 1
    assert "apad,atrim=end=9.000" in graph.filter_complex


def test_text_is_passed_by_file_not_inline() -> None:
    graph = build_render_graph(_document(), SOURCES, 1280, 720)
    assert graph.aux_files == {"text-t1.txt": 'It\'s 50% off: "quoted"'}
    assert "textfile=text-t1.txt" in graph.filter_complex
    assert "50%" not in graph.filter_complex


def test_solo_track_wins() -> None:
    document = _document()
    document.tracks[1].muted = False
    document.tracks[1].solo = True
    graph = build_render_graph(document, SOURCES, 1280, 720)
    assert "adelay=0:all=1" in graph.filter_complex and "adelay=500" not in graph.filter_complex


def test_fit_within_keeps_aspect_ratio() -> None:
    assert fit_within(1280, 720, 1920, 1080) == (1920, 1080)
    assert fit_within(1080, 1920, 1920, 1080) == (608, 1080)


def test_document_rejects_wrong_clip_types() -> None:
    with pytest.raises(ValueError):
        TimelineDocument.model_validate(
            {
                "width": 640,
                "height": 360,
                "fps": 25,
                "tracks": [
                    {
                        "id": "v",
                        "kind": "video",
                        "name": "V",
                        "clips": [
                            {
                                "type": "text",
                                "id": "x",
                                "text": "no",
                                "timeline_start": 0,
                                "duration": 1,
                            }
                        ],
                    }
                ],
            }
        )
