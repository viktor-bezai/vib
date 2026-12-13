"""The family's knowledge as plain rows, for export. Everything the family told the bot, history included; never the
raw chat (deleted after 7 days) or the bot's own bookkeeping."""

from collections.abc import Iterable
from datetime import date, datetime, time
from typing import Any

from django.db import connection, transaction

from family_bot.models import Event, FamilyMember, Memory, Reminder, Topic

Row = dict[str, Any]


def export_tables(topic: str | None = None) -> dict[str, list[Row]]:
    """Every table by name, read in one transaction so the tables agree. Ids sit next to names, so a rename later
    does not rewrite the past. `topic` keeps only the memories of that topic; the other tables stay whole."""
    # Postgres reads each query fresh by default; one snapshot keeps a memory and its replacement in step. It can be
    # set only as a transaction starts, so an export inside another transaction (a test) reads that one's view.
    starts_transaction = not connection.in_atomic_block
    with transaction.atomic():
        if starts_transaction:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        return _tables(topic)


def _tables(topic: str | None) -> dict[str, list[Row]]:
    memories = Memory.history.select_related("topic", "about", "said_by").order_by("created_at")
    if topic is not None:
        memories = memories.filter(topic__name=topic)
    return {
        "members": [_member(member) for member in FamilyMember.objects.order_by("pk")],
        "topics": [{"id": t.pk, "name": t.name} for t in Topic.objects.order_by("name")],
        "memories": [_memory(memory) for memory in memories],
        "events": [
            _event(event)
            for event in Event.objects.select_related("created_by").prefetch_related("people").order_by("starts_on")
        ],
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
        "topic_id": memory.topic_id,
        "topic": memory.topic.name if memory.topic else "",
        "text": memory.text,
        "own_words": memory.source_text,
        "picture_text": memory.source_image_text,
        "date": _iso(memory.date),
        "about_id": memory.about_id,
        "about": _member_name(memory.about),
        "said_by_id": memory.said_by_id,
        "said_by": _member_name(memory.said_by),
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
        "remind_before": ", ".join(str(minutes) for minutes in event.remind_before),
        "people_ids": _ids(event.people.all()),
        "people": ", ".join(person.display_name for person in event.people.all()),
        "status": event.status,
        "memory_id": event.memory_id,
        "created_by_id": event.created_by_id,
        "created_by": _member_name(event.created_by),
        "created_at": _iso(event.created_at),
        "updated_at": _iso(event.updated_at),
    }


def _reminder(reminder: Reminder) -> Row:
    return {
        "id": reminder.pk,
        "text": reminder.text,
        "due_at": _iso(reminder.due_at),
        "people_ids": _ids(reminder.people.all()),
        "people": ", ".join(person.display_name for person in reminder.people.all()),
        "status": reminder.status,
        "created_at": _iso(reminder.created_at),
        "sent_at": _iso(reminder.sent_at),
    }


def _ids(members: Iterable[FamilyMember]) -> str:
    return ", ".join(str(member.pk) for member in members)


def _member_name(member: FamilyMember | None) -> str:
    return member.display_name if member else ""


def _iso(value: date | datetime | time | None) -> str:
    return "" if value is None else value.isoformat()
