import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user model supporting Ethiopian phone numbers and farm roles."""

    class Role(models.TextChoices):
        FARMER = "FARMER", "Farmer"
        WORKER = "WORKER", "Worker"
        ADMIN = "ADMIN", "Admin"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone_number = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        help_text="Optional unique phone number (e.g. +2519XXXXXXXX).",
    )
    role = models.CharField(
        max_length=16,
        choices=Role.choices,
        default=Role.FARMER,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"
