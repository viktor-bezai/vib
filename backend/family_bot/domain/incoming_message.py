from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class IncomingImage:
    """A picture in a message: a photo, or an image sent as a file (a screenshot of a schedule)."""

    file_id: str
    media_type: str
    size_bytes: int | None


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
    image: IncomingImage | None = None

    @property
    def wants_answer(self) -> bool:
        """An edit does not ask again: the question was answered when it was first sent."""
        return self.addressed_to_bot and self.edited_at is None
