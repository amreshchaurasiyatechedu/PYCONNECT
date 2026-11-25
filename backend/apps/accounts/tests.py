import hashlib
import smtplib
from datetime import timedelta
from io import StringIO
from urllib.parse import parse_qsl, urlsplit

import pytest
from django.conf import settings
from django.core.cache import cache
from django.core import mail
from django.core.mail.backends.locmem import EmailBackend as LocmemEmailBackend
from django.core.management import call_command, CommandError
from django.test import override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils import timezone
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.emails import EmailDeliveryError, send_verification_email
from apps.messaging.models import WebSocketTicket

from .models import User
from .tokens import email_verification_token_generator


SMTP_TEST_SETTINGS = {
    "MAILERS": {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": "smtp.example.test",
                "port": 587,
                "username": "test-user",
                "password": "test-only-placeholder-not-a-credential",
                "use_tls": True,
                "use_ssl": False,
                "timeout": 10,
            },
        }
    },
    "DEFAULT_FROM_EMAIL": "PyConnect <noreply@example.test>",
}


def email_action_url(message):
    return next(part for part in message.body.split() if part.startswith("http"))


@pytest.mark.django_db
def test_api_is_available_at_v1_and_legacy_paths_and_exposes_openapi_schema():
    client = APIClient()
    assert client.get("/api/v1/auth/csrf/").status_code == 200
    assert client.get("/api/auth/csrf/").status_code == 200
    schema = client.get("/api/v1/schema/")
    assert schema.status_code == 200
    assert "/api/v1/auth/register/" in schema.data["paths"]
    assert "/api/auth/register/" not in schema.data["paths"]


@pytest.mark.django_db
@override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}})
def test_registration_creates_profile_and_rejects_weak_password():
    cache.clear()
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]
    response = client.post(
        reverse("register"),
        {"email": "new@example.com", "username": "newperson", "password": "short"},
        format="json",
    )
    assert response.status_code == 403
    response = client.post(
        reverse("register"),
        {"email": "new@example.com", "username": "newperson", "password": "short"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert response.status_code == 400
    response = client.post(
        reverse("register"),
        {"email": "new@example.com", "username": "newperson", "password": "a-strong-password-123"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert response.status_code == 201
    user = User.objects.get(email="new@example.com")
    assert user.profile.display_name == ""
    assert not user.is_active
    assert not user.email_verified
    assert len(mail.outbox) == 1
    action_url = email_action_url(mail.outbox[0])
    verify_url = urlsplit(action_url)
    assert verify_url.path == "/verify-email"
    assert not verify_url.query
    assert {"uid", "token"} == {key for key, _ in parse_qsl(verify_url.fragment)}
    assert len(mail.outbox[0].alternatives) == 1
    html_body, content_type = mail.outbox[0].alternatives[0]
    assert content_type == "text/html"
    assert f'href="{action_url}"' in html_body.replace("&amp;", "&")


@pytest.mark.django_db
@override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}})
def test_registration_rejects_duplicate_email_without_creating_another_account():
    cache.clear()
    User.objects.create_user(
        email="existing@example.com",
        username="existing",
        password="a-strong-password-123",
    )
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]

    response = client.post(
        reverse("register"),
        {"email": "existing@example.com", "username": "another", "password": "a-strong-password-123"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 400
    assert User.objects.filter(email="existing@example.com").count() == 1


@pytest.mark.django_db
@override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}})
def test_email_service_rejects_backend_that_accepts_no_messages(monkeypatch):
    user = User.objects.create_user(
        email="pending@example.com",
        username="pending",
        password="a-strong-password-123",
        is_active=False,
        email_verified=False,
    )
    monkeypatch.setattr(
        "apps.accounts.emails.EmailMultiAlternatives.send",
        lambda *args, **kwargs: 0,
    )

    with pytest.raises(EmailDeliveryError):
        send_verification_email(user)


