from rest_framework import serializers
from django.contrib.auth import get_user_model

from apps.accounts.serializers import UserSummarySerializer
from .models import ConnectionRequest, Report

User = get_user_model()


class ConnectionRequestSerializer(serializers.ModelSerializer):
    sender = UserSummarySerializer(read_only=True)
    recipient = UserSummarySerializer(read_only=True)

    class Meta:
        model = ConnectionRequest
        fields = ("id", "sender", "recipient", "status", "created_at")
        read_only_fields = fields


class CreateConnectionRequestSerializer(serializers.Serializer):
    recipient_id = serializers.IntegerField()


class BlockSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()


class ReportSerializer(serializers.ModelSerializer):
    reported_user_id = serializers.PrimaryKeyRelatedField(
        source="reported_user",
        queryset=User.objects.filter(is_active=True),
        write_only=True,
    )

    class Meta:
        model = Report
        fields = ("id", "reported_user_id", "category", "details", "created_at")
        read_only_fields = ("id", "created_at")

    def validate_details(self, value):
        return value.strip()
