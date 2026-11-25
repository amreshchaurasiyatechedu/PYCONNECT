import os
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

from .base import *

if env_bool("DJANGO_DEBUG", False):
    raise ImproperlyConfigured("DJANGO_DEBUG must be disabled when using production settings.")

secret_key = os.environ.get("DJANGO_SECRET_KEY")
if not secret_key or len(secret_key) < 50 or secret_key.startswith("replace"):
    raise ImproperlyConfigured("Set a non-placeholder DJANGO_SECRET_KEY with at least 50 characters in production.")
if not os.environ.get("DJANGO_ALLOWED_HOSTS") or not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Set DJANGO_ALLOWED_HOSTS to the production hostnames.")
if "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("Wildcard hosts are not allowed in production.")
if not os.environ.get("MYSQL_HOST"):
    raise ImproperlyConfigured("MYSQL_HOST must point to a MySQL 8 server in production.")
if not os.environ.get("REDIS_URL"):
    raise ImproperlyConfigured("REDIS_URL must point to Redis in production.")
if not os.environ.get("DJANGO_CORS_ALLOWED_ORIGINS") or not CORS_ALLOWED_ORIGINS:
    raise ImproperlyConfigured("Set DJANGO_CORS_ALLOWED_ORIGINS to explicit production origins.")
if "*" in CORS_ALLOWED_ORIGINS:
    raise ImproperlyConfigured("Wildcard CORS origins are not allowed in production.")
if not FRONTEND_ORIGIN or FRONTEND_ORIGIN not in CORS_ALLOWED_ORIGINS:
    raise ImproperlyConfigured("FRONTEND_ORIGIN must be included in DJANGO_CORS_ALLOWED_ORIGINS.")
frontend_url = urlsplit(FRONTEND_ORIGIN)
if frontend_url.scheme != "https" or not frontend_url.netloc or frontend_url.path or frontend_url.query or frontend_url.fragment:
    raise ImproperlyConfigured("FRONTEND_ORIGIN must be an HTTPS origin without a path.")
default_mailer = MAILERS["default"]
mailer_options = default_mailer["OPTIONS"]
if default_mailer["BACKEND"] != "django.core.mail.backends.smtp.EmailBackend" or not mailer_options["host"]:
    raise ImproperlyConfigured("Configure an SMTP EMAIL_BACKEND and EMAIL_HOST in production.")
if mailer_options["use_tls"] == mailer_options["use_ssl"]:
    raise ImproperlyConfigured("Enable exactly one of EMAIL_USE_TLS or EMAIL_USE_SSL in production.")
if not DEFAULT_FROM_EMAIL or "@localhost" in DEFAULT_FROM_EMAIL:
    raise ImproperlyConfigured("Set DEFAULT_FROM_EMAIL to an address configured with your production email provider.")
if PASSWORD_RESET_TIMEOUT <= 0:
    raise ImproperlyConfigured("PASSWORD_RESET_TIMEOUT must be a positive number of seconds.")

DEBUG = False
SECRET_KEY = secret_key
secure_cookies = env_bool("DJANGO_COOKIE_SECURE", True)
CSRF_COOKIE_SECURE = secure_cookies
SESSION_COOKIE_SECURE = secure_cookies
REFRESH_COOKIE_SECURE = secure_cookies
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
SECURE_HSTS_SECONDS = 31536000 if env_bool("DJANGO_HSTS_ENABLED", True) else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = SECURE_HSTS_SECONDS > 0
CELERY_TASK_ALWAYS_EAGER = False
