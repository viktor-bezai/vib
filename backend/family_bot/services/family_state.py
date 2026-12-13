"""What every prompt tells the AI about the family, read once and written the same way everywhere."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from family_bot.domain.brief import brief_send_at
from family_bot.models import Event, FamilyMember, Memory, Reminder
from family_bot.services.chat_lines import event_line, local_time, member_line, memory_line, reminder_line, section
from family_bot.services.memory_context import MemoryContext


@dataclass(frozen=True)
class FamilyState:
    """The family, what the bot remembers and what is planned, at one moment."""

    now: datetime
    zone: ZoneInfo
    members: Sequence[FamilyMember]
    memories: Sequence[Memory]
    events: Sequence[Event]
    reminders: Sequence[Reminder]

    @classmethod
    def load(cls, chat_id: int, now: datetime, zone: ZoneInfo, memory_context: MemoryContext) -> "FamilyState":
        today = now.astimezone(zone).date()
        return cls(
            now=now,
            zone=zone,
            members=list(FamilyMember.objects.filter(is_active=True)),
            memories=memory_context.memories(),
            events=list(Event.objects.upcoming(chat_id, today)),
            reminders=list(Reminder.objects.pending_custom(chat_id)),
        )

    def sections(self) -> list[str]:
        return [
            f"Now: {local_time(self.now, self.zone)} ({self.zone.key})",
            section("Family", [member_line(member) for member in self.members]),
            section("Memories", [memory_line(memory) for memory in self.memories]),
            section("Upcoming events", [event_line(event) for event in self.events]),
            section("Pending reminders", [reminder_line(reminder, self.zone) for reminder in self.reminders]),
            section("Morning brief", [self._brief_line()]),
        ]

    def _brief_line(self) -> str:
        if not any(memory.kind == Memory.Kind.BRIEF_ITEM for memory in self.memories):
            return "off: it has no brief_item memories"
        send_at = brief_send_at(m.text for m in self.memories if m.kind == Memory.Kind.BRIEF_TIME)
        return f"every day at {send_at:%H:%M}; it holds the brief_item memories"
