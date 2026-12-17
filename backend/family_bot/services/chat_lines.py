"""How prompts show the family, memories, plans and messages to the AI. Shared, so every task sees them the same way."""

from collections.abc import Iterable
from datetime import datetime
from zoneinfo import ZoneInfo

from family_bot.domain import FileKind
from family_bot.models import ChatMessage, Event, FamilyMember, Memory, Reminder

# Enough for a message with a link and a phone; a longer one is still kept whole in the database.
_OWN_WORDS_MAX = 300
_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def section(title: str, lines: list[str]) -> str:
    return f"## {title}\n" + ("\n".join(lines) if lines else "(none)")


def local_time(moment: datetime, zone: ZoneInfo) -> str:
    local = moment.astimezone(zone)
    return f"{local:%Y-%m-%d} {_WEEKDAYS[local.weekday()]} {local:%H:%M}"


def member_line(member: FamilyMember) -> str:
    also = f", also called {', '.join(member.nicknames)}" if member.nicknames else ""
    return f"- id {member.pk}: {member.display_name} (@{member.telegram_username}){also}"


def memory_line(memory: Memory) -> str:
    topic = f", topic {memory.topic.name}" if memory.topic else ""
    about = f", about {memory.about.display_name}" if memory.about else ""
    said_by = f", said by {memory.said_by.display_name}" if memory.said_by else ""
    day = f" {memory.date:%Y-%m-%d}" if memory.date else ""
    line = f"- id {memory.pk} [{memory.kind}{topic}{about}{said_by}]{day} {memory.text}"
    words = _own_words(memory)
    return f"{line}\n  (their words: {words})" if words else line


def _own_words(memory: Memory) -> str:
    """The original message, so a link or number the short text lost can still be given back. Its picture is left
    out: a whole schedule under every memory would cost on every call."""
    words = memory.source_text.strip()
    if not words or words == memory.text:
        return ""
    return words if len(words) <= _OWN_WORDS_MAX else words[: _OWN_WORDS_MAX - 1] + "…"


def message_line(message: ChatMessage, zone: ZoneInfo, with_id: bool = False) -> str:
    if message.from_bot:
        author = "you (the bot)"
    else:
        author = message.author.display_name if message.author else "someone outside the family list"
    # The author only shared it: "I" and "we" in a forward are whoever wrote it.
    forwarded = f", forwarded from {message.forwarded_from}" if message.forwarded_from else ""
    edited = ", edited" if message.edited_at else ""
    message_id = f"message {message.message_id}, " if with_id else ""
    head = f"{message_id}{local_time(message.sent_at, zone)}, {author}{forwarded}{edited}"
    return f"[{head}] {message.text}{_file(message)}"


_FILE_NAMES = {
    FileKind.PICTURE: "a picture",
    FileKind.PDF: "a PDF",
    # The author's own words, said instead of typed.
    FileKind.VOICE: "a voice message",
    FileKind.CALENDAR: "a calendar invite",
    FileKind.VIDEO: "a video",
}


def _file(message: ChatMessage) -> str:
    if not message.file_id:
        return ""
    # Messages saved before file kinds were kept have none; they leave within 7 days.
    name = _FILE_NAMES[FileKind(message.file_kind)] if message.file_kind else "a file"
    if not message.file_text:
        return f"\n({name} that you could not read)"
    if message.file_kind == FileKind.VOICE:
        return f"\n({name}; what they said:\n{message.file_text}\n)"
    if message.file_kind == FileKind.VIDEO:
        return f"\n({name}; what its preview frame shows:\n{message.file_text}\n)"
    return f"\n({name}; what is in it:\n{message.file_text}\n)"


def _ids(members: Iterable[FamilyMember]) -> str:
    return ", ".join(str(member.pk) for member in members) or "none"


def event_line(event: Event) -> str:
    at = f" {event.starts_at:%H:%M}" if event.starts_at else ""
    repeats = f", repeats {event.recurrence}" if event.recurrence else ""
    remind = f", remind_before {event.remind_before}" if event.remind_before else ""
    return f"- id {event.pk}: {event.starts_on:%Y-%m-%d}{at} {event.title} (people: {_ids(event.people.all())}{repeats}{remind})"


def reminder_line(reminder: Reminder, zone: ZoneInfo) -> str:
    return f"- id {reminder.pk}: at {local_time(reminder.due_at, zone)} {reminder.text} (people: {_ids(reminder.people.all())})"
