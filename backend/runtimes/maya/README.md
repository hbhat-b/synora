# Synora Maya runtime

Isolated inference service for **Maya 2 Native** (`maya3` package, `Maya3TTS`). It runs in its own
container because Maya pins PyTorch 2.8 (CUDA 12.8) and Transformers 5.x.

## Requirements
- Linux host with an NVIDIA GPU (≥ 8 GB VRAM) and a CUDA 12.8-capable driver
- NVIDIA Container Toolkit
- Model weights are downloaded by `Maya3TTS.from_pretrained` into `HF_HOME` on first use.
  Download size is several GB; start the runtime only after approving that download.

## Run
```bash
docker compose --profile gpu up -d synora-maya-runtime
```
Configure the backend:
```
SYNORA_MAYA_RUNTIME_URL=http://synora-maya-runtime:8200
SYNORA_MAYA_RUNTIME_TOKEN=<same value as the runtime's SYNORA_RUNTIME_TOKEN>
```
For a privately hosted remote GPU server, expose the runtime only through TLS (reverse proxy) and
keep the token secret. The runtime rejects requests without the bearer token.

## Cloud deployment
Step-by-step guides with scripts: `docs/deployment/maya-gpu-modal.md` (serverless),
`docs/deployment/maya-gpu-aws.md` and `docs/deployment/maya-gpu-azure.md` (scripts in `infrastructure/deployment/maya/`).

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness and whether the model is loaded |
| GET | `/v1/info` | Languages, voices (built-in and registered clones), expressive tags |
| POST | `/v1/synthesize` | `{text, language, voice}` → 24 kHz float WAV |
| POST | `/v1/voices` | Multipart `name, language, reference_text, reference` → register clone |
| DELETE | `/v1/voices/{name}` | Remove a registered clone (if supported by the installed maya3) |

Not verified on the primary development machine (no NVIDIA GPU).
