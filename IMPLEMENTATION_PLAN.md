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
| TTS provider contract (capabilities, languages, voices, native parameters) | Tested |
| Kokoro-82M provider (local weights only, CPU) | Tested — real inference verified (en-us, hi) |
| Maya 2 Native runtime service + authenticated backend client | Implemented — Blocked locally (no NVIDIA GPU) |
| Pronunciation engine (priority, whole-word, case, language scope, Indic boundaries, IPA) | Tested |
| Lexicon dictionaries, entries, preview, JSON/CSV import-export, workspace isolation | Tested |
| Segmentation (paragraphs, sentences, abbreviations, danda, long-sentence splitting) | Tested |
| Long-form assembly (loudness, pauses, fades, peak limiting) | Tested via real generation |
| Segment cache and selective regeneration | Tested — 2 of 4 segments reused after a one-paragraph edit |
| WAV + MP3 outputs with validation and Synora metadata | Tested |
| Model catalog, hardware detection, explicit install jobs with byte progress | Tested — Kokoro installed through the installer |
| Text to Speech studio (script editor, inspector, progress, waveform, segments, regenerate, history) | Tested (Playwright, real model) |
| Pronunciation Studio and Model Manager pages | Verified in browser |
| Streaming playback endpoint (`/tts/stream`) | Planned — Kokoro is segment-based; Maya streaming requires the GPU runtime |

## Phase 3 — Speech-to-text
| Item | Status |
|---|---|
| faster-whisper provider (CPU int8 / GPU fp16), installed via Model Manager job | Tested — real inference |
| Audio extraction from audio and video (FFmpeg, 16 kHz mono) | Tested (video integration test) |
| Language detection, manual language, VAD, word + segment timestamps, real progress | Tested |
| Lexicon-term hotwords for custom terminology | Tested — TTS→STT round trip reproduced "Dhimath", "Dataraft", "UPI" |
| Transcript editing, search/replace, speakers, versions, restore | Tested |
| TXT / JSON / CSV / SRT / VTT exports | Tested |
| WhisperX forced alignment runtime + client with disclosed fallback | Implemented — runtime not deployed locally |
| Speaker diarization (pyannote) | Blocked — optional gated models not installed; UI states this |
| Real-time microphone transcription | Planned |
| Batch transcription (multiple files) | Planned |
| Speech to Text studio (seek by word, edit, versions, exports) | Tested (Playwright, real model) |

## Phase 4 — Voice Lab and Audio Studio
| Item | Status |
|---|---|
| Voice library (all models), filters, favorites, previews | Tested (API + Playwright) |
| Voice profiles with mandatory consent records, scope, versions | Tested |
| Reference upload and microphone recording (client-side WAV encoding) | Implemented — recording requires a browser microphone |
| Reference quality analysis (duration, rate, clipping, noise, silence, Whisper transcript check) | Tested |
| Consent revocation blocks generation (checked before model availability and at execution) | Tested |
| Voice cloning generation via Maya runtime | Blocked locally — no NVIDIA GPU; runtime integration implemented |
| Non-destructive audio operations (16 types) and two-pass loudness normalization | Tested with real FFmpeg renders |
| Enhancement presets (5, documented operations only) | Tested |
| Loudness and silence analysis | Tested |
| Background music with ducking, append/merge, WAV/MP3 export, original preserved | Tested |
| Audio Studio UI (operation editor, presets, A/B, measurements, export) | Tested (Playwright) |

## Phase 5 — Video Studio and Captions
| Item | Status |
|---|---|
| Timeline document (EDL) with 8 track kinds, validation, workspace-checked references | Tested |
| Optimistic-concurrency saves, autosave, versions, restore | Tested |
| Render graph: aspect-preserving scale/pad (no cropping), gaps, holds, overlays, burned captions, mix | Tested (unit + real renders) |
| Original / 1080p / 720p / custom presets, previews, output validation | Tested |
| Audio replacement workflow (mute original, add narration, export MP4) | Tested (API + Playwright) |
| Video Studio UI: timeline, mute/solo, drag, split, reorder, inspector, undo/redo, autosave | Tested (Playwright) |
| Subtitle tracks: generate from transcripts or narration display text, import SRT/VTT | Tested |
| Cue editing, overlap/reading-speed validation, style, SRT/VTT/ASS export | Tested |
| Removal of embedded subtitle streams without re-encoding | Tested |
| Subtitle Studio UI | Tested (Playwright) |
| Hardcoded (burned-in) subtitle removal | Planned — phase 7 |

## Phase 6 — Intelligent Sync
| Item | Status |
|---|---|
| Media inspection and scene detection (PySceneDetect, screen-recording thresholds, motion, thumbnails) | Tested |
| Original and replacement narration transcription | Tested (real Whisper) |
| Semantic matching (multilingual MiniLM) with order-preserving DP, temporal prior and anchors | Tested (unit + real models) |
| Explainable confidence, ambiguity flags, temporal-only fallback when evidence is missing | Tested |
| Timing plan with freeze-frame holds; video content never removed | Tested |
| Mapping editor: manual narration ranges, locks, approval gate | Tested (API) |
| Approved plan → timeline → validated render | Tested (real render) |
| Visual scene understanding (vision-language model) | Planned — phase 7, optional |

## Phases 7–9
Advanced editing (burned-in subtitle removal, region corrections), developer tools and
hardening: **Planned**.

## Known limitations
- No GPU locally: Maya 2 and WhisperX GPU paths cannot be verified on this machine.
- Docker Compose application services are defined but not yet built or verified.
