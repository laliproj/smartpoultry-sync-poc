import uuid
from django.db import models


class SyncRecord(models.Model):
    operation_id = models.UUIDField(unique=True)
    user_id = models.CharField(max_length=100)
    device_id = models.CharField(max_length=100)
    payload = models.JSONField()
    # Sent by the client strictly for logging/display – NEVER used for ordering.
    client_created_at = models.CharField(max_length=50, blank=True, default="")
    # Authoritative ordering timestamp – assigned by the server on receipt.
    server_received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-server_received_at"]

    def __str__(self):
        return f"{self.user_id} | {self.operation_id} | {self.server_received_at}"
