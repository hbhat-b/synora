# Synora implementation plan

Statuses: **Planned** · **In progress** · **Implemented** (code exists) · **Tested** (automated tests
executed and passing) · **Blocked**. "Real-model verified" is tracked separately from "Tested".

## Environment facts (2026-12-09)
- Dev machine: Windows 11, i7-1360P, Iris Xe (no NVIDIA GPU), 15.7 GB RAM.
- Smart App Control blocks unsigned native Python extensions on Windows → backend runs in WSL2
  Ubuntu 26.04 (Python 3.12 via uv). Postgres 16 and Redis 7 run in Docker inside WSL.
- Maya 2 Native requires Linux + NVIDIA GPU (≥8 GB VRAM, CUDA 12.8): **Blocked locally**, supported
  through the authenticated GPU runtime profile.

## Phase 0 — Environment and architecture
| Item | Status |
|---|---|
| Environment inspection, Git initialization | Tested |
| Model documentation and license verification (Maya, Kokoro) | Implemented — see MODEL_LICENSES.md |
| 300-line enforcement script + CI | Tested |
| Attribution check script + CI | Tested |
| Ruff, mypy strict, pre-commit, GitHub Actions | Tested (local) |
| CLAUDE.md, architecture, security docs | Implemented |

## Phase 1 — Application foundation
| Item | Status |
|---|---|
| Settings (`SYNORA_` prefix), JSON logging with redaction | Tested |
| Database schema (37 tables) + Alembic migration + role seed | Tested |
| Auth: Argon2id, JWT access cookies, rotating refresh with reuse detection, CSRF, rate limits | Tested |
| Initial owner setup, registration closed afterwards | Tested |
| RBAC (owner/administrator/editor/viewer) + API key scopes | Tested (unit) |
| Workspace isolation for projects and assets (IDOR tests) | Tested |
| Storage abstraction (local, S3-compatible) with safe keys and range streaming | Tested (local); S3 Implemented |
| Upload validation (extension, signature, ffprobe decode, duration, quota) | Tested |
| Job framework (Celery, Redis progress, SSE, cancellation, idempotency) | Implemented (exercised end to end in Phase 2) |
| Usage summary endpoint | Implemented |
| Health and readiness endpoints | Tested |
| Design system (tokens, dark/light), waveform logo, Geist typography | Implemented, verified by screenshots |
| Landing, sign-in, owner setup, workspace shell, breadcrumbs, theme switch | Tested (unit) and verified in browser |
| Overview dashboard with live usage, health and active jobs | Verified in browser |
| Projects (create, rename, duplicate, archive, delete, search) | Implemented |
| Media assets (drag-and-drop upload with byte progress, preview, waveform, delete) | Implemented |
| Job monitor with SSE + polling fallback, global notifications | Implemented |
| Frontend unit tests (Vitest), production build | Tested |
| Dockerfiles (backend, frontend) | Implemented, not yet built |

## Phase 2 — Text-to-speech
| Item | Status |
|---|---|
| TTS provider contract | Planned |
| Kokoro provider (PyTorch on Linux, ONNX fallback) | Planned |
| Maya remote runtime provider + runtime service | Planned |
| Pronunciation engine and dictionaries | Planned |
| Long-form segmentation, caching, selective regeneration | Planned |

## Phases 3–9
Speech-to-text, Voice Lab, Audio Studio, Video Studio, Intelligent Sync, advanced editing,
developer tools and hardening: **Planned**. Details are added as each phase starts.

## Known limitations
- No GPU locally: Maya 2 and WhisperX GPU paths cannot be verified on this machine.
- Docker Compose application services are defined but not yet built or verified.
