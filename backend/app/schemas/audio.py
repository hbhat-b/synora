from __future__ import annotations

import uuid
from typing import Annotated, Literal

from pydantic import Field, model_validator

from app.schemas.common import ApiModel
from app.schemas.jobs import JobRead


class Trim(ApiModel):
    type: Literal["trim"] = "trim"
    start: float = Field(ge=0)
    end: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def ordered(self) -> Trim:
        if self.end is not None and self.end <= self.start:
            raise ValueError("trim end must be after start")
        return self


class Cut(ApiModel):
    type: Literal["cut"] = "cut"
    start: float = Field(ge=0)
    end: float = Field(gt=0)

    @model_validator(mode="after")
    def ordered(self) -> Cut:
        if self.end <= self.start:
            raise ValueError("cut end must be after start")
        return self


class Fade(ApiModel):
    type: Literal["fade_in", "fade_out"]
    seconds: float = Field(gt=0, le=30)


class Gain(ApiModel):
    type: Literal["gain"] = "gain"
    db: float = Field(ge=-30, le=20)


class HighPass(ApiModel):
    type: Literal["highpass"] = "highpass"
    frequency: float = Field(ge=20, le=400)


class EqBand(ApiModel):
    frequency: float = Field(ge=20, le=20000)
    gain_db: float = Field(ge=-15, le=15)
    q: float = Field(default=1.0, ge=0.1, le=10)


class Equalizer(ApiModel):
    type: Literal["equalizer"] = "equalizer"
    bands: list[EqBand] = Field(min_length=1, max_length=10)


class Denoise(ApiModel):
    type: Literal["denoise"] = "denoise"
    strength: Literal["light", "medium", "strong"] = "light"


class BreathAttenuation(ApiModel):
    type: Literal["breath_attenuation"] = "breath_attenuation"
    reduction_db: float = Field(default=8, ge=2, le=20)
    threshold_db: float = Field(default=-38, ge=-60, le=-20)


class Compress(ApiModel):
    type: Literal["compress"] = "compress"
    threshold_db: float = Field(default=-20, ge=-50, le=0)
    ratio: float = Field(default=2.5, ge=1, le=20)
    attack_ms: float = Field(default=15, ge=0.1, le=500)
    release_ms: float = Field(default=200, ge=10, le=3000)
    makeup_db: float = Field(default=0, ge=0, le=18)


class Speed(ApiModel):
    type: Literal["speed"] = "speed"
    factor: float = Field(ge=0.5, le=2.0)


class SilenceRemoval(ApiModel):
    type: Literal["silence_removal"] = "silence_removal"
    threshold_db: float = Field(default=-45, ge=-80, le=-20)
    min_silence_seconds: float = Field(default=0.6, ge=0.1, le=10)
    keep_seconds: float = Field(default=0.25, ge=0, le=2)


class Normalize(ApiModel):
    type: Literal["normalize"] = "normalize"
    target_lufs: float = Field(default=-18, ge=-30, le=-9)
    true_peak_db: float = Field(default=-1.5, ge=-6, le=-0.1)


class Resample(ApiModel):
    type: Literal["resample"] = "resample"
    sample_rate: Literal[16000, 22050, 24000, 32000, 44100, 48000]


class Channels(ApiModel):
    type: Literal["channels"] = "channels"
    count: Literal[1, 2]


class BackgroundMusic(ApiModel):
    type: Literal["background_music"] = "background_music"
    asset_id: uuid.UUID
    volume_db: float = Field(default=-18, ge=-40, le=0)
    ducking: bool = True
    duck_ratio: float = Field(default=6, ge=1, le=20)


class Append(ApiModel):
    type: Literal["append"] = "append"
    asset_id: uuid.UUID


Operation = Annotated[
    Trim
    | Cut
    | Fade
    | Gain
    | HighPass
    | Equalizer
    | Denoise
    | BreathAttenuation
    | Compress
    | Speed
    | SilenceRemoval
    | Normalize
    | Resample
    | Channels
    | BackgroundMusic
    | Append,
    Field(discriminator="type"),
]


class RenderRequest(ApiModel):
    asset_id: uuid.UUID
    operations: list[Operation] = Field(default_factory=list, max_length=50)
    preset: str | None = Field(default=None, max_length=40)
    format: Literal["wav", "mp3"] = "wav"
    preview: bool = False
    project_id: uuid.UUID | None = None
    title: str = Field(default="", max_length=200)


class RenderAccepted(ApiModel):
    job: JobRead


class AnalyzeRequest(ApiModel):
    asset_id: uuid.UUID
    silence_threshold_db: float = Field(default=-40, ge=-80, le=-10)
    min_silence_seconds: float = Field(default=0.5, ge=0.1, le=10)


class PresetRead(ApiModel):
    id: str
    name: str
    description: str
    operations: list[Operation]
