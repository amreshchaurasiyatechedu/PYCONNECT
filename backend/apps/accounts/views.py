from collections.abc import Mapping
import binascii
import logging
import smtplib

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils.encoding import force_str
from django.utils.decorators import method_decorator
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import generics, permissions, status
from rest_framework.exceptions import APIException, AuthenticationFailed
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import extend_schema

from .emails import (
    EmailDeliveryError,
    blacklist_user_refresh_tokens,
    send_password_reset_email,
    send_verification_email,
)
from .sessions import invalidate_websocket_sessions
from .serializers import (
    AccessTokenSerializer,
    CsrfResponseSerializer,
    EmailActionResponseSerializer,
    EmailIdentitySerializer,
    EmailVerificationRequestSerializer,
    LoginRequestSerializer,
    PasswordResetConfirmSerializer,
    ProfileSerializer,
    RegistrationSerializer,
)
from .tokens import email_verification_token_generator

User = get_user_model()
logger = logging.getLogger(__name__)


class EmailDeliveryUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Your account was created, but the verification email could not be delivered. Configure SMTP or try again later."
    default_code = "email_delivery_unavailable"


def _user_from_uid(uid):
    try:
        user_id = force_str(urlsafe_base64_decode(uid))
        return User.objects.filter(pk=user_id).first()
    except (binascii.Error, TypeError, UnicodeDecodeError, ValueError):
        return None


def set_refresh_cookie(response, token, remember_me=False):
    cookie_options = {
        "httponly": True,
        "secure": settings.REFRESH_COOKIE_SECURE,
        "samesite": settings.REFRESH_COOKIE_SAMESITE,
        "path": "/api/",
    }
    if remember_me:
        cookie_options["max_age"] = int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
    response.set_cookie(settings.REFRESH_COOKIE_NAME, str(token), **cookie_options)
    return response


def _email_action_delivery_notice():
    if settings.MAILERS["default"]["BACKEND"] == "django.core.mail.backends.console.EmailBackend":
        return "Console email is disabled to keep verification links out of server logs; configure SMTP."
    return "Email delivery depends on mail-provider availability and provider acceptance does not confirm inbox delivery."


class CsrfView(APIView):
    permission_classes = [permissions.AllowAny]

    @method_decorator(ensure_csrf_cookie)
    @extend_schema(responses=CsrfResponseSerializer)
    def get(self, request):
        return Response(
            {
                "csrfToken": get_token(request),
                "hasRefreshSession": bool(request.COOKIES.get(settings.REFRESH_COOKIE_NAME)),
            }
        )


@method_decorator(csrf_protect, name="dispatch")
class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegistrationSerializer
    throttle_scope = "register"

    def perform_create(self, serializer):
        user = serializer.save()
        try:
            send_verification_email(user)
        except (EmailDeliveryError, OSError, smtplib.SMTPException) as exc:
            logger.error(
                "email_delivery_failed action=verification user_id=%s error_type=%s",
                user.pk,
                type(exc).__name__,
            )
            raise EmailDeliveryUnavailable() from exc


