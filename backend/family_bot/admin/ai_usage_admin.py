from django.contrib import admin

from family_bot.models import AIUsage


@admin.register(AIUsage)
class AIUsageAdmin(admin.ModelAdmin):
    """Read-only: the budget is summed from these rows, so nobody edits them."""

    list_display = (
        "created_at",
        "task",
        "model_id",
        "input_tokens",
        "output_tokens",
        "web_searches",
        "audio_seconds",
        "cost_usd",
    )
    list_filter = ("task", "model_id")
    date_hierarchy = "created_at"

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False
