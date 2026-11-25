import os

from django.core.exceptions import ImproperlyConfigured

from .base import *

DEBUG = env_bool("DJANGO_DEBUG", True)
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or "local-only-insecure-key-change-before-deploy"
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

secure_cookies = env_bool("DJANGO_COOKIE_SECURE", False)
CSRF_COOKIE_SECURE = secure_cookies
SESSION_COOKIE_SECURE = secure_cookies
REFRESH_COOKIE_SECURE = secure_cookies
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
SECURE_HSTS_SECONDS = 31536000 if env_bool("DJANGO_HSTS_ENABLED", False) else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = SECURE_HSTS_SECONDS > 0
CELERY_TASK_ALWAYS_EAGER = DEBUG and not os.environ.get("REDIS_URL")

if MAILERS["default"]["BACKEND"] == "django.core.mail.backends.smtp.EmailBackend":
    smtp_options = MAILERS["default"]["OPTIONS"]
    if not smtp_options["host"]:
        raise ImproperlyConfigured("Set EMAIL_HOST when using the SMTP email backend.")
    if smtp_options["use_tls"] == smtp_options["use_ssl"]:
        raise ImproperlyConfigured("Enable exactly one of EMAIL_USE_TLS or EMAIL_USE_SSL for SMTP.")
    if not DEFAULT_FROM_EMAIL or "@localhost" in DEFAULT_FROM_EMAIL.lower():
        raise ImproperlyConfigured("Set DEFAULT_FROM_EMAIL to an address authorized by your email provider.")
    if bool(smtp_options["username"]) != bool(smtp_options["password"]):
        raise ImproperlyConfigured("Set both EMAIL_HOST_USER and EMAIL_HOST_PASSWORD, or neither.")
