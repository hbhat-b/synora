"""Synora Maya runtime: an authenticated HTTP wrapper around the official maya3 package.

Runs in its own environment (Linux, NVIDIA GPU, CUDA 12.8) so Maya's pinned PyTorch and
Transformers versions never conflict with the Synora backend.
"""

from __future__ import annotations

import hmac
import io
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from voices import LANGUAGES, VOICE_TABLE

TOKEN = os.environ.get("SYNORA_RUNTIME_TOKEN", "")
CHECKPOINT = os.environ.get("SYNORA_MAYA_CHECKPOINT", "maya-research/maya2-native")
MAX_SEATS = int(os.environ.get("SYNORA_MAYA_MAX_SEATS", "4"))
SAMPLE_RATE = 24000
VOICE_NAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

app = FastAPI(title="Synora Maya runtime", docs_url=None, redoc_url=None)
_state: dict[str, Any] = {}
_lock = threading.Lock()


def require_token(authorization: str = Header(default="")) -> None:
    if len(TOKEN) < 24:
        raise HTTPException(503, "SYNORA_RUNTIME_TOKEN is not configured")
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(value, TOKEN):
        raise HTTPException(401, "invalid runtime token")


def engine() -> Any:
    with _lock:
        if "tts" not in _state:
            from maya3 import Maya3TTS

            _state["tts"] = Maya3TTS.from_pretrained(CHECKPOINT, max_seats=MAX_SEATS)
        return _state["tts"]


class SynthesisBody(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    language: str
    voice: str


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "model_loaded": "tts" in _state, "checkpoint": CHECKPOINT}


@app.get("/v1/info", dependencies=[Depends(require_token)])
def info() -> dict[str, Any]:
    """Describe languages and voices without loading the model, so listing stays cheap."""
    tts = _state.get("tts")
    builtin = {voice["id"].lower() for voice in VOICE_TABLE}
    registered = [
        name for name in (getattr(tts, "voices", None) or []) if name.lower() not in builtin
    ]
    voices = [*VOICE_TABLE]
    voices += [
        {"id": name, "name": name, "languages": [], "gender": None, "cloned": True}
        for name in registered
    ]
    return {
        "model_version": "maya2-native",
        "sample_rate": SAMPLE_RATE,
        "languages": [{"code": code, "name": name} for code, name in LANGUAGES.items()],
        "voices": voices,
        "expressive_tags": ["[laughs]", "[sighs]", "[whispers]", "[sad]", "[excited]"],
    }


@app.post("/v1/synthesize", dependencies=[Depends(require_token)])
def synthesize(body: SynthesisBody) -> Response:
    if body.language not in LANGUAGES:
        raise HTTPException(422, f"unsupported language {body.language}")
    tts = engine()
    audio = tts.generate(body.text, lang=body.language, voice=body.voice)
    buffer = io.BytesIO()
    sf.write(
        buffer, np.asarray(audio, dtype=np.float32), SAMPLE_RATE, format="WAV", subtype="FLOAT"
    )
    return Response(buffer.getvalue(), media_type="audio/wav")


@app.post("/v1/voices", dependencies=[Depends(require_token)])
def register_voice(
    name: str = Form(...),
    language: str = Form(...),
    reference_text: str = Form(""),
    reference: UploadFile = File(...),
) -> dict[str, str]:
    if not VOICE_NAME.match(name):
        raise HTTPException(422, "invalid voice name")
    if language not in LANGUAGES:
        raise HTTPException(422, f"unsupported language {language}")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "reference.wav"
        path.write_bytes(reference.file.read())
        kwargs: dict[str, Any] = {"ref_audio": str(path), "lang": language}
        if reference_text:
            kwargs["ref_text"] = reference_text
        engine().register_voice(name, **kwargs)
    return {"name": name}


@app.delete("/v1/voices/{name}", dependencies=[Depends(require_token)])
def delete_voice(name: str) -> dict[str, str]:
    if not VOICE_NAME.match(name):
        raise HTTPException(422, "invalid voice name")
    tts = engine()
    remover = getattr(tts, "remove_voice", None) or getattr(tts, "unregister_voice", None)
    if remover is None:
        raise HTTPException(
            501, "installed maya3 version cannot remove voices; restart clears them"
        )
    remover(name)
    return {"name": name}
