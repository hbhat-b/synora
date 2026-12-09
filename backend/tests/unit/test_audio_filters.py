from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.media.audio.filters import build_plan
from app.services.audio.presets import OPERATIONS, PRESETS, preset_operations

SOURCE = Path("/tmp/source.wav")


def _ops(items: list[dict[str, object]]) -> list:  # type: ignore[type-arg]
    return OPERATIONS.validate_python(items)


def test_trim_fade_gain_chain_and_duration() -> None:
    plan = build_plan(
        SOURCE,
        10.0,
        _ops(
            [
                {"type": "trim", "start": 1.0, "end": 7.0},
                {"type": "fade_in", "seconds": 0.5},
                {"type": "fade_out", "seconds": 1.0},
                {"type": "gain", "db": -3},
            ]
        ),
        {},
    )
    assert "atrim=start=1.0:end=7.0" in plan.graph
    assert "afade=t=out:st=5.0:d=1.0" in plan.graph
    assert "volume=-3.0dB" in plan.graph
    assert plan.expected_seconds == 6.0 and plan.normalize is None


def test_cut_and_speed_update_expected_duration() -> None:
    plan = build_plan(
        SOURCE,
        20.0,
        _ops(
            [
                {"type": "cut", "start": 5, "end": 9},
                {"type": "speed", "factor": 1.25},
            ]
        ),
        {},
    )
    assert "aselect='not(between(t,5.0,9.0))'" in plan.graph
    assert plan.expected_seconds == round(16 / 1.25, 3)


def test_silence_removal_makes_duration_unknown_and_uses_reverse_fade() -> None:
    plan = build_plan(
        SOURCE,
        20.0,
        _ops(
            [
                {"type": "silence_removal"},
                {"type": "fade_out", "seconds": 2},
            ]
        ),
        {},
    )
    assert plan.expected_seconds is None
    assert "areverse,afade=t=in:st=0:d=2.0,areverse" in plan.graph


def test_music_ducking_and_normalize_ordering() -> None:
    music_id = uuid.uuid4()
    plan = build_plan(
        SOURCE,
        10.0,
        _ops(
            [
                {"type": "normalize", "target_lufs": -16},
                {"type": "background_music", "asset_id": str(music_id), "volume_db": -20},
            ]
        ),
        {str(music_id): (Path("/tmp/music.wav"), 30.0)},
    )
    assert plan.inputs[1] == Path("/tmp/music.wav") and 1 in plan.loop_inputs
    assert "sidechaincompress" in plan.graph and plan.output_label == "[mixed]"
    assert plan.normalize is not None and plan.normalize.target_lufs == -16
    assert "loudnorm" not in plan.graph


def test_append_concatenates_inputs() -> None:
    clip = uuid.uuid4()
    plan = build_plan(
        SOURCE,
        4.0,
        _ops([{"type": "append", "asset_id": str(clip)}]),
        {str(clip): (Path("/tmp/clip.wav"), 3.0)},
    )
    assert plan.graph.startswith("[0:a][1:a]concat=n=2:v=0:a=1[joined]")
    assert plan.expected_seconds == 7.0


def test_parameter_ranges_are_enforced() -> None:
    with pytest.raises(ValidationError):
        _ops([{"type": "gain", "db": 60}])
    with pytest.raises(ValidationError):
        _ops([{"type": "trim", "start": 5, "end": 2}])
    with pytest.raises(ValidationError):
        _ops([{"type": "shell", "command": "rm -rf /"}])


def test_all_presets_validate_and_end_with_normalization() -> None:
    for preset in PRESETS:
        operations = preset_operations(preset.id)
        assert operations[-1].type == "normalize"
        build_plan(SOURCE, 30.0, operations, {})
