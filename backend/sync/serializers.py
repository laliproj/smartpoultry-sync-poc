from rest_framework import serializers
from .models import SyncRecord


class SyncRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = SyncRecord
        fields = [
            "operation_id",
            "user_id",
            "device_id",
            "payload",
            "client_created_at",
            "server_received_at",
        ]
        read_only_fields = ["server_received_at"]
