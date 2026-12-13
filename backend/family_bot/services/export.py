"""The family's knowledge as plain rows, for export. Everything the family told the bot, history included; never the
raw chat (deleted after 7 days) or the bot's own bookkeeping."""

from datetime import date, datetime, time
from typing import Any

from family_bot.models import Event, FamilyMember, Memory, Reminder, Topic

Row = dict[str, Any]


def export_tables(topic: str | None = None) -> dict[str, list[Row]]:
    """Every table by name. `topic` keeps only the memories of that topic; the other tables stay whole."""
    memories = Memory.history.select_related("topic", "about", "said_by").order_by("created_at")
    if topic is not None:
        memories = memories.filter(topic__name=topic)
    return {
        "members": [_member(member) for member in FamilyMember.objects.order_by("pk")],
        "topics": [{"id": t.pk, "name": t.name} for t in Topic.objects.order_by("name")],
        "memories": [_memory(memory) for memory in memories],
        "events": [_event(event) for event in Event.objects.prefetch_related("people").order_by("starts_on")],
        "reminders": [
            _reminder(r)
            for r in Reminder.objects.filter(kind=Reminder.Kind.CUSTOM).prefetch_related("people").order_by("due_at")
        ],
    }


def _member(member: FamilyMember) -> Row:
    return {
        "id": member.pk,
        "name": member.display_name,
        "telegram_username": member.telegram_username,
        "nicknames": ", ".join(member.nicknames),
        "is_active": member.is_active,
    }


def _memory(memory: Memory) -> Row:
    return {
        "id": memory.pk,
        "kind": memory.kind,
        "topic": _name(memory.topic),
        "text": memory.text,
        "own_words": memory.source_text,
        "picture_text": memory.source_image_text,
        "date": _iso(memory.date),
        "about": _name(memory.about),
        "said_by": _name(memory.said_by),
        "created_at": _iso(memory.created_at),
        "archived_at": _iso(memory.archived_at),
        "replaced_by_id": memory.replaced_by_id,
    }


def _event(event: Event) -> Row:
    return {
        "id": event.pk,
        "title": event.title,
        "starts_on": _iso(event.starts_on),
        "starts_at": _iso(event.starts_at),
        "repeats": event.recurrence,
        "people": ", ".join(person.display_name for person in event.people.all()),
        "status": event.status,
        "created_at": _iso(event.created_at),
    }


def _reminder(reminder: Reminder) -> Row:
    return {
        "id": reminder.pk,
        "text": reminder.text,
        "due_at": _iso(reminder.due_at),
        "people": ", ".join(person.display_name for person in reminder.people.all()),
        "status": reminder.status,
    }


def _name(item: Topic | FamilyMember | None) -> str:
    if item is None:
        return ""
    return item.name if isinstance(item, Topic) else item.display_name


def _iso(value: date | datetime | time | None) -> str:
    return "" if value is None else value.isoformat()
