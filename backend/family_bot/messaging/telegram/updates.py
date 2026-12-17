from datetime import timedelta

from telegram import (
    Contact,
    Location,
    Message,
    MessageEntity,
    MessageOrigin,
    MessageOriginChannel,
    MessageOriginChat,
    MessageOriginHiddenUser,
    MessageOriginUser,
    PhotoSize,
    User,
    Venue,
    Video,
)
from telegram.constants import ChatType

from family_bot.domain import IncomingFile, IncomingMessage
from family_bot.domain.call_names import calls_by_name
from family_bot.domain.files import (
    CALENDAR_MEDIA_TYPE,
    READABLE_MEDIA_TYPES,
    RECORDING_MEDIA_TYPES,
    VIDEO_MEDIA_TYPE,
    VIDEO_NOTE_MEDIA_TYPE,
)


def to_incoming(message: Message, bot: User, call_names: frozenset[str] = frozenset()) -> IncomingMessage | None:
    """Our view of a Telegram message, or None when there is nothing to read (a sticker, a zip, a live location)."""
    text = _text(message)
    file = _file(message)
    # Bots are never family; and a copy the bot itself sent back must not be read or kept as new.
    if (not text and file is None) or message.from_user is None or message.from_user.is_bot:
        return None
    forwarded_from = _origin_name(message.forward_origin) if message.forward_origin else None
    return IncomingMessage(
        chat_id=message.chat.id,
        message_id=message.message_id,
        author_id=message.from_user.id,
        author_username=message.from_user.username,
        text=text,
        sent_at=message.date,
        edited_at=message.edit_date,
        addressed_to_bot=_addressed_to(message, bot, call_names, forwarded=forwarded_from is not None),
        replying_to_text=_replied_text(message),
        replying_to_message_id=message.reply_to_message.message_id if message.reply_to_message else None,
        file=file,
        forwarded_from=forwarded_from,
    )


def _text(message: Message) -> str:
    # A shared contact or place has no text, so what it holds becomes the text the AI reads.
    if message.contact is not None:
        return _contact_text(message.contact)
    if message.venue is not None:
        return _venue_text(message.venue)
    if message.location is not None:
        return _location_text(message.location)
    return message.text or message.caption or ""


def _contact_text(contact: Contact) -> str:
    name = " ".join(part for part in (contact.first_name, contact.last_name) if part)
    return f"Contact: {name}, {contact.phone_number}"


def _venue_text(venue: Venue) -> str:
    return f"Place: {venue.title}, {venue.address} ({_map_link(venue.location)})"


def _location_text(location: Location) -> str:
    # A live location moves and is sent again every few seconds as an edit; only a fixed point is kept.
    if location.live_period is not None:
        return ""
    return f"Location: {location.latitude:.5f}, {location.longitude:.5f} ({_map_link(location)})"


def _map_link(location: Location) -> str:
    # The bot can give this back when someone asks where the place is.
    return f"https://maps.google.com/?q={location.latitude:.5f},{location.longitude:.5f}"


def _origin_name(origin: MessageOrigin) -> str:
    """Who wrote a forwarded message: a person, a group or a channel (with its signer, when shown)."""
    match origin:
        case MessageOriginUser():
            return origin.sender_user.full_name
        case MessageOriginHiddenUser():
            return origin.sender_user_name
        case MessageOriginChat():
            return _signed(origin.sender_chat.title, origin.author_signature)
        case MessageOriginChannel():
            return _signed(origin.chat.title, origin.author_signature)
    return "someone"


def _signed(chat_title: str | None, signature: str | None) -> str:
    title = chat_title or "a chat"
    return f"{signature} in {title}" if signature else title


def _file(message: Message) -> IncomingFile | None:
    if message.photo:
        # Telegram sends each photo in several sizes, smallest first.
        return _picture(message.photo[-1])
    if message.video is not None:
        return _video(message.video)
    document = message.document
    if document is not None:
        media_type = _document_type(document.mime_type, document.file_name)
        if media_type in READABLE_MEDIA_TYPES:
            return IncomingFile(
                file_id=document.file_id,
                media_type=media_type,
                size_bytes=document.file_size,
                is_document=True,
                unique_id=document.file_unique_id,
            )
    voice = message.voice
    # A voice message with no type is OGG Opus, Telegram's own format for them.
    voice_type = (voice.mime_type or "audio/ogg") if voice is not None else None
    if voice is not None and voice_type in RECORDING_MEDIA_TYPES:
        return IncomingFile(voice.file_id, voice_type, voice.file_size, duration_seconds=_seconds(voice.duration))
    note = message.video_note
    if note is not None:
        # Telegram gives a round video message no type: it is always MP4.
        return IncomingFile(
            note.file_id,
            VIDEO_NOTE_MEDIA_TYPE,
            note.file_size,
            duration_seconds=_seconds(note.duration),
            unique_id=note.file_unique_id,
        )
    return None


def _picture(size: PhotoSize) -> IncomingFile:
    # Telegram sends photos and video previews as JPEG.
    return IncomingFile(
        file_id=size.file_id, media_type="image/jpeg", size_bytes=size.file_size, unique_id=size.file_unique_id
    )


def _video(video: Video) -> IncomingFile:
    return IncomingFile(
        file_id=video.file_id,
        unique_id=video.file_unique_id,
        media_type=video.mime_type or VIDEO_MEDIA_TYPE,
        size_bytes=video.file_size,
        duration_seconds=_seconds(video.duration),
        is_video=True,
        preview=_picture(video.thumbnail) if video.thumbnail is not None else None,
    )


def _document_type(mime_type: str | None, file_name: str | None) -> str | None:
    # Some apps send an invite as a plain file; its name still says what it is.
    if file_name and file_name.lower().endswith(".ics"):
        return CALENDAR_MEDIA_TYPE
    return mime_type


def _seconds(duration: int | timedelta) -> int:
    # python-telegram-bot gives a timedelta when PTB_TIMEDELTA is set, and whole seconds otherwise.
    return int(duration.total_seconds()) if isinstance(duration, timedelta) else duration


def _replied_text(message: Message) -> str | None:
    replied = message.reply_to_message
    return (_text(replied) or None) if replied is not None else None


def _addressed_to(message: Message, bot: User, call_names: frozenset[str], forwarded: bool) -> bool:
    if message.chat.type == ChatType.PRIVATE:
        return True
    # A forward holds someone else's words: a "бот" or a tag in them never called this bot.
    if forwarded:
        return False
    if calls_by_name(message.text or message.caption or "", call_names):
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
