"""What every prompt tells the AI about the family, read once and written the same way everywhere."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, time
from zoneinfo import ZoneInfo

from family_bot.models import Event, FamilyMember, Memory, Reminder, Topic
from family_bot.services.chat_lines import event_line, local_time, member_line, memory_line, reminder_line, section
from family_bot.services.memory_context import MemoryContext


@dataclass(frozen=True)
class FamilyState:
    """The family, what the bot remembers and what is planned, at one moment."""

    now: datetime
    zone: ZoneInfo
    members: Sequence[FamilyMember]
    memories: Sequence[Memory]
    topics: Sequence[str]
    events: Sequence[Event]
    reminders: Sequence[Reminder]
    brief_at: time | None  # None: the brief is off.

    @classmethod
    def load(cls, chat_id: int, now: datetime, zone: ZoneInfo, memory_context: MemoryContext) -> "FamilyState":
        today = now.astimezone(zone).date()
        return cls(
            now=now,
            zone=zone,
            members=list(FamilyMember.objects.filter(is_active=True)),
            memories=memory_context.memories(),
            topics=list(Topic.objects.values_list("name", flat=True)),
            events=list(Event.objects.upcoming(chat_id, today)),
            reminders=list(Reminder.objects.pending_custom(chat_id)),
            brief_at=Memory.objects.brief_schedule(),
        )

    def sections(self) -> list[str]:
        return [self._now_line(), *self.lasting_sections(), *self._plan_sections()]

    def lasting_sections(self) -> list[str]:
        """Who the family is and what the bot remembers: the same from call to call, so it can be cached."""
        return [
            section("Family", [member_line(member) for member in self.members]),
            section("Topics", [", ".join(self.topics)]),
            section("Memories", [memory_line(memory) for memory in self.memories]),
        ]

    def current_sections(self) -> list[str]:
        """The time and what is planned: these change often, so they come after the cached part."""
        return [self._now_line(), *self._plan_sections()]

    def _now_line(self) -> str:
        return f"Now: {local_time(self.now, self.zone)} ({self.zone.key})"

    def _plan_sections(self) -> list[str]:
        return [
            section("Upcoming events", [event_line(event) for event in self.events]),
            section("Pending reminders", [reminder_line(reminder, self.zone) for reminder in self.reminders]),
            section("Morning brief", [self._brief_line()]),
        ]

    def _brief_line(self) -> str:
        if self.brief_at is None:
            return "off: it has no brief_item memories"
        return f"every day at {self.brief_at:%H:%M}; it holds the brief_item memories"
