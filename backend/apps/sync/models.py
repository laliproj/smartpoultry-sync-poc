import uuid

from django.conf import settings
from django.db import models


class SyncOperation(models.Model):
    """Idempotent audit log for offline-first client sync operations."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operation_id = models.UUIDField(
        unique=True,
        help_text="Client-generated UUID enforcing idempotency on retried offline requests.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sync_operations",
        help_text="Enforces shared-device user isolation.",
    )
    device_id = models.CharField(
        max_length=128,
        db_index=True,
        help_text="Identifier of the shared or personal device that originated the operation.",
    )
    entity_type = models.CharField(
        max_length=64,
        db_index=True,
        help_text='Domain entity type, e.g. "DAILY_LOG" or "FLOCK".',
    )
    entity_id = models.UUIDField(db_index=True)
    payload = models.JSONField()
    client_created_at = models.DateTimeField(
        help_text="Stored for audit only; ignored for authoritative ordering.",
    )
    server_received_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text="Authoritative server receipt timestamp used for ordering.",
    )

    class Meta:
        ordering = ["-server_received_at"]
        indexes = [
            models.Index(fields=["user", "server_received_at"]),
            models.Index(fields=["entity_type", "entity_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.entity_type}:{self.entity_id} (op={self.operation_id})"
