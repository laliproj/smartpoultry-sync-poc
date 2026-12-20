from rest_framework import serializers

from .models import SyncOperation


class SyncOperationInputSerializer(serializers.Serializer):
    """Validates an incoming offline-first sync operation from a client."""

    operation_id = serializers.UUIDField()
    user_id = serializers.CharField(max_length=150, required=False, default="anonymous")
    device_id = serializers.CharField(max_length=128)
    entity_type = serializers.CharField(max_length=64, required=False, default="DAILY_LOG")
    entity_id = serializers.UUIDField(required=False)
    payload = serializers.JSONField()
    client_created_at = serializers.DateTimeField()


class SyncOperationOutputSerializer(serializers.ModelSerializer):
    """Serializes stored SyncOperation records for inspection."""

    user_id = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = SyncOperation
        fields = [
            "id",
            "operation_id",
            "user_id",
            "device_id",
            "entity_type",
            "entity_id",
            "payload",
            "client_created_at",
            "server_received_at",
        ]
