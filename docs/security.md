# Security controls and verification

PyConnect applies practical safeguards but does not guarantee that all users or interactions are safe. This document distinguishes implemented controls from incomplete work; it is not a security certification.

## Implemented controls

- Django's custom user model and configured password hashers/validators are used; registration passwords are write-only and validated.
- New accounts remain inactive until an expiring email-verification token is confirmed. Verification and reset tokens are placed in URL fragments, not query strings or server request paths.
- Password reset requests are non-enumerating and throttled. Reset tokens expire, are invalidated by password changes, blacklist refresh sessions, increment a session version checked on every authenticated API request, revoke unused WebSocket tickets, and close active conversation/community sockets.
- Login, registration, refresh, and logout require CSRF protection. Refresh JWTs are HttpOnly cookies, rotated, and blacklisted on logout/rotation; access JWTs are short-lived and held in client memory. A non-secret local-storage hint records only whether a refresh cookie may exist; initial CSRF setup checks cookie presence so logged-out pages skip refresh requests without breaking existing cookie sessions.
- Login, registration, email verification/resend, and password reset have scoped DRF throttles. The production configuration requires Redis, so the cache can be shared across processes; local development uses in-memory cache.
- API permissions default to authenticated access. Conversation endpoints and WebSockets check participants; community message access checks membership. Blocking and connection state are checked for direct messaging.
- Community invitations, public joins, and invitation acceptance enforce community roles and check existing member blocks; private share tokens are random, stored only as SHA-256 digests, expire after seven days, and are single-use. Blocking is not yet a universal policy across every community interaction.
- User directory results respect profile visibility and exclude either side of a block. Public summary serializers do not expose email.
- WebSocket tickets are random, stored only as SHA-256 digests, expire after 60 seconds, and are consumed once. WebSocket origins are validated against allowed hosts.
- WebSocket message text is limited to 4,000 characters. Nginx sets basic browser security headers and a restrictive Content Security Policy on frontend responses.
- ORM queries and serializers are used; no raw SQL or uploaded-file endpoints are currently implemented.
- Production settings reject `DEBUG=True`, weak/default secrets, wildcard hosts/CORS origins, and missing host/origin/MySQL/Redis/SMTP configuration. Secure cookies, HTTPS redirects, and HSTS default on; local Compose explicitly selects development settings for HTTP.

## Verification

| Check | Current result |
| --- | --- |
| Django `check` | Passed locally |
| Django migrations consistency | Passed locally (`makemigrations --check --dry-run`) |
| OpenAPI v1 generation/validation | Passed with `--validate --fail-on-warn`; schema is restricted to v1 routes |
| Backend automated tests | 36 passed locally; Daphne emits two Python 3.16 event-loop deprecation warnings |
| Frontend unit tests and production build | 6 tests passed; build passed |
| Playwright browser tests | 3 Chromium tests passed, including mobile password-recovery layout |
| Bandit | Production source scan found 0 medium/high findings. The low-severity scan reports one false positive: `"5/hour"` under the `password_reset` throttle key is a rate, not a credential. |
| pip-audit | No known vulnerabilities found |
| npm audit | 0 vulnerabilities found |
| Django deploy checks | Production setting safety is covered by tests. A full production `check --deploy` remains unverified locally because project MySQL credentials were unavailable. |
| OWASP ZAP | Not run |
| Docker/MySQL/Redis end-to-end | Not verified locally when Docker is unavailable |

CI is configured to run Django checks, deploy checks, migration checks, strict OpenAPI validation, Bandit, pip-audit, backend tests, npm audit, frontend tests, browser tests, and a production build. The hosted workflow itself was not run in this workspace.

## Release blockers and outstanding risks

- MFA, an active-session inventory/revocation UI, account deactivation/deletion, and data export are not implemented.
- SMTP credentials/provider delivery were not supplied or exercised locally; console mail works for development, but production delivery still requires operator configuration and verification.
- WebSocket message rate limiting and explicit ASGI frame-size enforcement are absent. A 4,000-character application content check is not a substitute for transport limits.
- WebSocket tickets are supplied as query parameters. Reverse-proxy access logs can include query strings; redact them or move ticket negotiation to a safer mechanism before public launch.
- Uploads and attachments are not implemented. Do not enable file handling until content validation, size/type limits, malware handling, private storage, and safe delivery are designed.
- Reports can be submitted for users but there is no complete review queue, moderation action workflow, or audit trail.
- There is no single normalized API error envelope or consistent pagination contract.
- Nginx Compose configuration is HTTP-only. A trusted TLS edge, production proxy configuration, CSP review, secrets management, database/Redis hardening, backups, monitoring, and incident-response procedures remain deployment responsibilities.

Do not treat passing automated checks as proof that the application is free of vulnerabilities. Run an authorized security assessment and review unresolved risks before public launch.
