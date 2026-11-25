# API documentation

## Base paths and schema

- Canonical REST base: `/api/v1/`
- Interactive docs: `/api/v1/docs/`
- OpenAPI schema: `/api/v1/schema/`
- Compatibility aliases: `/api/` exposes the same HTTP endpoints but is not included in the v1 OpenAPI document.

The schema can be validated locally from `backend`:

```powershell
python manage.py spectacular --urlconf config.api_v1_urls --validate --fail-on-warn --file $env:TEMP\pyconnect-openapi.yaml
```

## Authentication and request conventions

Protected HTTP routes use `Authorization: Bearer <access-token>`. The short-lived access token is returned by login/refresh and should be kept in client memory. Refresh and logout use the `pyconnect_refresh` HttpOnly cookie. Obtain a CSRF token from `GET /api/v1/auth/csrf/` and send it in `X-CSRFToken` on CSRF-protected requests.

Responses are ordinary DRF JSON objects/lists. Validation errors use DRF's field-error shape; authentication and permission errors use DRF's `detail` shape. A single normalized error envelope and a shared pagination contract have not yet been introduced. JSON request bodies are used unless otherwise stated. The server's HTTP status code is authoritative.

## Authentication and profile

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/auth/csrf/` | Set/return CSRF token |
| POST | `/api/v1/auth/register/` | Register with email, username, password; sends verification email and does not sign in |
| POST | `/api/v1/auth/verify-email/` | Verify an account using `uid` and `token` |
| POST | `/api/v1/auth/verify-email/resend/` | Request another verification email using `email` |
| POST | `/api/v1/auth/password-reset/` | Request password reset instructions using `email` |
| POST | `/api/v1/auth/password-reset/confirm/` | Reset using `uid`, `token`, and `new_password` |
| POST | `/api/v1/auth/login/` | Login with `identifier` or `email`, password, optional `remember_me` |
| POST | `/api/v1/auth/refresh/` | Rotate refresh cookie and return access token |
| POST | `/api/v1/auth/logout/` | Blacklist refresh token and clear cookie |
| GET, PATCH | `/api/v1/auth/me/` | Read/update current profile |

Registration creates an inactive account until its verification link is used. Verification and password-reset links carry `uid` and token values in the URL fragment; the frontend reads them and posts them to the API, keeping them out of HTTP request paths and query strings. Both token types expire according to `PASSWORD_RESET_TIMEOUT` (one hour by default). Verification resend and password-reset requests return the same `202` response whether or not an eligible account exists. Password reset tokens become invalid after use and increment the user's session version to invalidate existing access tokens, blacklist refresh tokens, and close WebSocket sessions.

Local development defaults to Django's console backend, but the email service refuses to send through it because it would expose verification links in server logs. Without SMTP, registration leaves an account inactive and returns `503`. The root `.env` is loaded for direct local runs (existing process environment values take precedence). To deliver mail, select Django's SMTP backend and configure `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, exactly one of `EMAIL_USE_TLS` or `EMAIL_USE_SSL`, and a provider-authorized `DEFAULT_FROM_EMAIL`. Production additionally requires an HTTPS `FRONTEND_ORIGIN`. Email messages include HTML and plain-text alternatives. Successful registration says the backend accepted the message; provider acceptance does not confirm inbox delivery. Resend and password-reset endpoints retain the same `202` response for known and unknown accounts; delivery failures are logged without provider response text, credentials, or message tokens. Verification tokens expire according to `PASSWORD_RESET_TIMEOUT` (one hour by default) and become invalid after activation.

## Social

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/social/users/?q=...` | Search visible users |
| GET, POST | `/api/v1/social/connections/` | List requests or create a request with `recipient_id` |
| POST | `/api/v1/social/connections/{id}/respond/` | Accept/decline with `action` |
| GET, POST | `/api/v1/social/blocks/` | List or block with `user_id` |
| DELETE | `/api/v1/social/blocks/{user_id}/` | Unblock |
| POST | `/api/v1/social/reports/` | Report a user |

## Direct messaging

| Method | Path | Purpose |
| --- | --- | --- |
| GET, POST | `/api/v1/messages/conversations/` | List or create a conversation with `user_id` |
| GET, POST | `/api/v1/messages/conversations/{id}/messages/` | Read or send a message with `content` |
| POST | `/api/v1/messages/websocket-ticket/` | Issue short-lived single-use WebSocket ticket |

Direct WebSocket URL: `/ws/conversations/{conversation_id}/?ticket={ticket}`. JSON message events use `{"content":"..."}`; typing events use `{"type":"typing","is_typing":true|false}`.

## Communities and notifications

| Method | Path | Purpose |
| --- | --- | --- |
| GET, POST | `/api/v1/communities/` | List public communities or create a public/private community |
| GET | `/api/v1/communities/mine/` | List current user's memberships |
| DELETE | `/api/v1/communities/{id}/` | Owner deletes community |
| POST, DELETE | `/api/v1/communities/{id}/join/` | Join a public community or leave a community |
| GET | `/api/v1/communities/{id}/membership/` | Check current membership |
| GET | `/api/v1/communities/{id}/members/?page=1&q=` | Paginated member list; search by username/display name |
| PATCH, DELETE | `/api/v1/communities/{id}/members/{user_id}/` | Owner changes member roles; owner/moderator removes eligible members |
| GET | `/api/v1/communities/{id}/invite-candidates/?q=` | Search eligible invitees |
| GET, POST | `/api/v1/communities/{id}/invitations/` | List pending invitations or invite a user by `invitee_id` |
| GET | `/api/v1/communities/invitations/` | List invitations for the current user |
| POST | `/api/v1/communities/invitations/{id}/accept/` | Accept a recipient-specific invitation |
| POST | `/api/v1/communities/invitations/{id}/decline/` | Decline a recipient-specific invitation |
| DELETE | `/api/v1/communities/invitations/{id}/` | Inviter or community manager cancels a pending invitation |
| POST | `/api/v1/communities/{id}/share-link/` | Create/retrieve a public URL or one-use private invite link |
| DELETE | `/api/v1/communities/{id}/share-link/` | Revoke active private share links |
| POST | `/api/v1/communities/invitations/share/accept/` | Accept a private share invitation with `{ "token": "..." }` |
| PATCH | `/api/v1/communities/{id}/settings/` | Owner updates community settings |
| POST | `/api/v1/communities/{id}/transfer-ownership/` | Owner transfers ownership to a current member |
| GET, POST | `/api/v1/communities/{id}/messages/` | Read or send community messages |
| GET | `/api/v1/notifications/` | List current user's notifications |
| POST | `/api/v1/notifications/{id}/read/` | Mark one notification read |

Community WebSocket URL: `/ws/communities/{community_id}/?ticket={ticket}`. Events use the same `content` message field.

Membership and invitation APIs require authentication. Private communities cannot be joined through the public join endpoint. Invitation and share-link tokens expire after seven days; private share tokens are stored as SHA-256 digests, are returned only when created, and are single-use. Owner-only actions include role changes, ownership transfer, and community deletion. Moderators may invite users and remove regular members. Member and invitation listings are page-number paginated.

## Limitations

Endpoints enforce authentication and object access in the backend, but endpoint coverage is not equivalent to the full requested API. There is no public profile-by-username endpoint, connection-request cancel route, report-message/group route, attachment API, feed API, admin moderation API, or notification-preference API. Not all lists are paginated. Do not treat missing routes as implicitly supported.
