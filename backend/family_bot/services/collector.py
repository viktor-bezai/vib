from collections.abc import Callable
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from family_bot.domain import IncomingMessage, normalize_username
from family_bot.models import ChatMessage, FamilyMember
from family_bot.services.image_reader import ImageReader
from family_bot.services.retention import is_expired


class MessageCollector:
    """Saves family chat messages for the analyzer, a picture as the text read in it.

    Every other chat is ignored: no row, no AI call. Without an image reader, pictures are kept unread.
    """

    def __init__(
        self,
        family_chat_id: int,
        image_reader: ImageReader | None = None,
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        self._family_chat_id = family_chat_id
        self._image_reader = image_reader
        self._clock = clock

    def record(self, message: IncomingMessage) -> ChatMessage | None:
        if message.chat_id != self._family_chat_id:
            return None
        if is_expired(message.sent_at, self._clock()):
            # A late edit of a message the cleanup already removed: saving it would analyze it again.
            return None
        # Read before the transaction: the AI call takes seconds and must not hold the row lock.
        return self._save(message, self._image_text(message))

    def _image_text(self, message: IncomingMessage) -> str:
        if message.image is None or self._image_reader is None:
            return ""
        # A caption edit keeps the same picture: what was read stays, and nothing pays to read it again.
        # Empty text means the last read failed, so an edit tries again.
        known = (
            ChatMessage.objects.filter(
                chat_id=message.chat_id, message_id=message.message_id, image_file_id=message.image.file_id
            )
            .values_list("image_text", flat=True)
            .first()
        )
        return known or self._image_reader.read(message.image, message.text)

    @transaction.atomic
    def _save(self, message: IncomingMessage, image_text: str) -> ChatMessage:
        image_file_id = message.image.file_id if message.image else ""
        saved = (
            ChatMessage.objects.select_for_update()
            .filter(chat_id=message.chat_id, message_id=message.message_id)
            .first()
        )
        if saved is None:
            return ChatMessage.objects.create(
                chat_id=message.chat_id,
                message_id=message.message_id,
                author=self._author(message),
                author_telegram_id=message.author_id,
                text=message.text,
                sent_at=message.sent_at,
                edited_at=message.edited_at,
                reply_to_message_id=message.replying_to_message_id,
                image_file_id=image_file_id,
                image_text=image_text,
            )
        if (saved.text, saved.image_file_id) != (message.text, image_file_id):
            # New text or a new picture means new meaning ("6" -> "7"), so the message is analyzed again.
            saved.text = message.text
            saved.image_file_id = image_file_id
            saved.image_text = image_text
            saved.edited_at = message.edited_at
            saved.analyzed_at = None
            saved.analysis_attempts = 0
            saved.save(
                update_fields=("text", "image_file_id", "image_text", "edited_at", "analyzed_at", "analysis_attempts")
            )
        return saved

    def _author(self, message: IncomingMessage) -> FamilyMember | None:
        member = FamilyMember.objects.filter(telegram_user_id=message.author_id).first()
        if member is None and message.author_username:
            # Members are entered in the admin by username; the id is learned from their first message.
            member = FamilyMember.objects.filter(
                telegram_username=normalize_username(message.author_username), telegram_user_id__isnull=True
            ).first()
            if member is not None:
                member.telegram_user_id = message.author_id
                member.save(update_fields=("telegram_user_id", "updated_at"))
        return member
