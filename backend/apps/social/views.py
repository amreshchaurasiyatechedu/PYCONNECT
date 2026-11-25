from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, permissions, status
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import UserSummarySerializer
from apps.notifications.models import Notification
from .models import Block, ConnectionRequest
from .serializers import BlockSerializer, ConnectionRequestSerializer, CreateConnectionRequestSerializer, ReportSerializer

User = get_user_model()


class UserDirectoryView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserSummarySerializer

    def get_queryset(self):
        query = self.request.query_params.get("q", "").strip()
        connected_ids = ConnectionRequest.objects.filter(
            Q(sender=self.request.user) | Q(recipient=self.request.user),
            status=ConnectionRequest.Status.ACCEPTED,
        ).values_list("sender_id", "recipient_id")
        connection_ids = {
            user_id for pair in connected_ids for user_id in pair if user_id != self.request.user.id
        }
        hidden_ids = Block.objects.filter(Q(blocker=self.request.user) | Q(blocked=self.request.user)).values_list(
            "blocker_id", "blocked_id"
        )
        excluded = {user_id for pair in hidden_ids for user_id in pair} | {self.request.user.id}
        queryset = (
            User.objects.filter(is_active=True)
            .filter(
                Q(profile__visibility="public")
                | Q(profile__visibility="connections", id__in=connection_ids)
            )
            .exclude(id__in=excluded)
            .select_related("profile")
        )
        if query:
            queryset = queryset.filter(Q(username__icontains=query) | Q(profile__display_name__icontains=query))
        return queryset[:50]


class ConnectionRequestListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ConnectionRequestSerializer

    def get_queryset(self):
        return ConnectionRequest.objects.filter(
            Q(sender=self.request.user) | Q(recipient=self.request.user)
        ).select_related("sender__profile", "recipient__profile").order_by("-created_at")

    @extend_schema(request=CreateConnectionRequestSerializer, responses={200: ConnectionRequestSerializer, 201: ConnectionRequestSerializer})
    def create(self, request, *args, **kwargs):
        input_serializer = CreateConnectionRequestSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        recipient = get_object_or_404(User, id=input_serializer.validated_data["recipient_id"], is_active=True)
        if recipient == request.user:
            raise ValidationError({"recipient_id": "You cannot connect with yourself."})
        if Block.objects.filter(
            Q(blocker=request.user, blocked=recipient) | Q(blocker=recipient, blocked=request.user)
        ).exists():
            raise ValidationError({"recipient_id": "This user is unavailable."})
        if ConnectionRequest.objects.filter(
            Q(sender=request.user, recipient=recipient, status=ConnectionRequest.Status.ACCEPTED)
            | Q(sender=recipient, recipient=request.user, status=ConnectionRequest.Status.ACCEPTED)
        ).exists():
            raise ValidationError({"recipient_id": "You are already connected."})

        with transaction.atomic():
            reciprocal = ConnectionRequest.objects.select_for_update().filter(
                sender=recipient, recipient=request.user, status=ConnectionRequest.Status.PENDING
            ).first()
            if reciprocal:
                reciprocal.status = ConnectionRequest.Status.ACCEPTED
                reciprocal.save(update_fields=("status", "updated_at"))
                serializer = self.get_serializer(reciprocal)
                return Response(serializer.data, status=status.HTTP_200_OK)
            connection = ConnectionRequest.objects.filter(sender=request.user, recipient=recipient).first()
            created = connection is None
            if created:
                connection = ConnectionRequest.objects.create(
                    sender=request.user,
                    recipient=recipient,
                    status=ConnectionRequest.Status.PENDING,
                )
                Notification.objects.create(
                    recipient=recipient,
                    actor=request.user,
                    kind=Notification.Kind.CONNECTION_REQUEST,
                    message=f"{request.user.username} sent you a connection request.",
                )
            elif connection.status != ConnectionRequest.Status.PENDING:
                connection.status = ConnectionRequest.Status.PENDING
                connection.save(update_fields=("status", "updated_at"))
                Notification.objects.create(
                    recipient=recipient,
                    actor=request.user,
                    kind=Notification.Kind.CONNECTION_REQUEST,
                    message=f"{request.user.username} sent you a connection request.",
                )
        serializer = self.get_serializer(connection)
        return Response(serializer.data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class ConnectionRequestRespondView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        request=inline_serializer(
            name="ConnectionRequestRespondRequest",
            fields={"action": serializers.ChoiceField(choices=("accept", "decline"))},
        ),
        responses=ConnectionRequestSerializer,
    )
    def post(self, request, pk):
        action = request.data.get("action")
        if action not in {"accept", "decline"}:
            raise ValidationError({"action": "Choose accept or decline."})
        connection = get_object_or_404(
            ConnectionRequest, pk=pk, recipient=request.user, status=ConnectionRequest.Status.PENDING
        )
        connection.status = ConnectionRequest.Status.ACCEPTED if action == "accept" else ConnectionRequest.Status.DECLINED
        connection.save(update_fields=("status", "updated_at"))
        return Response(ConnectionRequestSerializer(connection).data)


class BlockListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=UserSummarySerializer(many=True))
    def get(self, request):
        blocks = Block.objects.filter(blocker=request.user).select_related("blocked__profile")
        return Response(UserSummarySerializer([block.blocked for block in blocks], many=True).data)

    @extend_schema(request=BlockSerializer, responses={204: None})
    def post(self, request):
        serializer = BlockSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        blocked = get_object_or_404(User, pk=serializer.validated_data["user_id"], is_active=True)
        if blocked == request.user:
            raise ValidationError({"user_id": "You cannot block yourself."})
        Block.objects.get_or_create(blocker=request.user, blocked=blocked)
        ConnectionRequest.objects.filter(
            Q(sender=request.user, recipient=blocked) | Q(sender=blocked, recipient=request.user),
        ).delete()
        from asgiref.sync import async_to_sync
        from channels.layers import get_channel_layer
        from apps.messaging.models import Conversation

        conversation_ids = Conversation.objects.filter(
            Q(low_user=request.user, high_user=blocked) | Q(low_user=blocked, high_user=request.user)
        ).values_list("id", flat=True)
        channel_layer = get_channel_layer()
        for conversation_id in conversation_ids:
            async_to_sync(channel_layer.group_send)(
                f"conversation_{conversation_id}",
                {"type": "conversation.blocked"},
            )
        return Response(status=status.HTTP_204_NO_CONTENT)



class BlockDeleteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={204: None})
    def delete(self, request, user_id):
        Block.objects.filter(blocker=request.user, blocked_id=user_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReportCreateView(generics.CreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ReportSerializer

    def perform_create(self, serializer):
        reported_user = serializer.validated_data["reported_user"]
        if reported_user == self.request.user:
            raise ValidationError({"reported_user_id": "You cannot report yourself."})
        serializer.save(reporter=self.request.user)
