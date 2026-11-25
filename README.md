# PyConnect

**Connect. Communicate. Stay Safe.**

PyConnect is a privacy-conscious community platform foundation. It provides practical account, connection, messaging, community, blocking, and reporting controls; it does not guarantee that every interaction is safe.

## Stack

- React, Vite, Tailwind CSS, React Router, Axios, Zustand, React Hook Form, Zod
- Django, Django REST Framework, Django Channels, Celery
- MySQL 8 and Redis in Docker Compose; SQLite is available for local tests
- Nginx reverse proxy and GitHub Actions CI
- Shared Django configuration in `config/settings/base.py`, with separate development and production modules

`manage.py` and tests default to `config.settings.development` (SQLite unless `MYSQL_HOST` is set). The backend image defaults to `config.settings.production`; local Compose explicitly selects development settings for its HTTP-only setup. Production settings require a strong secret, explicit HTTPS hosts/origins, MySQL, Redis, and configured TLS SMTP delivery.

## Run locally

1. Copy `.env.example` to `.env` for Docker Compose. Django also loads this root `.env` for direct local runs; process environment variables take precedence. The default development console backend is not used to send messages because it would write verification links to server logs; without SMTP, registration returns `503` and accounts remain pending. For inbox delivery, configure SMTP as below. For public deployment, set `FRONTEND_ORIGIN` and `DJANGO_CORS_ALLOWED_ORIGINS` to the HTTPS app origin, enable secure cookies/redirects/HSTS, and replace every example secret.
2. Run `docker compose up --build`.
3. Open `http://localhost:8080`.

The canonical REST API is `/api/v1/`; interactive OpenAPI docs are at `/api/v1/docs/`. The prior `/api/` REST paths remain as compatibility aliases. When running Django directly, opening `http://127.0.0.1:8000/` redirects to the configured frontend origin. The Channels WebSocket endpoints are `/ws/conversations/<conversation_id>/` and `/ws/communities/<community_id>/`. Django migrations run at container startup. Create an administrator with `docker compose exec backend python manage.py createsuperuser`.

For Windows local development without Docker, use PowerShell from the project root:

```powershell
py -3.15 -m venv .venv
$env:AUTOBAHN_USE_NVX = "0"
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Push-Location backend
& ..\.venv\Scripts\python.exe manage.py migrate
& ..\.venv\Scripts\python.exe manage.py runserver
```

In another terminal, run `npm install` and `npm run dev` from `frontend`. Vite proxies `/api` and `/ws` to Django. Set `VITE_API_URL` or `VITE_WS_URL` if you use another API origin.

### Configure Gmail verification email (local development)

1. Enable 2-Step Verification on the Google account, then create an App Password. Use the generated App Password, not your Google account password; keep it private and do not commit it.
2. In the ignored root `.env`, set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST=smtp.gmail.com`, `EMAIL_PORT=587`, `EMAIL_HOST_USER` to the full Gmail address, `EMAIL_HOST_PASSWORD` to the 16-character App Password (without spaces), `EMAIL_USE_TLS=1`, and `EMAIL_USE_SSL=0`.
3. Set `DEFAULT_FROM_EMAIL` to `PyConnect <your-same-gmail-address>` and, when using the Windows/Vite setup above, `FRONTEND_ORIGIN=http://localhost:5173`. Remove or blank `MYSQL_HOST` when running Django directly without Docker so development uses SQLite.
4. From `backend`, run `..\.venv\Scripts\python.exe manage.py test_email recipient@example.com`; the command checks configuration, SMTP connectivity/authentication, and whether the server accepts a token-free diagnostic message. It never prints credentials or provider response text.
5. Restart Django after changing `.env`. Registration reports SMTP delivery errors as `503`; resend keeps an enumeration-safe response and records failures in the backend log. Pending or unverified accounts cannot sign in; after SMTP is configured, use the verification resend control on registration or the login verification prompt. A provider accepting a message does not guarantee inbox delivery, so also check spam and the provider account's delivery status.

## Security notes

- Production settings require a strong `DJANGO_SECRET_KEY`, disable debug mode, and restrict `DJANGO_ALLOWED_HOSTS`.
- Refresh tokens are stored in HttpOnly cookies; access tokens remain in client memory. Sign-in accepts an email address or username. “Remember me” opts into a persistent refresh cookie; otherwise it is a browser-session cookie.
- Direct-message WebSockets relay authenticated, participant-only typing status; the UI expires stale indicators automatically.
- The Compose example leaves secure cookies disabled for local HTTP. Enable secure cookies and TLS redirection behind HTTPS in deployment.
- Configure HTTPS at the edge, a real email delivery provider, object storage, backups, and monitoring before public deployment.
- The initial media endpoint intentionally does not accept uploads. Add validated object-storage uploads before enabling profile images.
- Review the deployment and moderation policies for your jurisdiction and threat model; reporting and blocking are tools, not guarantees.
- The current implementation is an MVP foundation, not the full requested production feature set. Known gaps and verification status are tracked in [docs/security.md](./docs/security.md) and [docs/threat-model.md](./docs/threat-model.md).

## Engineering documentation

- [Architecture](./docs/architecture.md)
- [Database schema](./docs/database-schema.md)
- [API documentation](./docs/api-documentation.md)
- [Security verification](./docs/security.md)
- [Threat model](./docs/threat-model.md)
- [Deployment](./docs/deployment.md)
- [Implementation checklist and phase status](./docs/implementation-checklist.md)

## Checks

- Backend: `cd backend; pytest`
- Frontend: `cd frontend; npm test` and `npm run build`
- Browser smoke test: from `frontend`, run `npx playwright install chromium` and `npm run test:e2e`. Playwright starts the local Django and Vite servers.
