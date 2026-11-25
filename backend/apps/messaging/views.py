import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, permissions, status
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.models import Notification
from apps.social.models import Block, ConnectionRequest
from .models import Conversation, Message, WebSocketTicket
from .serializers import ConversationSerializer, MessageSerializer

User = get_user_model()


def conversation_is_unavailable(conversation):
    blocked = Block.objects.filter(
        Q(blocker=conversation.low_user, blocked=conversation.high_user)
        | Q(blocker=conversation.high_user, blocked=conversation.low_user)
    ).exists()
    connected = ConnectionRequest.objects.filter(
        Q(sender=conversation.low_user, recipient=conversation.high_user)
        | Q(sender=conversation.high_user, recipient=conversation.low_user),
        status=ConnectionRequest.Status.ACCEPTED,
    ).exists()
    return blocked or not connected


class ConversationListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ConversationSerializer

    def get_queryset(self):
        user = self.request.user
        connection_pairs = ConnectionRequest.objects.filter(
            Q(sender=user) | Q(recipient=user),
            status=ConnectionRequest.Status.ACCEPTED,
        ).values_list("sender_id", "recipient_id")
        visible_ids = {user_id for pair in connection_pairs for user_id in pair}
        blocked_pairs = Block.objects.filter(Q(blocker=user) | Q(blocked=user)).values_list(
            "blocker_id", "blocked_id"
        )
        blocked_ids = {user_id for pair in blocked_pairs for user_id in pair}
        return (
            Conversation.objects.filter(
                (Q(low_user=user) | Q(high_user=user)),
                low_user_id__in=visible_ids,
                high_user_id__in=visible_ids,
            )
            .exclude(low_user_id__in=blocked_ids)
            .exclude(high_user_id__in=blocked_ids)
            .select_related("low_user__profile", "high_user__profile")
            .prefetch_related("messages")
            .order_by("-created_at")
        )

    @extend_schema(
        request=inline_serializer(
            name="ConversationCreateRequest",
            fields={"user_id": serializers.IntegerField()},
        ),
        responses={200: ConversationSerializer},
    )
    def create(self, request, *args, **kwargs):
        try:
            recipient = User.objects.get(pk=request.data.get("user_id"), is_active=True)
        except (User.DoesNotExist, ValueError, TypeError):
            raise ValidationError({"user_id": "Choose a valid user."})
        if recipient == request.user:
            raise ValidationError({"user_id": "You cannot message yourself."})
        if Block.objects.filter(
            Q(blocker=request.user, blocked=recipient) | Q(blocker=recipient, blocked=request.user)
        ).exists():
            raise PermissionDenied("This conversation is unavailable.")
        connected = ConnectionRequest.objects.filter(
            Q(sender=request.user, recipient=recipient, status=ConnectionRequest.Status.ACCEPTED)
            | Q(sender=recipient, recipient=request.user, status=ConnectionRequest.Status.ACCEPTED)
        ).exists()
        if not connected:
            raise PermissionDenied("Connect with this person before starting a conversation.")
        low_user, high_user = sorted((request.user, recipient), key=lambda user: user.pk)
        conversation, _ = Conversation.objects.get_or_create(low_user=low_user, high_user=high_user)
        return Response(self.get_serializer(conversation).data, status=status.HTTP_200_OK)


class MessageListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MessageSerializer

    def get_conversation(self):
        conversation = get_object_or_404(
            Conversation.objects.select_related("low_user", "high_user"),
            pk=self.kwargs["conversation_id"],
        )
        if not conversation.includes(self.request.user) or conversation_is_unavailable(conversation):
            raise PermissionDenied("This conversation is unavailable.")
        return conversation

    def get_queryset(self):
        return Message.objects.filter(conversation=self.get_conversation()).select_related("sender")

    def perform_create(self, serializer):
        conversation = self.get_conversation()
        message = serializer.save(conversation=conversation, sender=self.request.user)
        recipient = conversation.high_user if conversation.low_user_id == self.request.user.id else conversation.low_user
        Notification.objects.create(
            recipient=recipient,
            actor=self.request.user,
            kind=Notification.Kind.MESSAGE,
            message=f"New message from {self.request.user.username}.",
        )
        from asgiref.sync import async_to_sync
        from channels.layers import get_channel_layer

        async_to_sync(get_channel_layer().group_send)(
            f"conversation_{conversation.id}",
            {"type": "chat.message", "message": MessageSerializer(message).data},
        )


class WebSocketTicketView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        request=None,
        responses=inline_serializer(
            name="WebSocketTicketResponse",
            fields={
                "ticket": serializers.CharField(),
                "expiresIn": serializers.IntegerField(),
            },
        ),
    )
    def post(self, request):
        token = secrets.token_urlsafe(32)
        WebSocketTicket.objects.filter(expires_at__lte=timezone.now()).delete()
        WebSocketTicket.objects.create(
            user=request.user,
            digest=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(seconds=60),
        )
        return Response({"ticket": token, "expiresIn": 60})
