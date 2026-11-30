import uuid

from django.conf import settings
from django.db import models


class Farm(models.Model):
    """Poultry farm owned by a registered user."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="farms",
    )
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.location})"


class Flock(models.Model):
    """A batch of birds tracked within a farm."""

    class BirdType(models.TextChoices):
        LAYER = "LAYER", "Layer"
        BROILER = "BROILER", "Broiler"
        DUAL_PURPOSE = "DUAL_PURPOSE", "Dual Purpose"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(
        Farm,
        on_delete=models.CASCADE,
        related_name="flocks",
    )
    batch_name = models.CharField(max_length=150)
    bird_type = models.CharField(
        max_length=20,
        choices=BirdType.choices,
        db_index=True,
    )
    initial_count = models.PositiveIntegerField()
    current_count = models.PositiveIntegerField()
    hatch_date = models.DateField()
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farm", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.batch_name} ({self.bird_type}) - {self.farm.name}"


class DailyLog(models.Model):
    """Daily production and health log for a flock."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    flock = models.ForeignKey(
        Flock,
        on_delete=models.CASCADE,
        related_name="daily_logs",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="daily_logs",
    )
    log_date = models.DateField(db_index=True)
    eggs_collected = models.PositiveIntegerField(default=0)
    mortality_count = models.PositiveIntegerField(default=0)
    feed_consumed_kg = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    client_created_at = models.DateTimeField(null=True, blank=True)
    server_received_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-log_date", "-server_received_at"]
        indexes = [
            models.Index(fields=["flock", "log_date"]),
            models.Index(fields=["flock", "server_received_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.flock.batch_name} @ {self.log_date}"
