# Deployment guide

## Local Compose

1. Copy `.env.example` to `.env` and replace every placeholder, especially the Django, MySQL, and root database secrets.
2. Run `docker compose up --build`.
3. Open `http://localhost:8080`. Compose starts MySQL, Redis, Django, Celery worker, frontend, and Nginx; the backend container applies Django migrations at startup. Local Compose explicitly uses development settings and prints verification/reset emails to backend logs.
4. Create an administrator with `docker compose exec backend python manage.py createsuperuser`.

The Compose deployment is a local HTTP setup. It is not a public HTTPS configuration.

## Production requirements

- Terminate TLS at a trusted edge and forward the original scheme only from trusted proxy infrastructure. Confirm Nginx/Django proxy headers and health checks with the actual topology.
- Set a unique random `DJANGO_SECRET_KEY` of at least 50 characters, `DJANGO_DEBUG=0`, exact `DJANGO_ALLOWED_HOSTS`, explicit `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_COOKIE_SECURE=1`, `DJANGO_SECURE_SSL_REDIRECT=1`, and `DJANGO_HSTS_ENABLED=1`.
- Set exact HTTPS frontend origins in `DJANGO_CORS_ALLOWED_ORIGINS`; never use wildcard origins with credentials.
- Configure `FRONTEND_ORIGIN` with the HTTPS app origin, an SMTP `MAILERS["default"]` backend via the `EMAIL_*` environment variables, a TLS/SSL mode, and a provider-authorized `DEFAULT_FROM_EMAIL`. Production settings fail closed when email delivery is not configured.
- Use unique strong database credentials, private network access for MySQL/Redis, least-privilege accounts, encrypted backups, tested restoration, and managed secret storage.
- Use Redis for shared cache/throttling, Channels, and Celery. Do not scale multiple workers with in-memory channel/cache backends.
- Configure log redaction: WebSocket tickets are currently passed in query strings, and request access logs may record query strings.
- Configure monitoring, alerting, backup retention, patching, incident response, and an email provider before enabling public accounts.
- Uploads are unsupported; do not enable media routes or expose untrusted files through a public web root.

## Configuration checks

From `backend`, run:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py spectacular --urlconf config.api_v1_urls --validate --fail-on-warn --file $env:TEMP\pyconnect-openapi.yaml
```

`manage.py` defaults to development settings. For a production configuration check, load actual production environment values (including database credentials and Redis URL), then select the production module:

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.production"
python manage.py check --deploy
```

The `.env.example` deliberately opts out of HTTPS-only behavior for local HTTP; do not use those overrides for a public deployment. CI is configured to run deploy checks with production-like environment values and MySQL/Redis services. A local deploy-check attempt with CI-only credentials was rejected by the installed MySQL service, so production database validation remains unverified locally.

## Deployment limitations

Docker Compose and MySQL/Redis runtime behavior must be validated in the target environment. CI is configured to use service containers for production checks, but that workflow has not yet been executed and would not substitute for production-like end-to-end and TLS testing. Review [security controls](./security.md) and [the threat model](./threat-model.md) before launch.
