from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils import timezone

from family_bot.actions.memory_history import restore_memory
from family_bot.config import family_timezone
from family_bot.models import Memory


@admin.register(Memory)
class MemoryAdmin(admin.ModelAdmin):
    """Shows archived memories too. A wrong forget is undone with the "Restore" action, which also brings back a
    birthday's yearly plan; clearing archived_at by hand would not."""

    list_display = ("kind", "text", "about", "said_by", "date", "created_at", "archived_at")
    list_filter = ("kind", ("archived_at", admin.EmptyFieldListFilter), "about")
    list_select_related = ("about", "said_by")
    search_fields = ("text", "source_text")
    raw_id_fields = ("source_message", "replaced_by")

    actions = ("restore",)

    @admin.action(description="Restore (undo forget or replace)")
    def restore(self, request: HttpRequest, queryset: QuerySet) -> None:
        archived = list(queryset.filter(archived_at__isnull=False))
        now, zone = timezone.now(), family_timezone()
        for memory in archived:
            restore_memory(memory, now, zone)
        self.message_user(request, f"Restored {len(archived)} memories.", messages.SUCCESS)

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return Memory.history.select_related("about", "said_by")
