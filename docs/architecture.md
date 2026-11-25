# PyConnect architecture

## Current implementation

PyConnect is a Django monolith with a React single-page client. The implementation is an MVP foundation and does not yet include every module in the original product brief.

| Layer | Current implementation |
| --- | --- |
| Browser | React and Vite client; Axios API client; access token is held in client memory |
| HTTP API | Django REST Framework under `/api/v1/`; legacy `/api/` paths remain available |
| Realtime | Django Channels over native WebSockets, authenticated with short-lived one-use tickets |
| Relational data | MySQL 8.4 in Compose; SQLite for local development and tests |
| Cache/realtime broker | Redis in Compose and production configuration; in-memory backends for local development |
| Background work | Celery is configured with Redis as the production broker |
| Edge | Nginx proxies HTTP/WebSocket requests to Django and the frontend |

## Django application boundaries

- `accounts`: custom user, profile, registration, login, refresh, logout, and current-profile API.
- `social`: user directory, connection requests, blocks, and user reports.
- `messaging`: direct conversations, messages, one-use WebSocket tickets, and direct-message WebSockets.
- `communities`: public/private communities, membership roles, invitations and one-use share links, member management, community messages, and community WebSockets.
- `notifications`: connection/message notifications and read state.

The requested separate `profiles`, `privacy`, `connections`, `groups`, `feed`, `moderation`, and `analytics` applications have not been split out. Feed posts, content reports, message attachments, email verification, password recovery, 2FA, and administrative moderation workflows are not implemented.

## Settings modules

- `config.settings.base` contains shared apps, middleware, integrations, and defaults.
- `config.settings.development` is selected by `manage.py`, ASGI/WSGI defaults, and pytest; it allows local SQLite and in-memory services.
- `config.settings.production` is selected by the backend container and fails fast when the production secret, explicit hosts/origins, MySQL, or Redis configuration is missing. Secure cookies, HTTPS redirects, and HSTS default on in this module; the Compose example explicitly turns them off for local HTTP.

## Request flows

### HTTP authentication

1. The client obtains a CSRF token from `GET /api/v1/auth/csrf/`.
2. Login and other CSRF-protected requests send the CSRF header.
3. Login returns a short-lived access JWT and sets a rotating refresh JWT in an HttpOnly cookie.
4. The client keeps the access JWT in memory and sends it as a bearer token. Refresh and logout use the cookie.

### WebSocket authentication

1. An authenticated client requests a ticket from `POST /api/v1/messages/websocket-ticket/`.
2. It connects to a direct or community WebSocket with the ticket.
3. The server hashes and consumes the ticket once, checks the user and channel membership, and applies origin validation.
4. Messages are persisted before channel-group broadcast. Direct conversations recheck participants, current connection status, and blocks.

## Runtime topology

```text
Browser -- HTTPS (required in production) --> TLS edge / Nginx
                                             |-- /api/ and /ws/ --> Django ASGI
                                             |                    |-- MySQL
                                             |                    `-- Redis (Channels/cache/Celery)
                                             `-- / --> React frontend
```

The Compose Nginx service itself listens on plain HTTP port 80 (host port 8080). Place it behind a correctly configured TLS terminator for public deployment; forwarded-protocol handling must match the actual trusted proxy topology.

## Reliability and scaling notes

- Run migrations using Django migration tooling; do not edit production schema directly.
- Use Redis for shared throttling, Channels, and Celery when running multiple application workers.
- The local in-memory channel layer and cache are for development only.
- Current list endpoints have fixed query caps in some views but do not use a consistent pagination contract. Message history should be paginated before high-volume deployment.
- Configure persistent backups, monitoring, alerting, log retention/redaction, and a real email provider before public launch.
