import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client

BACKEND_DIR = Path(__file__).resolve().parent.parent
PRODUCTION_ENV = {
    "DJANGO_SETTINGS_MODULE": "config.settings.production",
    "DJANGO_DEBUG": "0",
    "DJANGO_SECRET_KEY": "test-only-secret-key-that-is-long-enough-for-production-settings",
    "DJANGO_ALLOWED_HOSTS": "pyconnect.example.test",
    "MYSQL_HOST": "127.0.0.1",
    "MYSQL_DATABASE": "pyconnect",
    "MYSQL_USER": "pyconnect",
    "MYSQL_PASSWORD": "test-only-password",
    "REDIS_URL": "redis://127.0.0.1:6379/0",
    "DJANGO_CORS_ALLOWED_ORIGINS": "https://pyconnect.example.test",
    "FRONTEND_ORIGIN": "https://pyconnect.example.test",
    "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    "EMAIL_HOST": "smtp.example.test",
    "EMAIL_USE_TLS": "1",
    "EMAIL_USE_SSL": "0",
    "DEFAULT_FROM_EMAIL": "PyConnect <noreply@example.test>",
    "DJANGO_COOKIE_SECURE": "1",
    "DJANGO_SECURE_SSL_REDIRECT": "1",
    "DJANGO_HSTS_ENABLED": "1",
}


def test_root_redirects_to_configured_frontend():
    response = Client().get("/")

    assert response.status_code == 302
    assert response["Location"] == settings.FRONTEND_ORIGIN


def load_production_settings(overrides=None, command="import django; django.setup()"):
    environment = os.environ.copy()
    environment.update(PRODUCTION_ENV)
    if overrides:
        environment.update(overrides)
    return subprocess.run(
        [sys.executable, "-c", command],
        cwd=BACKEND_DIR,
        env=environment,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


@pytest.mark.parametrize(
    ("overrides", "expected_error"),
    [
        ({"DJANGO_DEBUG": "1"}, "DJANGO_DEBUG must be disabled"),
        ({"DJANGO_SECRET_KEY": ""}, "non-placeholder DJANGO_SECRET_KEY"),
        ({"DJANGO_ALLOWED_HOSTS": "*"}, "Wildcard hosts"),
        ({"MYSQL_HOST": ""}, "MYSQL_HOST must point to a MySQL 8 server"),
        ({"REDIS_URL": ""}, "REDIS_URL must point to Redis"),
        ({"DJANGO_CORS_ALLOWED_ORIGINS": "*"}, "Wildcard CORS origins"),
        ({"FRONTEND_ORIGIN": "https://other.example.test"}, "FRONTEND_ORIGIN must be included"),
        (
            {
                "FRONTEND_ORIGIN": "http://pyconnect.example.test",
                "DJANGO_CORS_ALLOWED_ORIGINS": "http://pyconnect.example.test",
            },
            "FRONTEND_ORIGIN must be an HTTPS origin",
        ),
        (
            {
                "FRONTEND_ORIGIN": "https://pyconnect.example.test/app",
                "DJANGO_CORS_ALLOWED_ORIGINS": "https://pyconnect.example.test/app",
            },
            "FRONTEND_ORIGIN must be an HTTPS origin",
        ),
        ({"EMAIL_HOST": ""}, "Configure an SMTP EMAIL_BACKEND"),
        ({"EMAIL_PORT": "not-a-port"}, "EMAIL_PORT must be an integer"),
        ({"EMAIL_USE_TLS": "0"}, "Enable exactly one"),
        ({"EMAIL_USE_SSL": "1"}, "Enable exactly one"),
        ({"DEFAULT_FROM_EMAIL": "PyConnect <noreply@localhost>"}, "DEFAULT_FROM_EMAIL"),
        ({"DEFAULT_FROM_EMAIL": ""}, "DEFAULT_FROM_EMAIL"),
        ({"PASSWORD_RESET_TIMEOUT": "0"}, "PASSWORD_RESET_TIMEOUT must be a positive number"),
    ],
)
def test_production_settings_reject_unsafe_configuration(overrides, expected_error):
    result = load_production_settings(overrides)

    assert result.returncode != 0
    assert expected_error in result.stderr


def test_production_settings_enable_secure_defaults():
    command = (
        "import django; django.setup(); "
        "from django.conf import settings; "
        "print(settings.DEBUG, settings.SESSION_COOKIE_SECURE, "
        "settings.SECURE_SSL_REDIRECT, settings.SECURE_HSTS_SECONDS)"
    )
    result = load_production_settings(command=command)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False True True 31536000"