@pytest.mark.django_db
def test_registration_surfaces_email_delivery_failure_and_keeps_account_pending(monkeypatch):
    cache.clear()

    def fail_delivery(user):
        raise smtplib.SMTPException("provider details must not reach the response")

    monkeypatch.setattr("apps.accounts.views.send_verification_email", fail_delivery)
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]
    response = client.post(
        reverse("register"),
        {"email": "pending@example.com", "username": "pending", "password": "a-strong-password-123"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 503
    assert "provider details" not in response.data["detail"]
    user = User.objects.get(email="pending@example.com")
    assert not user.is_active and not user.email_verified


@pytest.mark.django_db
@override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}})
def test_registration_refuses_console_mail_to_keep_verification_link_out_of_logs(capsys):
    cache.clear()
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]

    response = client.post(
        reverse("register"),
        {"email": "console@example.com", "username": "consoleuser", "password": "a-strong-password-123"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 503
    assert "Configure SMTP" in response.data["detail"]
    user = User.objects.get(email="console@example.com")
    assert not user.is_active and not user.email_verified
    assert "Verify your PyConnect email" not in capsys.readouterr().out


@pytest.mark.django_db
@override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}})
def test_email_verification_requires_csrf_activates_account_and_invalidates_used_token():
    user = User.objects.create_user(
        email="pending@example.com",
        username="pending",
        password="a-strong-password-123",
        is_active=False,
        email_verified=False,
    )
    payload = {
        "uid": urlsafe_base64_encode(force_bytes(user.pk)),
        "token": email_verification_token_generator.make_token(user),
    }
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]
    url = reverse("verify-email")

    login_payload = {"identifier": user.email, "password": "a-strong-password-123"}
    pending_login = client.post(
        reverse("login"),
        login_payload,
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert pending_login.status_code == 403
    assert pending_login.data["code"] == "email_unverified"
    assert client.post(url, payload, format="json").status_code == 403
    verified = client.post(url, payload, format="json", HTTP_X_CSRFTOKEN=csrf_token)
    assert verified.status_code == 200
    user.refresh_from_db()
    assert user.is_active and user.email_verified
    repeated = client.post(url, payload, format="json", HTTP_X_CSRFTOKEN=csrf_token)
    assert repeated.status_code == 400
    assert "invalid or expired" in repeated.data["detail"]
    assert client.post(
        reverse("login"),
        login_payload,
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    ).status_code == 200


@pytest.mark.django_db
@override_settings(PASSWORD_RESET_TIMEOUT=1)
def test_email_verification_rejects_expired_token(monkeypatch):
    user = User.objects.create_user(
        email="expired@example.com",
        username="expired",
        password="a-strong-password-123",
        is_active=False,
        email_verified=False,
    )
    payload = {
        "uid": urlsafe_base64_encode(force_bytes(user.pk)),
        "token": email_verification_token_generator.make_token(user),
    }
    token_timestamp = email_verification_token_generator._num_seconds(
        email_verification_token_generator._now()
    )
    monkeypatch.setattr(
        email_verification_token_generator,
        "_num_seconds",
        lambda value: token_timestamp + 2,
    )
    client = APIClient()
    response = client.post(reverse("verify-email"), payload, format="json")

    assert response.status_code == 400
    assert not User.objects.get(pk=user.pk).email_verified


@pytest.mark.django_db
def test_email_verification_rejects_invalid_token_and_does_not_activate_account():
    user = User.objects.create_user(
        email="invalid@example.com",
        username="invalid",
        password="a-strong-password-123",
        is_active=False,
        email_verified=False,
    )
    response = APIClient().post(
        reverse("verify-email"),
        {
            "uid": urlsafe_base64_encode(force_bytes(user.pk)),
            "token": "invalid-token",
        },
        format="json",
    )

    assert response.status_code == 400
    user.refresh_from_db()
    assert not user.is_active and not user.email_verified


@pytest.mark.django_db
def test_valid_token_for_already_verified_account_returns_already_verified():
    user = User.objects.create_user(
        email="verified@example.com",
        username="verified",
        password="a-strong-password-123",
        is_active=True,
        email_verified=True,
    )
    response = APIClient().post(
        reverse("verify-email"),
        {
            "uid": urlsafe_base64_encode(force_bytes(user.pk)),
            "token": email_verification_token_generator.make_token(user),
        },
        format="json",
    )

    assert response.status_code == 200
    assert response.data["detail"] == "Your email address is already verified."


@pytest.mark.django_db
@override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}})
def test_resend_verification_has_same_response_for_existing_and_unknown_addresses():
    cache.clear()
    User.objects.create_user(
        email="pending@example.com",
        username="pending",
        password="a-strong-password-123",
        is_active=False,
        email_verified=False,
    )
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]

    existing = client.post(
        reverse("resend-verification"),
        {"email": "pending@example.com"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    unknown = client.post(
        reverse("resend-verification"),
        {"email": "unknown@example.com"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert existing.status_code == unknown.status_code == 202
    assert existing.data == unknown.data
    assert len(mail.outbox) == 1


@pytest.mark.django_db
@override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}})
def test_console_resend_response_does_not_claim_inbox_delivery():
    cache.clear()
    User.objects.create_user(
        email="pending@example.com",
        username="pending",
        password="a-strong-password-123",
        is_active=False,
        email_verified=False,
    )
    client = APIClient()

    existing = client.post(reverse("resend-verification"), {"email": "pending@example.com"}, format="json")
    unknown = client.post(reverse("resend-verification"), {"email": "unknown@example.com"}, format="json")

    assert existing.status_code == unknown.status_code == 202
    assert existing.data == unknown.data
    assert "out of server logs" in existing.data["detail"]


@pytest.mark.django_db
def test_resend_verification_requires_csrf_and_is_rate_limited():
    cache.clear()
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]
    payload = {"email": "unknown@example.com"}

    assert client.post(reverse("resend-verification"), payload, format="json").status_code == 403
    for _ in range(5):
        response = client.post(
            reverse("resend-verification"),
            payload,
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        assert response.status_code == 202

    limited = client.post(
        reverse("resend-verification"),
        payload,
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert limited.status_code == 429


@pytest.mark.django_db
def test_resend_delivery_failure_is_logged_without_account_enumeration(monkeypatch, caplog):
    cache.clear()
    User.objects.create_user(
        email="pending@example.com",
        username="pending",
        password="a-strong-password-123",
        is_active=False,
        email_verified=False,
    )

    def fail_delivery(user):
        raise smtplib.SMTPException("smtp credential detail must not be logged")

    monkeypatch.setattr("apps.accounts.views.send_verification_email", fail_delivery)
    client = APIClient()
    existing = client.post(
        reverse("resend-verification"),
        {"email": "pending@example.com"},
        format="json",
    )
    unknown = client.post(
        reverse("resend-verification"),
        {"email": "unknown@example.com"},
        format="json",
    )

    assert existing.status_code == unknown.status_code == 202
    assert existing.data == unknown.data
    assert "action=verification_resend" in caplog.text
    assert "SMTPException" in caplog.text
    assert "smtp credential detail" not in caplog.text


@pytest.mark.django_db
@override_settings(**SMTP_TEST_SETTINGS)
def test_test_email_command_reports_authentication_and_server_acceptance(monkeypatch):
    connection = LocmemEmailBackend()
    connection.open = lambda: True
    monkeypatch.setattr(
        "apps.accounts.management.commands.test_email.get_connection",
        lambda **kwargs: connection,
    )
    stdout = StringIO()
    stderr = StringIO()

    call_command("test_email", "recipient@example.test", stdout=stdout, stderr=stderr)

    output = stdout.getvalue()
    assert "SMTP connection: succeeded" in output
    assert "SMTP authentication: succeeded" in output
    assert "SMTP server accepted message: YES" in output
    assert "does not guarantee inbox delivery" in output
    assert "test-only-placeholder-not-a-credential" not in output + stderr.getvalue()
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["recipient@example.test"]
    assert len(mail.outbox[0].alternatives) == 1


@pytest.mark.django_db
@override_settings(**SMTP_TEST_SETTINGS)
def test_test_email_command_reports_authentication_failure_without_secrets(monkeypatch):
    connection = LocmemEmailBackend()

    def reject_authentication():
        raise smtplib.SMTPAuthenticationError(535, b"private-provider-response")

    connection.open = reject_authentication
    monkeypatch.setattr(
        "apps.accounts.management.commands.test_email.get_connection",
        lambda **kwargs: connection,
    )
    stdout = StringIO()
    stderr = StringIO()

    with pytest.raises(CommandError, match="Google App Password"):
        call_command("test_email", "recipient@example.test", stdout=stdout, stderr=stderr)

    assert "SMTP authentication: FAILED" in stderr.getvalue()
    assert "private-provider-response" not in stdout.getvalue() + stderr.getvalue()
    assert "test-only-placeholder-not-a-credential" not in stdout.getvalue() + stderr.getvalue()


def test_test_email_command_rejects_console_backend():
    with override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}):
        with pytest.raises(CommandError, match="SMTP is not configured"):
            call_command("test_email", "recipient@example.test")


