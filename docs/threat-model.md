# PyConnect threat model

## Scope and assumptions

Assets include credentials and refresh tokens, private profile data, direct/community messages, connection/block state, reports, and database availability. Trust boundaries are the browser, public HTTP/WebSocket edge, Django API/ASGI process, MySQL, Redis, and any future object storage/email providers. Production is expected to use HTTPS and a trusted reverse proxy. The current product is an MVP; incomplete controls below are not implicitly safe.

## Threats, controls, and residual risk

| Threat | Current controls | Residual risk / next action |
| --- | --- | --- |
| Account takeover | Django password hashing/validation; pending accounts require email verification; CSRF; HttpOnly rotating refresh cookie; short-lived access token; login throttle; password reset increments a session version, blacklists refresh tokens, revokes unused WebSocket tickets, and closes active sockets | No MFA or session inventory/revocation UI. SMTP delivery and credential-stuffing monitoring require deployment configuration. |
| Brute force / credential stuffing | Login, registration, verification, resend, and reset endpoints use scoped throttles; Redis-backed cache required in production | No adaptive challenges or breached-password screening. Verify shared cache and proxy/IP behavior in deployment. |
| Broken access control / IDOR | Authenticated-by-default API; direct-message participant checks; community membership checks; owner-only community deletion | Review every new object endpoint with negative cross-user tests. Private communities/invitations are incomplete. |
| SQL injection | Django ORM and serializer validation; no raw SQL in current application paths | Continue dependency/framework updates and code review; no injection scanner assessment recorded. |
| XSS | React escapes ordinary text; restrictive frontend CSP and `X-Content-Type-Options` | Avoid unsafe HTML rendering; review CSP and all future rich-text/media features. |
| CSRF | Django middleware; CSRF-protected auth mutations; explicit allowed origins | Validate production origin/cookie settings and same-origin proxy configuration. |
| Session/token theft | Refresh token HttpOnly, access token memory-only, short token lifetimes, HTTPS expected | XSS can still act as the current user; TLS termination and secure proxy configuration are deployment prerequisites. |
| WebSocket authorization failure | One-use ticket, allowed-host origin validation, participant/membership authorization, direct-message block/connection rechecks | Ticket in query string can enter access logs. Add log redaction, explicit frame limits, per-user rate limits, and more reconnect/abuse tests. |
| File upload / malicious attachment | No upload endpoint exists; Nginx request body cap is 1 MiB | Uploads/attachments must remain disabled until a complete scanning, validation, storage, and delivery design exists. |
| Spam / harassment | User blocking; user reporting; HTTP DRF throttles | No full moderation queue, enforcement workflow, or WebSocket rate limit. Block handling is not universal in communities. |
| User impersonation | Unique usernames; account login is tied to unique email; new accounts must verify email ownership before activation | No verified identity marker or impersonation response workflow. |
| Privacy leakage | Summary serializers omit email; directory honors profile visibility and blocks; private message access checks membership | Review new serializers and notifications for personal data. Profile viewing endpoint and privacy settings are limited. |
| Rate-limit bypass | Login throttle; production requires Redis for shared cache | WebSocket paths are not rate limited; distributed IP/account abuse controls need deployment-level monitoring. |
| Insecure password reset | Generic non-enumerating responses; CSRF and scoped throttling; Django's expiring single-use reset token; URL fragment delivery; password update invalidates access and refresh sessions | SMTP delivery and email ownership workflows require real production provider configuration; verify provider links and sender-domain controls before launch. |
| Mass assignment | Explicit DRF serializer fields; sensitive fields are not accepted through profile serializers | Keep serializers allow-listed and test that privilege/account fields cannot be changed through public APIs. |
| Sensitive data in logs | Application does not intentionally log credentials | WebSocket ticket query strings may be logged by the reverse proxy. Redact URI query strings; review error and access-log retention. |
| Database compromise / data loss | Relational constraints and production MySQL configuration | Backups, restore drills, encryption/retention policy, least-privilege DB accounts, and incident procedures are not verified here. |
| Insecure deployment configuration | Production settings require secret/host/MySQL/Redis; CI has deploy checks | Compose Nginx is plain HTTP and secrets in `.env` are operator-managed. Use TLS and secret management; never use example values. |

## Abuse and authorization checks expected for new endpoints

For each new API/WebSocket feature, test unauthenticated access, another user's object ID, both directions of a block, inactive accounts, membership/role changes during a connection, malformed and oversized payloads, and repeated requests. Never rely on client-side route visibility as authorization.
