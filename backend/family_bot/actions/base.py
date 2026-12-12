from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol, TypeVar
from zoneinfo import ZoneInfo

from family_bot.models import ChatMessage, FamilyMember

ActionT = TypeVar("ActionT", contravariant=True)


class ActionRejected(Exception):
    """The AI asked for something our checks do not allow. Only this action is skipped."""


@dataclass(frozen=True)
class Reply:
    """What the family must be told after an action. The bot says `facts` in its own voice; `exact` (a list
    that must stay word for word) goes out as written, under it. `facts` alone is the fallback when the AI cannot.
    """

    facts: str
    exact: str = ""
    keep: tuple[str, ...] = ()  # Words the voiced line must contain as they are, besides every time in `facts`.


@dataclass(frozen=True)
class Outcome:
    """What the family sees after an action: a ✍ on the message it came from, a reply, or both."""

    saved_message_id: int | None = None
    reply: Reply | None = None
    reply_to: int | None = None


@dataclass(frozen=True)
class ActionContext:
    """The burst an action belongs to, and the checks every handler shares."""

    chat_id: int
    now: datetime
    zone: ZoneInfo
    messages: Mapping[int, ChatMessage]  # The burst's new messages, by their Telegram id.

    @property
    def today(self) -> date:
        return self.now.astimezone(self.zone).date()

    def source(self, message_id: int) -> ChatMessage:
        """The message an action comes from. It must be in this burst, so old chat cannot be acted on twice."""
        try:
            return self.messages[message_id]
        except KeyError:
            raise ActionRejected(f"message {message_id} is not in this burst") from None

    def member(self, member_id: int) -> FamilyMember:
        member = FamilyMember.objects.filter(pk=member_id, is_active=True).first()
        if member is None:
            raise ActionRejected(f"no family member {member_id}")
        return member

    def members(self, member_ids: Iterable[int]) -> list[FamilyMember]:
        return [self.member(member_id) for member_id in dict.fromkeys(member_ids)]


class ActionHandler(Protocol[ActionT]):
    """Command: checks one kind of action and applies it. Raises ActionRejected when a check fails."""

    # What it lets the bot do for the family, told to the model that answers. None: nothing on its own.
    capability: str | None

    def apply(self, action: ActionT, context: ActionContext) -> Outcome: ...


def required_text(value: str, field: str, max_length: int) -> str:
    text = value.strip()
    if not text or len(text) > max_length:
        raise ActionRejected(f"{field} must have 1 to {max_length} characters")
    return text
