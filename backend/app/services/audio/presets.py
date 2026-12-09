"""Enhancement presets; each maps to documented, real processing operations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import TypeAdapter

from app.schemas.audio import Operation

OPERATIONS = TypeAdapter(list[Operation])


@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    description: str
    operations: list[dict[str, Any]]


PRESETS: tuple[Preset, ...] = (
    Preset(
        "natural_voice",
        "Natural voice",
        "Rumble removal, light spectral denoise, loudness to -18 LUFS. Minimal coloration.",
        [
            {"type": "highpass", "frequency": 70},
            {"type": "denoise", "strength": "light"},
            {"type": "normalize", "target_lufs": -18, "true_peak_db": -1.5},
        ],
    ),
    Preset(
        "customer_presentation",
        "Customer presentation",
        "Clean, present speech: 80 Hz high-pass, light denoise, gentle 2.5:1 compression, "
        "+2 dB presence at 3 kHz, -16 LUFS.",
        [
            {"type": "highpass", "frequency": 80},
            {"type": "denoise", "strength": "light"},
            {"type": "compress", "threshold_db": -20, "ratio": 2.5},
            {"type": "equalizer", "bands": [{"frequency": 3000, "gain_db": 2, "q": 1.0}]},
            {"type": "normalize", "target_lufs": -16, "true_peak_db": -1},
        ],
    ),
    Preset(
        "podcast",
        "Podcast",
        "Medium denoise, 3:1 compression for consistent level, -16 LUFS (common podcast target).",
        [
            {"type": "highpass", "frequency": 80},
            {"type": "denoise", "strength": "medium"},
            {"type": "compress", "threshold_db": -18, "ratio": 3, "makeup_db": 2},
            {"type": "normalize", "target_lufs": -16, "true_peak_db": -1},
        ],
    ),
    Preset(
        "voice_cleanup",
        "Voice recording cleanup",
        "For noisy home recordings: 90 Hz high-pass, medium denoise, gate-based attenuation of "
        "low-level sounds between phrases (breaths, room tone), -18 LUFS.",
        [
            {"type": "highpass", "frequency": 90},
            {"type": "denoise", "strength": "medium"},
            {"type": "breath_attenuation", "reduction_db": 8, "threshold_db": -38},
            {"type": "normalize", "target_lufs": -18, "true_peak_db": -1.5},
        ],
    ),
    Preset(
        "professional_narration",
        "Professional narration",
        "Audiobook-style: light denoise, subtle warmth, 2:1 compression, -19 LUFS / -1.5 dBTP.",
        [
            {"type": "highpass", "frequency": 70},
            {"type": "denoise", "strength": "light"},
            {
                "type": "equalizer",
                "bands": [
                    {"frequency": 150, "gain_db": 1.5, "q": 0.8},
                    {"frequency": 6500, "gain_db": -1, "q": 1.2},
                ],
            },
            {"type": "compress", "threshold_db": -21, "ratio": 2},
            {"type": "normalize", "target_lufs": -19, "true_peak_db": -1.5},
        ],
    ),
)

PRESETS_BY_ID = {preset.id: preset for preset in PRESETS}


def preset_operations(preset_id: str) -> list[Operation]:
    return OPERATIONS.validate_python(PRESETS_BY_ID[preset_id].operations)
