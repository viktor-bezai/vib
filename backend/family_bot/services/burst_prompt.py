"""Writes what the analyzer sends the AI about one burst. Ids, not names, link people, events and memories."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from family_bot.models import ChatMessage, Event, FamilyMember, Memory, Reminder

_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True)
class BurstSnapshot:
    """Everything one analyzer call is based on, read before the call."""

    now: datetime
    zone: ZoneInfo
    members: Sequence[FamilyMember]
    memories: Sequence[Memory]
    events: Sequence[Event]
    reminders: Sequence[Reminder]
    context: Sequence[ChatMessage]
    burst: Sequence[ChatMessage]


def render(snapshot: BurstSnapshot) -> str:
    sections = [
        f"Now: {_local(snapshot.now, snapshot.zone)} ({snapshot.zone.key})",
        _section("Family", [_member(member) for member in snapshot.members]),
        _section("Memories", [_memory(memory) for memory in snapshot.memories]),
        _section("Upcoming events", [_event(event) for event in snapshot.events]),
        _section("Pending reminders", [_reminder(reminder, snapshot.zone) for reminder in snapshot.reminders]),
        _section("Earlier messages, already handled", [_message(m, snapshot.zone) for m in snapshot.context]),
        _section("New messages", [_message(m, snapshot.zone, with_id=True) for m in snapshot.burst]),
    ]
    return "\n\n".join(sections)


def _section(title: str, lines: list[str]) -> str:
    return f"## {title}\n" + ("\n".join(lines) if lines else "(none)")


def _local(moment: datetime, zone: ZoneInfo) -> str:
    local = moment.astimezone(zone)
    return f"{local:%Y-%m-%d} {_WEEKDAYS[local.weekday()]} {local:%H:%M}"


def _member(member: FamilyMember) -> str:
    also = f", also called {', '.join(member.nicknames)}" if member.nicknames else ""
    return f"- id {member.pk}: {member.display_name} (@{member.telegram_username}){also}"


def _memory(memory: Memory) -> str:
    about = f", about {memory.about.display_name}" if memory.about else ""
    said_by = f", said by {memory.said_by.display_name}" if memory.said_by else ""
    day = f" {memory.date:%Y-%m-%d}" if memory.date else ""
    return f"- id {memory.pk} [{memory.kind}{about}{said_by}]{day} {memory.text}"


def _event(event: Event) -> str:
    at = f" {event.starts_at:%H:%M}" if event.starts_at else ""
    repeats = f", repeats {event.recurrence}" if event.recurrence else ""
    people = ", ".join(str(person.pk) for person in event.people.all())
    return f"- id {event.pk}: {event.starts_on:%Y-%m-%d}{at} {event.title} (people: {people or 'none'}{repeats})"


def _reminder(reminder: Reminder, zone: ZoneInfo) -> str:
    return f"- id {reminder.pk}: at {_local(reminder.due_at, zone)} {reminder.text}"


def _message(message: ChatMessage, zone: ZoneInfo, with_id: bool = False) -> str:
    author = message.author.display_name if message.author else "someone outside the family list"
    edited = ", edited" if message.edited_at else ""
    message_id = f"message {message.message_id}, " if with_id else ""
    return f"[{message_id}{_local(message.sent_at, zone)}, {author}{edited}] {message.text}"