@method_decorator(csrf_protect, name="dispatch")
class EmailVerificationView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = "email_verification"

    @extend_schema(
        request=EmailVerificationRequestSerializer,
        responses=EmailActionResponseSerializer,
    )
    def post(self, request):
        serializer = EmailVerificationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _user_from_uid(serializer.validated_data["uid"])
        token = serializer.validated_data["token"]
        if user is None:
            return Response(
                {"detail": "Verification link is invalid or expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            user = User.objects.select_for_update().filter(pk=user.pk).first()
            if user is None or not email_verification_token_generator.check_token(user, token):
                return Response(
                    {"detail": "Verification link is invalid or expired."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if user.email_verified:
                return Response({"detail": "Your email address is already verified."})
            user.email_verified = True
            user.is_active = True
            user.save(update_fields=("email_verified", "is_active"))
        return Response({"detail": "Your email address has been verified. You can now sign in."})


@method_decorator(csrf_protect, name="dispatch")
class ResendVerificationView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = "email_verification"

    @extend_schema(
        request=EmailIdentitySerializer,
        responses={202: EmailActionResponseSerializer},
    )
    def post(self, request):
        serializer = EmailIdentitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"],
            is_active=False,
            email_verified=False,
        ).first()
        if user is not None:
            try:
                send_verification_email(user)
            except (EmailDeliveryError, OSError, smtplib.SMTPException) as exc:
                logger.error(
                    "email_delivery_failed action=verification_resend user_id=%s error_type=%s",
                    user.pk,
                    type(exc).__name__,
                )
        return Response(
            {
                "detail": (
                    "If an unverified account exists, your request has been processed. "
                    f"{_email_action_delivery_notice()}"
                )
            },
            status=status.HTTP_202_ACCEPTED,
        )


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetRequestView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = "password_reset"

    @extend_schema(
        request=EmailIdentitySerializer,
        responses={202: EmailActionResponseSerializer},
    )
    def post(self, request):
        serializer = EmailIdentitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"],
            is_active=True,
            email_verified=True,
        ).first()
        if user is not None:
            try:
                send_password_reset_email(user)
            except (EmailDeliveryError, OSError, smtplib.SMTPException) as exc:
                logger.error(
                    "email_delivery_failed action=password_reset user_id=%s error_type=%s",
                    user.pk,
                    type(exc).__name__,
                )
        return Response(
            {
                "detail": (
                    "If an eligible account exists, your request has been processed. "
                    f"{_email_action_delivery_notice()}"
                )
            },
            status=status.HTTP_202_ACCEPTED,
        )


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = "password_reset"

    @extend_schema(
        request=PasswordResetConfirmSerializer,
        responses=EmailActionResponseSerializer,
    )
    def post(self, request):
        if not isinstance(request.data, Mapping):
            return Response(
                {"detail": "Password reset link is invalid or expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        link_serializer = EmailVerificationRequestSerializer(data=request.data)
        link_serializer.is_valid(raise_exception=True)
        user = _user_from_uid(link_serializer.validated_data["uid"])
        token = link_serializer.validated_data["token"]
        if (
            user is None
            or not user.is_active
            or not user.email_verified
            or not default_token_generator.check_token(user, token)
        ):
            return Response(
                {"detail": "Password reset link is invalid or expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = PasswordResetConfirmSerializer(
            data=request.data,
            context={"user": user},
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = User.objects.select_for_update().filter(pk=user.pk).first()
            if (
                user is None
                or not user.is_active
                or not user.email_verified
                or not default_token_generator.check_token(user, token)
            ):
                return Response(
                    {"detail": "Password reset link is invalid or expired."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.set_password(serializer.validated_data["new_password"])
            user.session_version += 1
            user.save(update_fields=("password", "session_version"))
            blacklist_user_refresh_tokens(user)
            invalidate_websocket_sessions(user.pk)
        return Response(
            {"detail": "Your password has been updated. Please sign in again."}
        )


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = "login"

    @extend_schema(request=LoginRequestSerializer, responses=AccessTokenSerializer)
    def post(self, request):
        serializer = LoginRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        credentials = serializer.validated_data
        identifier = credentials.get("identifier") or credentials.get("email", "")
        lookup_field = "email" if "@" in identifier else "username"
        candidate = User.objects.filter(
            **{f"{lookup_field}__iexact": identifier}
        ).first()
        password = credentials["password"]

        if candidate is not None and not candidate.is_active:
            if not candidate.check_password(password):
                raise AuthenticationFailed("Invalid email, username or password.")
            if not candidate.email_verified:
                return Response(
                    {
                        "code": "email_unverified",
                        "detail": "Verify your email address before signing in.",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            raise AuthenticationFailed("Invalid email, username or password.")

        user_email = candidate.email if candidate is not None else identifier
        user = authenticate(request, username=user_email, password=password)
        if user is None:
            raise AuthenticationFailed("Invalid email, username or password.")
        if not user.email_verified:
            return Response(
                {
                    "code": "email_unverified",
                    "detail": "Verify your email address before signing in.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        refresh = RefreshToken.for_user(user)
        remember_me = credentials["remember_me"]
        refresh["remember_me"] = remember_me
        refresh["session_version"] = user.session_version
        response = Response({"access": str(refresh.access_token)})
        return set_refresh_cookie(response, refresh, remember_me)


@method_decorator(csrf_protect, name="dispatch")
class RefreshView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=None, responses=AccessTokenSerializer)
    def post(self, request):
        refresh = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not refresh:
            raise AuthenticationFailed("Refresh session is missing.")
        serializer = TokenRefreshSerializer(data={"refresh": refresh})
        try:
            remember_me = RefreshToken(refresh).get("remember_me", True) is True
            serializer.is_valid(raise_exception=True)
        except (TokenError, User.DoesNotExist) as exc:
            raise AuthenticationFailed("Refresh session is invalid or expired.") from exc
        response = Response({"access": serializer.validated_data["access"]})
        rotated = serializer.validated_data.get("refresh")
        if rotated:
            rotated_refresh = RefreshToken(rotated)
            rotated_refresh["remember_me"] = remember_me
            set_refresh_cookie(response, rotated_refresh, remember_me)
        return response


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        raw_token = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw_token:
            try:
                RefreshToken(raw_token).blacklist()
            except TokenError:
                pass
        response = Response(status=status.HTTP_204_NO_CONTENT)
        response.delete_cookie(settings.REFRESH_COOKIE_NAME, path="/api/", samesite=settings.REFRESH_COOKIE_SAMESITE)
        return response


class MyProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ProfileSerializer

    def get_object(self):
        return self.request.user.profile
