from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from apps.accounts.serializers import UserSummarySerializer
from .models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    sender_username = serializers.CharField(source="sender.username", read_only=True)

    class Meta:
        model = Message
        fields = ("id", "sender_username", "content", "created_at", "read_at")
        read_only_fields = ("id", "sender_username", "created_at", "read_at")

    def validate_content(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Message cannot be empty.")
        return value


class ConversationSerializer(serializers.ModelSerializer):
    other_user = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ("id", "other_user", "created_at", "last_message")

    @extend_schema_field(UserSummarySerializer)
    def get_other_user(self, obj):
        user = obj.high_user if obj.low_user_id == self.context["request"].user.id else obj.low_user
        return UserSummarySerializer(user).data

    @extend_schema_field(MessageSerializer(allow_null=True))
    def get_last_message(self, obj):
        message = obj.messages.order_by("-created_at").first()
        return MessageSerializer(message).data if message else None
