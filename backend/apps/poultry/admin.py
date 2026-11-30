from django.contrib import admin

from .models import DailyLog, Farm, Flock


@admin.register(Farm)
class FarmAdmin(admin.ModelAdmin):
    list_display = ("name", "location", "owner", "created_at")
    list_filter = ("created_at",)
    search_fields = ("name", "location", "owner__username", "owner__phone_number")
    readonly_fields = ("id", "created_at")


@admin.register(Flock)
class FlockAdmin(admin.ModelAdmin):
    list_display = (
        "batch_name",
        "farm",
        "bird_type",
        "current_count",
        "initial_count",
        "hatch_date",
        "is_active",
    )
    list_filter = ("bird_type", "is_active", "hatch_date")
    search_fields = ("batch_name", "farm__name")
    readonly_fields = ("id", "created_at")


@admin.register(DailyLog)
class DailyLogAdmin(admin.ModelAdmin):
    list_display = (
        "flock",
        "log_date",
        "eggs_collected",
        "mortality_count",
        "feed_consumed_kg",
        "recorded_by",
        "server_received_at",
    )
    list_filter = ("log_date", "server_received_at")
    search_fields = ("flock__batch_name", "recorded_by__username", "notes")
    readonly_fields = ("id", "server_received_at")
