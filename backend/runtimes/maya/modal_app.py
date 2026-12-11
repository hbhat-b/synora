"""Deploy the Synora Maya runtime on Modal (serverless GPU, scales to zero when idle).

Deploy from this directory:
    modal deploy modal_app.py
Optional environment variables at deploy time:
    SYNORA_MODAL_GPU=L4|A10        GPU type (default L4)
    SYNORA_MODAL_IDLE_SECONDS=300  how long an idle GPU container stays warm
"""

from __future__ import annotations

import os
from pathlib import Path

import modal

HERE = Path(__file__).parent
GPU = os.environ.get("SYNORA_MODAL_GPU", "L4")
IDLE_SECONDS = int(os.environ.get("SYNORA_MODAL_IDLE_SECONDS", "300"))
MAYA_REF = os.environ.get("SYNORA_MAYA_REF", "main")
MAYA_REPO = "https://github.com/MayaResearch/maya2-native"
TORCH_INDEX = "https://download.pytorch.org/whl/cu128"

image = (
    modal.Image.from_registry("nvidia/cuda:12.8.1-cudnn-runtime-ubuntu24.04", add_python="3.12")
    .apt_install("git", "libsndfile1")
    .run_commands(
        f"git clone --depth 1 --branch {MAYA_REF} {MAYA_REPO} /opt/maya2-native",
        f"pip install -e /opt/maya2-native --extra-index-url {TORCH_INDEX}",
    )
    .pip_install("fastapi>=0.115", "python-multipart>=0.0.18", "soundfile")
    .env({"HF_HOME": "/models/huggingface", "SYNORA_MAYA_MAX_SEATS": "4"})
    .add_local_file(HERE / "server.py", "/root/server.py")
    .add_local_file(HERE / "voices.py", "/root/voices.py")
)

models = modal.Volume.from_name("synora-maya-models", create_if_missing=True)
app = modal.App("synora-maya-runtime")


@app.function(
    image=image,
    gpu=GPU,
    volumes={"/models": models},
    secrets=[modal.Secret.from_name("synora-maya")],
    timeout=900,
    scaledown_window=IDLE_SECONDS,
    max_containers=1,
)
@modal.concurrent(max_inputs=8)
@modal.asgi_app()
def runtime():  # type: ignore[no-untyped-def]
    import sys

    sys.path.insert(0, "/root")
    from server import app as fastapi_app

    return fastapi_app
