"""How prompts show the family, memories and messages to the AI. Shared, so every task sees them the same way."""

from datetime import datetime
from zoneinfo import ZoneInfo

from family_bot.models import ChatMessage, FamilyMember, Memory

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
    about = f", about {memory.about.display_name}" if memory.about else ""
    said_by = f", said by {memory.said_by.display_name}" if memory.said_by else ""
    day = f" {memory.date:%Y-%m-%d}" if memory.date else ""
    return f"- id {memory.pk} [{memory.kind}{about}{said_by}]{day} {memory.text}"


def message_line(message: ChatMessage, zone: ZoneInfo, with_id: bool = False) -> str:
    author = message.author.display_name if message.author else "someone outside the family list"
    edited = ", edited" if message.edited_at else ""
    message_id = f"message {message.message_id}, " if with_id else ""
    return f"[{message_id}{local_time(message.sent_at, zone)}, {author}{edited}] {message.text}"
