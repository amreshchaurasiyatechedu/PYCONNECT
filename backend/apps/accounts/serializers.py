from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Profile, User


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    detail = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "email", "username", "password", "detail")
        read_only_fields = ("id",)

    def get_detail(self, instance) -> str:
        backend = settings.MAILERS["default"]["BACKEND"]
        if backend == "django.core.mail.backends.console.EmailBackend":
            return (
                "Email delivery is disabled with the console backend to keep verification links "
                "out of server logs. Configure SMTP and request a new link."
            )
        return (
            "Your account was created. The mail backend accepted the verification message, "
            "but provider acceptance does not confirm inbox delivery."
        )

    def create(self, validated_data):
        return User.objects.create_user(
            **validated_data,
            email_verified=False,
            is_active=False,
        )


class CsrfResponseSerializer(serializers.Serializer):
    csrfToken = serializers.CharField()
    hasRefreshSession = serializers.BooleanField()


class LoginRequestSerializer(serializers.Serializer):
    identifier = serializers.CharField(required=False)
    email = serializers.CharField(required=False)
    password = serializers.CharField(write_only=True)
    remember_me = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if not attrs.get("identifier") and not attrs.get("email"):
            raise serializers.ValidationError(
                {"identifier": "Enter your email address or username."}
            )
        return attrs


class AccessTokenSerializer(serializers.Serializer):
    access = serializers.CharField()


class EmailIdentitySerializer(serializers.Serializer):
    email = serializers.EmailField()


class EmailVerificationRequestSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)


class PasswordResetConfirmSerializer(EmailVerificationRequestSerializer):
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        validate_password(value, user=self.context.get("user"))
        return value


class EmailActionResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()


class ProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    display_name = serializers.CharField(max_length=80, required=False, allow_blank=True)
    bio = serializers.CharField(max_length=300, required=False, allow_blank=True)
    location = serializers.CharField(max_length=100, required=False, allow_blank=True)

    class Meta:
        model = Profile
        fields = ("username", "display_name", "bio", "location", "visibility")


class UserSummarySerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(source="profile.display_name", read_only=True)
    bio = serializers.CharField(source="profile.bio", read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "display_name", "bio")
