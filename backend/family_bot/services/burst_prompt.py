"""Writes what the analyzer sends the AI about one burst. Ids, not names, link people, events and memories."""

from collections.abc import Sequence
from dataclasses import dataclass

from family_bot.models import ChatMessage
from family_bot.services.chat_lines import message_line, section
from family_bot.services.family_state import FamilyState


@dataclass(frozen=True)
class BurstSnapshot:
    """Everything one analyzer call is based on, read before the call."""

    state: FamilyState
    context: Sequence[ChatMessage]
    burst: Sequence[ChatMessage]


def render(snapshot: BurstSnapshot) -> str:
    zone = snapshot.state.zone
    return "\n\n".join(
        [
            *snapshot.state.sections(),
            section("Earlier messages, already handled", [message_line(m, zone) for m in snapshot.context]),
            section("New messages", [message_line(m, zone, with_id=True) for m in snapshot.burst]),
        ]
    )
