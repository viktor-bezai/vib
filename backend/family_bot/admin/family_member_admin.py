from django.contrib import admin

from family_bot.models import FamilyMember


@admin.register(FamilyMember)
class FamilyMemberAdmin(admin.ModelAdmin):
    list_display = ("display_name", "telegram_username", "telegram_user_id", "is_active")
    list_filter = ("is_active",)
    search_fields = ("display_name", "telegram_username")
    readonly_fields = ("telegram_user_id", "created_at", "updated_at")
