from django.contrib import admin

from .models import SyncOperation


@admin.register(SyncOperation)
class SyncOperationAdmin(admin.ModelAdmin):
    list_display = (
        "operation_id",
        "user",
        "device_id",
        "entity_type",
        "entity_id",
        "client_created_at",
        "server_received_at",
    )
    list_filter = ("entity_type", "server_received_at")
    search_fields = ("operation_id", "entity_id", "device_id", "user__username")
    readonly_fields = ("id", "server_received_at")
