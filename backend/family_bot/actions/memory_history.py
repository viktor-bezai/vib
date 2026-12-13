"""Taking a memory out of use and bringing it back, in one place, so an undo restores all an archive stopped."""

from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import transaction

from family_bot.models import Event, Memory, Reminder


@transaction.atomic
def archive_memory(memory: Memory, now: datetime, replaced_by: Memory | None = None) -> None:
    """The bot stops using it; the history keeps it. A birthday's yearly plan stops too."""
    memory.archived_at = now
    memory.replaced_by = replaced_by
    memory.save(update_fields=("archived_at", "replaced_by", "updated_at"))
    for event in Event.objects.filter(memory=memory, status=Event.Status.ACTIVE):
        event.status = Event.Status.CANCELLED
        event.save(update_fields=("status", "updated_at"))
        Reminder.objects.cancel_pending_for(event)


def _in_use_replacement(memory: Memory) -> Memory | None:
    """The memory now in use in its place: A replaced by B, then B by C, is C. None when the chain ends archived."""
    seen = {memory.pk}
    current = memory
    while current.replaced_by_id is not None and current.replaced_by_id not in seen:
        seen.add(current.replaced_by_id)
        current = Memory.history.get(pk=current.replaced_by_id)
        if current.archived_at is None:
            return current
    return None


@transaction.atomic
def erase_memory(memory: Memory) -> int:
    """Deletes a memory for good, with every older version it replaced, so words the family wants gone (a password
    in the same message) leave the database and every export. Returns how many were deleted."""
    ids = {memory.pk}
    newer = [memory.pk]
    while newer:
        # A brief time can replace several at once, so every branch is followed.
        newer = list(Memory.history.filter(replaced_by__in=newer).exclude(pk__in=ids).values_list("pk", flat=True))
        ids.update(newer)
    Memory.history.filter(pk__in=ids).delete()
    return len(ids)


@transaction.atomic
def restore_memory(memory: Memory, now: datetime, zone: ZoneInfo) -> None:
    """Undoes archive_memory: the memory is in use again, and its yearly plan and reminders come back. Undoing a
    replace archives the replacement, so there are never two rules or two birthdays for one thing.

    Its cancelled yearly plan comes back whatever cancelled it: a birthday's plan is only ever stopped by archiving.
    """
    replacement = _in_use_replacement(memory)
    if replacement is not None:
        archive_memory(replacement, now, replaced_by=memory)
    memory.archived_at = None
    memory.replaced_by = None
    memory.save(update_fields=("archived_at", "replaced_by", "updated_at"))
    for event in Event.objects.filter(memory=memory, status=Event.Status.CANCELLED):
        event.status = Event.Status.ACTIVE
        event.save(update_fields=("status", "updated_at"))
        Reminder.objects.book_for_event(event, now, zone)
