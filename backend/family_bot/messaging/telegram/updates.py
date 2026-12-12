from telegram import Message, MessageEntity, User
from telegram.constants import ChatType

from family_bot.domain import IncomingImage, IncomingMessage
from family_bot.domain.call_names import calls_by_name

# Image files the AI can read; Telegram photos always arrive as JPEG.
_READABLE_TYPES = frozenset({"image/jpeg", "image/png", "image/gif", "image/webp"})


def to_incoming(message: Message, bot: User, call_names: frozenset[str] = frozenset()) -> IncomingMessage | None:
    """Our view of a Telegram message, or None when there is nothing to read (a sticker, a voice note)."""
    text = message.text or message.caption or ""
    image = _image(message)
    if (not text and image is None) or message.from_user is None:
        return None
    return IncomingMessage(
        chat_id=message.chat.id,
        message_id=message.message_id,
        author_id=message.from_user.id,
        author_username=message.from_user.username,
        text=text,
        sent_at=message.date,
        edited_at=message.edit_date,
        addressed_to_bot=_addressed_to(message, bot) or calls_by_name(text, call_names),
        replying_to_text=_replied_text(message),
        replying_to_message_id=message.reply_to_message.message_id if message.reply_to_message else None,
        image=image,
    )


def _image(message: Message) -> IncomingImage | None:
    if message.photo:
        # Telegram sends each photo in several sizes, smallest first.
        largest = message.photo[-1]
        return IncomingImage(file_id=largest.file_id, media_type="image/jpeg", size_bytes=largest.file_size)
    document = message.document
    if document is not None and document.mime_type in _READABLE_TYPES:
        return IncomingImage(file_id=document.file_id, media_type=document.mime_type, size_bytes=document.file_size)
    return None


def _replied_text(message: Message) -> str | None:
    replied = message.reply_to_message
    return (replied.text or replied.caption) if replied is not None else None


def _addressed_to(message: Message, bot: User) -> bool:
    if message.chat.type == ChatType.PRIVATE:
        return True
    replied = message.reply_to_message
    if replied is not None and replied.from_user is not None and replied.from_user.id == bot.id:
        return True
    entities = message.parse_entities([MessageEntity.MENTION, MessageEntity.TEXT_MENTION]) or (
        message.parse_caption_entities([MessageEntity.MENTION, MessageEntity.TEXT_MENTION])
    )
    tag = f"@{bot.username}".casefold()
    return any(
        (entity.user is not None and entity.user.id == bot.id) or value.casefold() == tag
        for entity, value in entities.items()
    )
