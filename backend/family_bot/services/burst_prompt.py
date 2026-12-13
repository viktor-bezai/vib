"""Writes what the analyzer sends the AI about one burst. Ids, not names, link people, events and memories."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

from family_bot.models import ChatMessage, Reminder
from family_bot.services.chat_lines import message_line, section
from family_bot.services.family_state import FamilyState


@dataclass(frozen=True)
class BurstSnapshot:
    """Everything one analyzer call is based on, read before the call."""

    state: FamilyState
    context: Sequence[ChatMessage]
    burst: Sequence[ChatMessage]
    # New messages that reply to one of the bot's reminders, by their message id.
    replied_reminders: Mapping[int, Reminder] = field(default_factory=dict)


def render(snapshot: BurstSnapshot) -> str:
    zone = snapshot.state.zone
    return "\n\n".join(
        [
            *snapshot.state.sections(),
            section("Earlier messages, already handled", [message_line(m, zone) for m in snapshot.context]),
            section("New messages", [_new_line(m, zone) for m in snapshot.burst]),
            section("Replies to your reminders", [_reply_line(i, r) for i, r in snapshot.replied_reminders.items()]),
        ]
    )


def _new_line(message: ChatMessage, zone: ZoneInfo) -> str:
    line = message_line(message, zone, with_id=True)
    return f"(tried before) {line}" if message.not_done_at else line


def _reply_line(message_id: int, reminder: Reminder) -> str:
    match reminder.kind:
        case Reminder.Kind.EVENT_SOON:
            about = f"the plan event id {reminder.event.pk} ({reminder.event.title})"
        case Reminder.Kind.CUSTOM:
            about = f"a reminder someone asked for, already sent ({reminder.text})"
        case Reminder.Kind.DIGEST:
            about = "the morning digest"
    return f"- message {message_id} replies to your reminder about {about}"
