# PyConnect implementation checklist

Status reflects the workspace at the end of Phase 2 authentication work. Features marked as existing were already present; phase-specific additions are listed separately.

## Phase 1 — Project foundation

- [x] Inspect the existing project, package manifests, runtimes, and local services.
- [x] Establish the Django monolith, React/Vite client, MySQL/Redis runtime configuration, and Nginx/Compose topology.
- [x] Configure shared, development, and production Django settings modules.
- [x] Keep local development usable with SQLite while requiring explicit production secrets, allowed hosts/origins, MySQL, and Redis.
- [x] Confirm the custom Django user model is in place before migrations.
- [x] Initialize Git on `main`; global Git author identity was already configured.
- [x] Add production-settings checks for debug mode, missing services/secrets, and wildcard hosts/CORS.
- [ ] Create the operator's local `.env` from `.env.example` and supply real secrets/database credentials. It is intentionally not generated or committed.
- [ ] Make a baseline commit after reviewing the initialized repository; no project-wide commit was created automatically.
- [ ] Verify Compose startup when Docker is available.

## Phase 2 — Authentication

- [x] Registration, login, refresh, logout, CSRF, and Liquid Glass auth UI.
- [x] Registration creates inactive accounts pending email verification; resend and confirmation flows are available.
- [x] Non-enumerating password reset, expiring single-use tokens, password validation, and HTTP/WebSocket session invalidation.
- [x] Frontend routes for email confirmation and password recovery; registration no longer auto-logs in.
- [x] Focused backend and frontend tests for verification, reset, CSRF, non-enumeration, and session revocation.
- [ ] Two-factor authentication and active-session management.

## Phase 3 — Profiles and privacy

- [x] Profile editing, visibility, and block/unblock controls exist.
- [ ] Avatar upload and private object storage.
- [ ] Full privacy preferences and universal enforcement across every feature.
- [ ] Account deactivation, deletion, and data export.

## Phase 4 — Connections

- [x] User search, connection requests, accept/decline, and related notifications exist.
- [ ] Request cancellation and suggested connections.
- [ ] Extend authorization/abuse tests as those routes are added.

## Phase 5 — Messaging

- [x] Direct conversations, REST messages, native Channels WebSockets, Redis configuration, and typing indicators exist.
- [ ] Delivery/read receipts and attachment support.
- [ ] WebSocket frame-size enforcement and per-user message rate limits.
- [ ] Redact query-string WebSocket tickets from proxy logs.

## Phase 6 — Communities

- [x] Public communities, membership, owner/member roles, messages, and WebSockets exist.
- [x] Private invitations, moderator roles, member management, and community settings.
- [ ] Apply block/privacy rules consistently to community interactions.

## Phase 7 — Social features

- [ ] Feed posts, comments, likes, and post visibility.
- [ ] Content reporting and feed-specific notifications.

## Phase 8 — Administration

- [x] Django admin and basic user-report submission exist.
- [ ] Moderation queue/actions, community/content moderation, and auditable action logs.
- [ ] Platform analytics and notification preferences.

## Phase 9 — Production preparation

- [x] Backend/frontend tests, strict OpenAPI validation, dependency/static security scans, CI configuration, and architecture/security/deployment documentation exist.
- [ ] Execute the hosted CI workflow and Docker Compose/MySQL/Redis end-to-end.
- [ ] Run OWASP ZAP and an authorized security assessment.
- [ ] Validate production TLS termination, secrets, backups/restore, monitoring, and incident response.
- [ ] Review pagination, query volume, WebSocket scaling, and mobile performance before public launch.

## Environment notes

- Python 3.15.2, Node.js 22.23.4, and npm 10.9.9 are installed.
- MySQL Community Server 8.0.46 is running and accepting TCP connections on port 3306. Project-specific database credentials were not supplied.
- Redis is installed and TCP port 6379 accepts local connections.
- Docker CLI is unavailable, so Compose deployment was not run.
- No local `.env` exists. `.env.example` contains placeholders and local-HTTP overrides; replace values before Compose use.

Phase 1 is complete. Phase 2 implementation and local verification are complete. Phase 3 remains paused until user confirmation.
