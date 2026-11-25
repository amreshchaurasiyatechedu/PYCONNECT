import smtplib
from email.utils import parseaddr

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import get_connection
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

from apps.accounts.emails import EmailDeliveryError, send_diagnostic_email

SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"


class Command(BaseCommand):
    help = "Check SMTP configuration and send a token-free diagnostic email."

    def add_arguments(self, parser):
        parser.add_argument("recipient", help="Email address to receive the test message.")

    def handle(self, *args, **options):
        recipient = options["recipient"].strip()
        try:
            validate_email(recipient)
        except ValidationError:
            raise CommandError("Enter a valid recipient email address.") from None

        self._validate_configuration()
        try:
            connection = get_connection(fail_silently=False)
        except (TypeError, ValueError) as exc:
            raise CommandError(
                f"Could not initialize the SMTP backend ({type(exc).__name__}). Check its configuration."
            ) from None

        try:
            try:
                opened = connection.open()
            except smtplib.SMTPAuthenticationError:
                self.stderr.write(self.style.ERROR("SMTP authentication: FAILED"))
                raise CommandError(
                    "SMTP authentication failed. For Gmail, use your full email address and a Google App Password, not your account password."
                ) from None
            except (OSError, smtplib.SMTPException) as exc:
                self.stderr.write(self.style.ERROR("SMTP connection: FAILED"))
                raise CommandError(
                    f"SMTP connection or TLS negotiation failed ({type(exc).__name__}). Check EMAIL_HOST, EMAIL_PORT, TLS/SSL, and EMAIL_TIMEOUT."
                ) from None

            if not opened:
                self.stderr.write(self.style.ERROR("SMTP connection: FAILED"))
                raise CommandError("The SMTP backend did not open a new connection.")

            self.stdout.write(self.style.SUCCESS("SMTP connection: succeeded"))
            self.stdout.write(self.style.SUCCESS("SMTP authentication: succeeded"))
            try:
                send_diagnostic_email(recipient, connection=connection)
            except (EmailDeliveryError, OSError, smtplib.SMTPException) as exc:
                self.stderr.write(self.style.ERROR("SMTP server accepted message: NO"))
                raise CommandError(
                    f"SMTP send failed ({type(exc).__name__}). Check sender authorization, recipient address, and provider limits."
                ) from None

            self.stdout.write(self.style.SUCCESS("SMTP server accepted message: YES"))
            self.stdout.write("SMTP acceptance does not guarantee inbox delivery.")
        finally:
            connection.close()

    def _validate_configuration(self):
        mailer = settings.MAILERS.get("default", {})
        if mailer.get("BACKEND") != SMTP_BACKEND:
            raise CommandError(
                "SMTP is not configured. Set EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend."
            )

        options = mailer.get("OPTIONS", {})
        required_options = {
            "host": "EMAIL_HOST",
            "username": "EMAIL_HOST_USER",
            "password": "EMAIL_HOST_PASSWORD",
        }
        missing = [env_name for key, env_name in required_options.items() if not options.get(key)]
        if missing:
            raise CommandError(f"Missing SMTP configuration: {', '.join(missing)}.")

        try:
            port = int(options.get("port"))
        except (TypeError, ValueError):
            raise CommandError("EMAIL_PORT must be a valid TCP port.") from None
        if not 1 <= port <= 65535:
            raise CommandError("EMAIL_PORT must be between 1 and 65535.")

        if options.get("use_tls") == options.get("use_ssl"):
            raise CommandError("Enable exactly one of EMAIL_USE_TLS or EMAIL_USE_SSL.")
        if options.get("timeout", 0) <= 0:
            raise CommandError("EMAIL_TIMEOUT must be a positive number of seconds.")

        from_address = parseaddr(settings.DEFAULT_FROM_EMAIL)[1]
        if not from_address or "@localhost" in from_address.lower():
            raise CommandError("Set DEFAULT_FROM_EMAIL to an address authorized by your email provider.")
        try:
            validate_email(from_address)
        except ValidationError:
            raise CommandError("DEFAULT_FROM_EMAIL must contain a valid sender address.") from None
        return options
