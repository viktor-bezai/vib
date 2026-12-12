from django.contrib import admin

from family_bot.models import ChatMessage


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    """Read-only: raw chat comes only from Telegram and leaves after 7 days."""

    list_display = ("sent_at", "author", "analyzed_at", "analysis_attempts")
    list_filter = ("analyzed_at",)
    list_select_related = ("author",)
    date_hierarchy = "sent_at"

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False
