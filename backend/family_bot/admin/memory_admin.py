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

    list_display = ("kind", "topic", "text", "about", "said_by", "date", "created_at", "archived_at")
    list_filter = ("kind", "topic", ("archived_at", admin.EmptyFieldListFilter), "about")
    list_select_related = ("topic", "about", "said_by")
    search_fields = ("text", "source_text")
    raw_id_fields = ("source_message", "replaced_by")

    actions = ("restore",)

    @admin.action(description="Restore (undo forget or replace)")
    def restore(self, request: HttpRequest, queryset: QuerySet) -> None:
        now, zone = timezone.now(), family_timezone()
        restored = 0
        for memory_id in queryset.values_list("pk", flat=True):
            # Read fresh: restoring one in the selection can archive another (its replacement).
            memory = Memory.history.get(pk=memory_id)
            if memory.archived_at is not None:
                restore_memory(memory, now, zone)
                restored += 1
        self.message_user(request, f"Restored {restored} memories.", messages.SUCCESS)

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return Memory.history.select_related("topic", "about", "said_by")
