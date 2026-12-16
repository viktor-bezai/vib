from dataclasses import dataclass
from datetime import datetime

from family_bot.domain.call_names import calls_by_name
from family_bot.domain.files import FileKind, IncomingFile


@dataclass(frozen=True)
class IncomingMessage:
    """A chat message as the bot needs it, whichever messenger it came from."""

    chat_id: int
    message_id: int
    author_id: int
    author_username: str | None
    text: str
    sent_at: datetime
    edited_at: datetime | None = None
    # Tagged, a reply to the bot, or a private chat: it gets an answer now instead of waiting for the burst.
    # Not saved: only an answer that was really sent (ChatMessage.answered_at) changes what the burst does.
    addressed_to_bot: bool = False
    # The text of the message this one replies to; shown to the AI, never saved.
    replying_to_text: str | None = None
    # Its id is saved: a reply to one of the bot's reminders changes that plan's reminders.
    replying_to_message_id: int | None = None
    file: IncomingFile | None = None
    # Who wrote a forwarded message ("Westdale PS", "Dr. Lee's office"); the author only shared it.
    forwarded_from: str | None = None

    @property
    def wants_answer(self) -> bool:
        """An edit does not ask again: the question was answered when it was first sent."""
        return self.addressed_to_bot and self.edited_at is None

    def calls_by_voice(self, heard: str, call_names: frozenset[str]) -> bool:
        """A voice message that says the bot's name ("бот, ...") asks like a typed one. Known only once it is
        heard, so it cannot be part of `addressed_to_bot`.
        """
        is_voice = self.file is not None and self.file.kind is FileKind.VOICE
        is_own = self.forwarded_from is None
        return is_voice and is_own and self.edited_at is None and calls_by_name(heard, call_names)
