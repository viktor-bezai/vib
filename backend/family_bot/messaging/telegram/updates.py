from telegram import Message

from family_bot.domain import IncomingMessage


def to_incoming(message: Message) -> IncomingMessage | None:
    """Our view of a Telegram message, or None when there is no text to read (a sticker, a bare photo)."""
    text = message.text or message.caption
    if not text or message.from_user is None:
        return None
    return IncomingMessage(
        chat_id=message.chat.id,
        message_id=message.message_id,
        author_id=message.from_user.id,
        author_username=message.from_user.username,
        text=text,
        sent_at=message.date,
        edited_at=message.edit_date,
    )
