# Synora architecture

```
Browser ──► Next.js (frontend/, :3000) ──/api/*──► FastAPI (backend/, :8100)
                                                    │  PostgreSQL: users, projects, metadata, edits
                                                    │  Redis: job broker, progress pub/sub, rate limits
                                                    ▼
                                    Celery queues: tts · stt · alignment · audio · video
                                                   render · semantic · model
                                                    │
                     ┌──────────────────────────────┼──────────────────────────────┐
                     ▼                              ▼                              ▼
            Local providers               Media pipeline (FFmpeg,          Private GPU runtimes
         (Kokoro, faster-whisper,        OpenCV, PySceneDetect)        (Maya 2 Native, WhisperX)
           sentence-transformers)                                     authenticated over HTTP
                     └──────────────────────────────┬──────────────────────────────┘
                                                    ▼
                                    Storage provider (local FS or S3-compatible)
```

## Principles
- **Request threads never run inference.** API handlers validate input, create a `Job` row and
  dispatch `synora.run_job` to the job's queue. Workers resolve a handler from a registry keyed by
  job kind and report measurable progress through `JobReporter`.
- **Progress is real.** Stages own explicit progress slices; FFmpeg progress comes from
  `-progress pipe:1`; model progress from per-segment completion. Events are persisted
  (`job_events`) and published to Redis; the frontend consumes Server-Sent Events with polling fallback.
- **Providers are replaceable.** TTS, STT, alignment, embeddings, vision and storage are accessed
  through protocols in `app/providers`. Incompatible dependency stacks (Maya's pinned PyTorch/CUDA,
  WhisperX) run as separate runtime services in `backend/runtimes/` with token authentication.
- **Non-destructive media.** Originals are never modified. Edits are stored as operation metadata
  (audio) or timeline JSON (video); rendering produces new assets linked via `source_asset_id`.
- **Tenant isolation.** Every query is scoped by the principal's `workspace_id`; storage keys are
  prefixed with the workspace id and generated server-side.

## Backend modules
| Path | Responsibility |
|---|---|
| `app/api/v1` | Routers and dependencies (auth, permissions) |
| `app/auth` | Sessions, password hashing, RBAC |
| `app/core` | Settings, logging, errors, security middleware, rate limiting |
| `app/db` | SQLAlchemy models and Alembic migrations |
| `app/services` | Business logic per domain (projects, assets, jobs, tts, …) |
| `app/providers` | Model and storage provider implementations |
| `app/media` | FFmpeg runner, probing, validation, audio/video/subtitle processing |
| `app/workers` | Celery app, job runner, handler registry |

More detail: `docs/architecture/`.
