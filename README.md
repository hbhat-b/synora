# Synora

**Where voice meets vision.**

Synora is a self-hosted AI media production platform: natural voice generation, speech recognition,
audio engineering, video editing, intelligent narration-to-video synchronization and subtitle
production — processed locally, with enterprise-grade privacy controls.

| Module | Purpose |
|---|---|
| Synora Voice | Multilingual text-to-speech (Maya 2 Native, Kokoro) |
| Synora Listen | Speech-to-text with word timestamps (faster-whisper, WhisperX alignment) |
| Synora Voice Lab | Voice profiles and consent-based voice cloning |
| Synora Lexicon | Pronunciation dictionaries that keep captions correct |
| Synora Audio | Non-destructive audio editing and enhancement |
| Synora Studio | Multi-track video editing |
| Synora Sync | Scene-aware narration-to-video mapping |
| Synora Captions | Subtitle generation, editing, burn-in and removal |
| Synora API | Versioned REST API, API keys, playground |

Project status lives in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

## Quick start (development)

Full step-by-step guide: [docs/development/running.md](docs/development/running.md).

```bash
scripts/dev-up.sh      # PostgreSQL, Redis, API (:8100), worker and web app (:3100)
scripts/dev-down.sh    # stop
```

Open http://localhost:3100 and create the initial owner account.

## Quality gates
```bash
python scripts/check_file_lengths.py      # no source file over 300 lines
python scripts/check_attribution.py       # no AI attribution signatures
backend/scripts/dev.sh lint && backend/scripts/dev.sh typecheck
backend/scripts/dev.sh test-all           # unit + integration (needs Postgres, Redis, FFmpeg)
```

## Documentation
[Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Model licenses](MODEL_LICENSES.md) ·
[docs/](docs/)
