# Synora alignment runtime

Isolated WhisperX forced-alignment service. WhisperX pins its own PyTorch and wav2vec2
dependencies, so it runs separately from the Synora backend.

- Per-language alignment models (wav2vec2) download into `HF_HOME` on first use; approve
  those downloads before enabling the runtime.
- Configure the backend with `SYNORA_ALIGNMENT_RUNTIME_URL=http://synora-alignment-runtime:8300`
  and a shared `SYNORA_ALIGNMENT_RUNTIME_TOKEN`.
- When the runtime is absent or a language has no alignment model, Synora keeps Whisper's own
  word timestamps and labels the transcript precision accordingly.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/v1/languages` | Languages with alignment models |
| POST | `/v1/align` | Multipart `language`, `segments` (JSON), `audio` → aligned words |

Not verified on the primary development machine.
