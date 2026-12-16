from datetime import timedelta

from telegram import Contact, Message, MessageEntity, User
from telegram.constants import ChatType

from family_bot.domain import IncomingFile, IncomingMessage
from family_bot.domain.call_names import calls_by_name
from family_bot.domain.files import READABLE_MEDIA_TYPES, RECORDING_MEDIA_TYPES, VIDEO_NOTE_MEDIA_TYPE


def to_incoming(message: Message, bot: User, call_names: frozenset[str] = frozenset()) -> IncomingMessage | None:
    """Our view of a Telegram message, or None when there is nothing to read (a sticker, a zip)."""
    text = _text(message)
    file = _file(message)
    if (not text and file is None) or message.from_user is None:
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
        file=file,
    )


def _text(message: Message) -> str:
    # A shared contact has no text, so its name and number become the text the AI reads.
    if message.contact is not None:
        return _contact_text(message.contact)
    return message.text or message.caption or ""


def _contact_text(contact: Contact) -> str:
    name = " ".join(part for part in (contact.first_name, contact.last_name) if part)
    return f"Contact: {name}, {contact.phone_number}"


def _file(message: Message) -> IncomingFile | None:
    if message.photo:
        # Telegram sends each photo in several sizes, smallest first.
        largest = message.photo[-1]
        return IncomingFile(file_id=largest.file_id, media_type="image/jpeg", size_bytes=largest.file_size)
    document = message.document
    if document is not None and document.mime_type in READABLE_MEDIA_TYPES:
        return IncomingFile(file_id=document.file_id, media_type=document.mime_type, size_bytes=document.file_size)
    voice = message.voice
    # A voice message with no type is OGG Opus, Telegram's own format for them.
    voice_type = (voice.mime_type or "audio/ogg") if voice is not None else None
    if voice is not None and voice_type in RECORDING_MEDIA_TYPES:
        return IncomingFile(voice.file_id, voice_type, voice.file_size, duration_seconds=_seconds(voice.duration))
    note = message.video_note
    if note is not None:
        # Telegram gives a round video message no type: it is always MP4.
        return IncomingFile(
            note.file_id, VIDEO_NOTE_MEDIA_TYPE, note.file_size, duration_seconds=_seconds(note.duration)
        )
    return None


def _seconds(duration: int | timedelta) -> int:
    # python-telegram-bot gives a timedelta when PTB_TIMEDELTA is set, and whole seconds otherwise.
    return int(duration.total_seconds()) if isinstance(duration, timedelta) else duration


def _replied_text(message: Message) -> str | None:
    replied = message.reply_to_message
    return (_text(replied) or None) if replied is not None else None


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
