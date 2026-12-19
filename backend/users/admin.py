from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("id", "username", "telegram_id", "telegram_username", "date_joined")

    fieldsets = (
        *UserAdmin.fieldsets,
        (
            "Telegram",
            {
                "fields": (
                    "telegram_id",
                    "telegram_username",
                    "phone",
                    "notify_matches",
                ),
            },
        ),
    )
    readonly_fields = ("telegram_id", "telegram_username", "phone")
