from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "phone_number", "role", "is_staff", "is_active", "created_at")
    list_filter = ("role", "is_staff", "is_active", "created_at")
    search_fields = ("username", "phone_number", "email")
    ordering = ("-created_at",)
    readonly_fields = ("id", "created_at", "last_login", "date_joined")

    fieldsets = BaseUserAdmin.fieldsets + (
        ("SmartPoultry Profile", {"fields": ("id", "phone_number", "role", "created_at")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("SmartPoultry Profile", {"fields": ("phone_number", "role")}),
    )
