# Security

Synora processes potentially sensitive recordings, scripts and internal product footage. It is
designed for local, self-hosted processing with no mandatory third-party AI services.

Synora implements security controls but makes **no claim** of SOC 2, HIPAA, GDPR or other
regulatory compliance.

## Controls implemented
- **Authentication:** Argon2id password hashing; 15-minute JWT access tokens in HttpOnly cookies;
  opaque refresh tokens stored as SHA-256 hashes and rotated on every use, with reuse detection
  that revokes the session; logout revokes the server-side session.
- **CSRF:** double-submit token (`synora_csrf` cookie + `X-Synora-CSRF` header) for cookie-authenticated
  state-changing requests. Bearer tokens and API keys are not subject to CSRF.
- **Rate limiting:** Redis fixed-window limits on login, registration, refresh (fail closed) and API keys.
- **Registration:** disabled after the initial owner is created unless explicitly enabled.
- **Authorization:** backend-enforced RBAC (owner, administrator, editor, viewer). API keys carry
  scopes that are intersected with the creator's role.
- **Tenant isolation:** every resource query filters by workspace; cross-workspace lookups return 404.
- **Uploads:** extension allow-list, magic-byte signature validation, full ffprobe decode check,
  size, duration and workspace quotas, sanitized display names, server-generated storage keys,
  path traversal rejection.
- **Media processing:** FFmpeg/FFprobe invoked with argument arrays (no shell), protocol whitelist
  `file,pipe` (prevents SSRF via media URLs), timeouts, job-private temporary directories removed
  after each job.
- **HTTP:** strict CORS allow-list, security headers (CSP, frame denial, nosniff), request size limits,
  HSTS in production.
- **Logging and audit:** JSON logs with credential/transcript redaction; audit events for
  authentication, project and asset changes, consent, generation, API keys and exports.

## Reporting
Report vulnerabilities privately to the repository owner. Do not open public issues for security defects.

See `docs/security/threat-model.md` for the STRIDE analysis.
