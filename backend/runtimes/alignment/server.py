"""Synora alignment runtime: authenticated WhisperX forced alignment in an isolated environment."""

from __future__ import annotations

import hmac
import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile

TOKEN = os.environ.get("SYNORA_RUNTIME_TOKEN", "")
DEVICE = os.environ.get("SYNORA_ALIGNMENT_DEVICE", "cpu")

app = FastAPI(title="Synora alignment runtime", docs_url=None, redoc_url=None)
_models: dict[str, Any] = {}
_lock = threading.Lock()


def require_token(authorization: str = Header(default="")) -> None:
    if len(TOKEN) < 24:
        raise HTTPException(503, "SYNORA_RUNTIME_TOKEN is not configured")
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(value, TOKEN):
        raise HTTPException(401, "invalid runtime token")


def _supported() -> list[str]:
    from whisperx.alignment import DEFAULT_ALIGN_MODELS_HF, DEFAULT_ALIGN_MODELS_TORCH

    return sorted(set(DEFAULT_ALIGN_MODELS_TORCH) | set(DEFAULT_ALIGN_MODELS_HF))


def _model(language: str) -> tuple[Any, Any]:
    import whisperx

    with _lock:
        if language not in _models:
            _models[language] = whisperx.load_align_model(language_code=language, device=DEVICE)
        return _models[language]


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "loaded_languages": sorted(_models)}


@app.get("/v1/languages", dependencies=[Depends(require_token)])
def languages() -> dict[str, list[str]]:
    return {"languages": _supported()}


@app.post("/v1/align", dependencies=[Depends(require_token)])
def align(
    language: str = Form(...), segments: str = Form(...), audio: UploadFile = File(...)
) -> dict[str, Any]:
    import whisperx

    if language not in _supported():
        raise HTTPException(422, f"No alignment model for language {language}")
    parsed = json.loads(segments)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "audio.wav"
        path.write_bytes(audio.file.read())
        waveform = whisperx.load_audio(str(path))
        model, metadata = _model(language)
        result = whisperx.align(
            parsed, model, metadata, waveform, DEVICE, return_char_alignments=False
        )
    output = []
    for segment in result["segments"]:
        words = [
            {
                "word": w["word"],
                "start": w["start"],
                "end": w["end"],
                "probability": w.get("score"),
                "aligned": True,
            }
            for w in segment.get("words", [])
            if "start" in w and "end" in w
        ]
        output.append(
            {
                "start": segment["start"],
                "end": segment["end"],
                "text": segment["text"],
                "words": words,
            }
        )
    return {"segments": output}
