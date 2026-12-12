"""Writes what the analyzer sends the AI about one burst. Ids, not names, link people, events and memories."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from family_bot.models import ChatMessage, Event, FamilyMember, Memory, Reminder
from family_bot.services.chat_lines import local_time, member_line, memory_line, message_line, section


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
        f"Now: {local_time(snapshot.now, snapshot.zone)} ({snapshot.zone.key})",
        section("Family", [member_line(member) for member in snapshot.members]),
        section("Memories", [memory_line(memory) for memory in snapshot.memories]),
        section("Upcoming events", [_event(event) for event in snapshot.events]),
        section("Pending reminders", [_reminder(reminder, snapshot.zone) for reminder in snapshot.reminders]),
        section("Earlier messages, already handled", [message_line(m, snapshot.zone) for m in snapshot.context]),
        section("New messages", [message_line(m, snapshot.zone, with_id=True) for m in snapshot.burst]),
    ]
    return "\n\n".join(sections)


def _event(event: Event) -> str:
    at = f" {event.starts_at:%H:%M}" if event.starts_at else ""
    repeats = f", repeats {event.recurrence}" if event.recurrence else ""
    people = ", ".join(str(person.pk) for person in event.people.all())
    return f"- id {event.pk}: {event.starts_on:%Y-%m-%d}{at} {event.title} (people: {people or 'none'}{repeats})"


def _reminder(reminder: Reminder, zone: ZoneInfo) -> str:
    return f"- id {reminder.pk}: at {local_time(reminder.due_at, zone)} {reminder.text}"