@pytest.mark.parametrize(
    ("option_name", "value", "expected_error"),
    [
        ("host", "", "EMAIL_HOST"),
        ("username", "", "EMAIL_HOST_USER"),
        ("password", "", "EMAIL_HOST_PASSWORD"),
        ("use_tls", False, "Enable exactly one"),
        ("port", 65536, "between 1 and 65535"),
    ],
)
def test_test_email_command_rejects_incomplete_smtp_configuration(
    monkeypatch,
    option_name,
    value,
    expected_error,
):
    options = dict(SMTP_TEST_SETTINGS["MAILERS"]["default"]["OPTIONS"])
    options[option_name] = value
    with override_settings(
        MAILERS={
            "default": {
                "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
                "OPTIONS": options,
            }
        },
        DEFAULT_FROM_EMAIL=SMTP_TEST_SETTINGS["DEFAULT_FROM_EMAIL"],
    ):
        monkeypatch.setattr(
            "apps.accounts.management.commands.test_email.get_connection",
            lambda **kwargs: pytest.fail("SMTP must not be contacted with invalid settings"),
        )
        with pytest.raises(CommandError, match=expected_error):
            call_command("test_email", "recipient@example.test")


@pytest.mark.django_db
@override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}})
def test_password_reset_is_non_enumerating_single_use_and_revokes_refresh_sessions():
    cache.clear()
    user = User.objects.create_user(
        email="reset@example.com",
        username="resetuser",
        password="a-strong-password-123",
    )
    refresh = RefreshToken.for_user(user)
    refresh["session_version"] = user.session_version
    old_refresh = str(refresh)
    old_access = str(refresh.access_token)
    WebSocketTicket.objects.create(
        user=user,
        digest=hashlib.sha256(b"pending-websocket-ticket").hexdigest(),
        expires_at=timezone.now() + timedelta(seconds=60),
    )
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]
    client.cookies[settings.REFRESH_COOKIE_NAME] = old_refresh

    assert client.post(
        reverse("password-reset"),
        {"email": user.email},
        format="json",
    ).status_code == 403
    assert client.post(
        reverse("password-reset-confirm"),
        [],
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    ).status_code == 400
    existing = client.post(
        reverse("password-reset"),
        {"email": user.email},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    unknown = client.post(
        reverse("password-reset"),
        {"email": "unknown@example.com"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert existing.status_code == unknown.status_code == 202
    assert existing.data == unknown.data
    assert len(mail.outbox) == 1

    action_url = email_action_url(mail.outbox[0])
    parsed_url = urlsplit(action_url)
    assert parsed_url.path == "/password-reset/confirm"
    assert not parsed_url.query
    payload = dict(parse_qsl(parsed_url.fragment))
    payload["new_password"] = "new-strong-password-456"
    reset = client.post(
        reverse("password-reset-confirm"),
        payload,
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert reset.status_code == 200
    user.refresh_from_db()
    assert user.check_password(payload["new_password"])
    assert not WebSocketTicket.objects.filter(user=user).exists()

    replay = client.post(
        reverse("password-reset-confirm"),
        payload,
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert replay.status_code == 400
    stale_session = client.get(
        reverse("my-profile"),
        HTTP_AUTHORIZATION=f"Bearer {old_access}",
    )
    assert stale_session.status_code == 401
    assert client.post(
        reverse("refresh"),
        {},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    ).status_code == 401


@pytest.mark.django_db
def test_login_has_a_dedicated_rate_limit():
    cache.clear()
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]
    credentials = {"identifier": "unknown-user", "password": "a-strong-password-123"}
    for _ in range(5):
        response = client.post(reverse("login"), credentials, format="json", HTTP_X_CSRFTOKEN=csrf_token)
        assert response.status_code == 401

    limited = client.post(reverse("login"), credentials, format="json", HTTP_X_CSRFTOKEN=csrf_token)
    assert limited.status_code == 429


@pytest.mark.django_db
def test_refresh_for_deleted_user_returns_unauthorized():
    user = User.objects.create_user(email="removed@example.com", username="removed", password="long-password-123")
    refresh = str(RefreshToken.for_user(user))
    user.delete()

    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]
    client.cookies[settings.REFRESH_COOKIE_NAME] = refresh
    response = client.post(reverse("refresh"), {}, format="json", HTTP_X_CSRFTOKEN=csrf_token)

    assert response.status_code == 401


@pytest.mark.django_db
def test_refresh_rejects_missing_invalid_and_expired_credentials():
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]
    refresh_url = reverse("refresh")

    missing = client.post(
        refresh_url,
        {},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert missing.status_code == 401

    client.cookies[settings.REFRESH_COOKIE_NAME] = "not-a-refresh-token"
    invalid = client.post(
        refresh_url,
        {},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert invalid.status_code == 401

    user = User.objects.create_user(
        email="expired-refresh@example.com",
        username="expiredrefresh",
        password="a-very-strong-password-123",
    )
    expired_token = RefreshToken.for_user(user)
    expired_token["exp"] = int(timezone.now().timestamp()) - 1
    client.cookies[settings.REFRESH_COOKIE_NAME] = str(expired_token)
    expired = client.post(
        refresh_url,
        {},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert expired.status_code == 401


@pytest.mark.django_db
def test_profile_can_be_private_and_user_can_update_own_profile():
    user = User.objects.create_user(email="member@example.com", username="member", password="long-password-123")
    client = APIClient()
    client.force_authenticate(user)
    response = client.patch(reverse("my-profile"), {"display_name": "A member", "visibility": "private"}, format="json")
    assert response.status_code == 200
    assert response.data["visibility"] == "private"
    assert user.profile.display_name == "A member"


@pytest.mark.django_db
def test_csrf_response_reports_only_refresh_cookie_presence():
    user = User.objects.create_user(
        email="csrf-refresh@example.com",
        username="csrfrefresh",
        password="a-very-strong-password-123",
    )
    client = APIClient(enforce_csrf_checks=True)

    anonymous = client.get(reverse("csrf"))
    assert anonymous.status_code == 200
    assert anonymous.data["hasRefreshSession"] is False

    client.cookies[settings.REFRESH_COOKIE_NAME] = str(RefreshToken.for_user(user))
    with_refresh_cookie = client.get(reverse("csrf"))
    assert with_refresh_cookie.data["hasRefreshSession"] is True


@pytest.mark.django_db
def test_login_requires_csrf_and_refresh_cookie_is_http_only_and_rotated():
    cache.clear()
    user = User.objects.create_user(
        email="secure@example.com",
        username="secureuser",
        password="a-very-strong-password-123",
    )
    client = APIClient(enforce_csrf_checks=True)
    csrf_response = client.get(reverse("csrf"))
    csrf_token = csrf_response.data["csrfToken"]

    login_url = reverse("login")
    credentials = {"email": user.email, "password": "a-very-strong-password-123"}
    assert client.post(login_url, credentials, format="json").status_code == 403
    response = client.post(login_url, credentials, format="json", HTTP_X_CSRFTOKEN=csrf_token)
    assert response.status_code == 200
    original_refresh = client.cookies[settings.REFRESH_COOKIE_NAME].value
    assert client.cookies[settings.REFRESH_COOKIE_NAME]["httponly"]
    assert client.cookies[settings.REFRESH_COOKIE_NAME]["path"] == "/api/"
    assert not client.cookies[settings.REFRESH_COOKIE_NAME]["max-age"]

    refreshed = client.post(reverse("refresh"), {}, format="json", HTTP_X_CSRFTOKEN=csrf_token)
    assert refreshed.status_code == 200
    rotated_refresh = client.cookies[settings.REFRESH_COOKIE_NAME].value
    assert rotated_refresh != original_refresh
    assert not client.cookies[settings.REFRESH_COOKIE_NAME]["max-age"]
    client.cookies[settings.REFRESH_COOKIE_NAME] = original_refresh
    assert client.post(reverse("refresh"), {}, format="json", HTTP_X_CSRFTOKEN=csrf_token).status_code == 401


@pytest.mark.django_db
def test_login_rejects_wrong_password_and_requires_verification():
    cache.clear()
    password = "a-very-strong-password-123"
    user = User.objects.create_user(
        email="pending@example.com",
        username="pending",
        password=password,
        is_active=False,
        email_verified=False,
    )
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]

    wrong_password = client.post(
        reverse("login"),
        {"identifier": user.email, "password": "a-different-password-456"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert wrong_password.status_code == 401

    pending_login = client.post(
        reverse("login"),
        {"identifier": user.email, "password": password},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert pending_login.status_code == 403
    assert pending_login.data == {
        "code": "email_unverified",
        "detail": "Verify your email address before signing in.",
    }
    user.refresh_from_db()
    assert not user.is_active
    assert not user.email_verified
    assert settings.REFRESH_COOKIE_NAME not in client.cookies


@pytest.mark.django_db
def test_logout_revokes_refresh_cookie_and_clears_it():
    cache.clear()
    user = User.objects.create_user(
        email="logout@example.com",
        username="logoutuser",
        password="a-very-strong-password-123",
    )
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]
    logged_in = client.post(
        reverse("login"),
        {"identifier": user.email, "password": "a-very-strong-password-123"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert logged_in.status_code == 200
    refresh_cookie = client.cookies[settings.REFRESH_COOKIE_NAME].value

    logout = client.post(
        reverse("logout"),
        {},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert logout.status_code == 204
    assert client.cookies[settings.REFRESH_COOKIE_NAME]["max-age"] == 0

    client.cookies[settings.REFRESH_COOKIE_NAME] = refresh_cookie
    assert client.post(
        reverse("refresh"),
        {},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    ).status_code == 401


@pytest.mark.django_db
def test_login_accepts_username_and_remember_me_persists_rotated_cookie():
    cache.clear()
    user = User.objects.create_user(
        email="remember@example.com",
        username="remembered",
        password="a-very-strong-password-123",
    )
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("csrf")).data["csrfToken"]

    response = client.post(
        reverse("login"),
        {"identifier": user.username, "password": "a-very-strong-password-123", "remember_me": True},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert response.status_code == 200
    assert client.cookies[settings.REFRESH_COOKIE_NAME]["max-age"] == int(
        settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()
    )

    refreshed = client.post(reverse("refresh"), {}, format="json", HTTP_X_CSRFTOKEN=csrf_token)
    assert refreshed.status_code == 200
    assert client.cookies[settings.REFRESH_COOKIE_NAME]["max-age"] == int(
        settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()
    )
