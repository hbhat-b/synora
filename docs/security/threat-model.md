# Threat model (STRIDE)

Assets: user credentials, enterprise recordings and scripts, voice references and consent
records, generated media, API keys, model weights.

| Threat | Example | Mitigations |
|---|---|---|
| **Spoofing** | Credential stuffing; stolen refresh token replay | Argon2id, login rate limits per IP and email, refresh rotation with reuse detection revoking the session, short access token lifetime |
| **Spoofing (voice)** | Cloning a person's voice without permission | Explicit consent record per voice profile (owner, scope, timestamp, reference asset); generation blocked after revocation; audit trail; built-in voices labelled synthetic |
| **Tampering** | Malicious media exploiting decoder bugs; path traversal in filenames | Signature validation, ffprobe decode in isolated workers, FFmpeg protocol whitelist, server-generated storage keys, no shell invocation |
| **Repudiation** | Denying a deletion or generation | Append-only audit events with actor, resource, IP and outcome |
| **Information disclosure** | Cross-tenant access by guessing UUIDs (IDOR); transcripts in logs | Workspace-scoped queries returning 404, isolation integration tests, log redaction of transcript and credential fields, no local paths exposed to browsers |
| **Information disclosure (SSRF)** | Media playlists referencing internal URLs | `-protocol_whitelist file,pipe`; remote media downloads are not supported |
| **Denial of service** | Huge uploads, very long media, decompression bombs, job floods | Request and upload size limits, duration limits, workspace quotas, FFmpeg timeouts, bounded worker concurrency, per-key API rate limits |
| **Elevation of privilege** | Viewer performing edits; API key exceeding creator's role | Backend RBAC on every route; API key scopes intersected with membership role |
| **Dependency risk** | Compromised model or package | Pinned lockfiles (uv.lock, package-lock.json), license inventory, models downloaded only after explicit approval, isolated GPU runtimes with token auth |

Residual risks: approximate inpainting may leave artefacts of removed content; operators must
secure TLS termination, backups and host access in production deployments.
