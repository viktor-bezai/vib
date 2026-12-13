from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils import timezone

from family_bot.actions.memory_history import erase_memory, restore_memory
from family_bot.config import family_timezone
from family_bot.models import Memory


@admin.register(Memory)
class MemoryAdmin(admin.ModelAdmin):
    """Shows archived memories too. A wrong forget is undone with the "Restore" action, which also brings back a
    birthday's yearly plan; clearing archived_at by hand would not. Delete erases for good, with every older version,
    so words the family wants gone leave the database and every export."""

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

    def get_readonly_fields(self, request: HttpRequest, obj: Memory | None = None) -> tuple[str, ...]:
        # A birthday's yearly plan is built from its date and text; change it in the chat, which replaces both.
        if obj is not None and obj.kind == Memory.Kind.DATE:
            return ("kind", "date", "text")
        return ()

    def delete_model(self, request: HttpRequest, obj: Memory) -> None:
        erase_memory(obj)

    def delete_queryset(self, request: HttpRequest, queryset: QuerySet) -> None:
        for memory_id in queryset.values_list("pk", flat=True):
            # Erasing one in the selection can erase another (an older version of it).
            memory = Memory.history.filter(pk=memory_id).first()
            if memory is not None:
                erase_memory(memory)

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return Memory.history.select_related("topic", "about", "said_by")
