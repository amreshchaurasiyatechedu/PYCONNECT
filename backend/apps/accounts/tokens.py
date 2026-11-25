from django.contrib.auth.tokens import PasswordResetTokenGenerator


class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}:{user.email}:{user.is_active}:{user.email_verified}:{timestamp}"


email_verification_token_generator = EmailVerificationTokenGenerator()
