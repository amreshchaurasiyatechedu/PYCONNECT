from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from .tokens import email_verification_token_generator


class EmailDeliveryError(Exception):
    pass


def _send_email(subject, template_name, context, recipient, connection=None):
    if settings.MAILERS["default"]["BACKEND"] == "django.core.mail.backends.console.EmailBackend":
        raise EmailDeliveryError("Console email delivery is disabled to protect verification links.")

    message = EmailMultiAlternatives(
        subject,
        render_to_string(f"accounts/email/{template_name}.txt", context),
        settings.DEFAULT_FROM_EMAIL,
        [recipient],
        connection=connection,
    )
    message.attach_alternative(
        render_to_string(f"accounts/email/{template_name}.html", context),
        "text/html",
    )
    sent_count = message.send(fail_silently=False)
    if sent_count != 1:
        raise EmailDeliveryError("The email backend did not accept the message.")
    return sent_count


def _action_url(path, user, token):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    fragment = urlencode({"uid": uid, "token": token})
    return f"{settings.FRONTEND_ORIGIN.rstrip('/')}{path}#{fragment}"


def send_verification_email(user):
    action_url = _action_url(
        "/verify-email",
        user,
        email_verification_token_generator.make_token(user),
    )
    return _send_email(
        "Verify your PyConnect email",
        "verification",
        {"action_url": action_url},
        user.email,
    )


def send_password_reset_email(user):
    action_url = _action_url(
        "/password-reset/confirm",
        user,
        default_token_generator.make_token(user),
    )
    return _send_email(
        "Reset your PyConnect password",
        "password_reset",
        {"action_url": action_url},
        user.email,
    )


def send_diagnostic_email(recipient, connection=None):
    return _send_email(
        "PyConnect email delivery test",
        "diagnostic",
        {},
        recipient,
        connection=connection,
    )


def blacklist_user_refresh_tokens(user):
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
