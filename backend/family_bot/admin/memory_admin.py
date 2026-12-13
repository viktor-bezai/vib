from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest

from family_bot.models import Memory


@admin.register(Memory)
class MemoryAdmin(admin.ModelAdmin):
    """Shows archived memories too: undoing a wrong forget is clearing its archived_at here."""

    list_display = ("kind", "text", "about", "said_by", "date", "created_at", "archived_at")
    list_filter = ("kind", ("archived_at", admin.EmptyFieldListFilter), "about")
    list_select_related = ("about", "said_by")
    search_fields = ("text", "source_text")
    raw_id_fields = ("source_message", "replaced_by")

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return Memory.history.select_related("about", "said_by")
