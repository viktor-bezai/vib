from django.contrib import admin

from family_bot.models import Joke


@admin.register(Joke)
class JokeAdmin(admin.ModelAdmin):
    """Read-only: what the bot said, to tune its humor. Delete a row to forget a joke early."""

    list_display = ("sent_at", "text")
    date_hierarchy = "sent_at"

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False
