import logging
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction

from family_bot.domain import IncomingMessage
from family_bot.domain.media import storage_key
from family_bot.messaging.ports import DownloadFailed, FileSource
from family_bot.models import ChatMessage, MediaItem
from family_bot.storage.ports import MediaStore, StoreFailed

logger = logging.getLogger(__name__)


class MediaKeeper:
    """Use case: keeps every photo, video and PDF sent to the family chat, for good (docs/PLAN.md 1.6).

    Each gets a row with Telegram's id and what the AI saw in it, and a copy in the private bucket. A copy that
    fails is tried again at night, up to MediaItem.MAX_COPY_ATTEMPTS times.
    """

    def __init__(self, files: FileSource, store: MediaStore, zone: ZoneInfo) -> None:
        self._files = files
        self._store = store
        # Folders and file names in the bucket follow the family's own calendar.
        self._zone = zone

    @property
    def capabilities(self) -> tuple[str, ...]:
        return ("keep every photo, video and PDF sent to the chat, for good, in private storage",)

    def keep(self, message: IncomingMessage, saved: ChatMessage) -> None:
        """Keeps the photo, video or PDF in a message the collector saved. Anything else is left alone."""
        file = message.file
        kind = file.media_kind if file is not None else None
        if file is None or kind is None:
            return
        kept = MediaItem.objects.filter(chat_id=saved.chat_id)
        if (
            file.unique_id
            and kept.filter(telegram_file_unique_id=file.unique_id).exclude(message_id=saved.message_id).exists()
        ):
            logger.info("Message %s holds a file kept already", saved.message_id)
            return
        item = kept.filter(message_id=saved.message_id).first()
        if item is None:
            item = MediaItem(chat_id=saved.chat_id, message_id=saved.message_id, sent_at=saved.sent_at)
        elif item.telegram_file_id != file.file_id:
            # An edit that swapped the file: the new one needs its own copy, under the same key.
            item.storage_key, item.copy_attempts = "", 0
        item.kind = kind.value
        item.author = saved.author
        item.caption = message.text
        item.description = saved.file_text
        item.telegram_file_id = file.file_id
        item.telegram_file_unique_id = file.unique_id
        item.media_type = file.media_type
        item.size_bytes = file.size_bytes
        try:
            with transaction.atomic():
                item.save()
        except IntegrityError:
            # The check above missed it in a race: the constraint is the safety net, not a crash.
            logger.info("Message %s holds a file kept already", saved.message_id)
            return
        if not item.storage_key:
            try:
                self._copy(item)
            except StoreFailed:
                pass  # Logged and counted in _copy; the night run tries again.

    def copy_missing(self) -> int:
        """Tries again the copies that failed (the store or Telegram was down). Returns how many it made.

        A file Telegram did not give is skipped, so it cannot hold back newer ones. A store that is down stops the
        run: the rest would only wait on it too, and the bot waits with them.
        """
        copied = 0
        for item in MediaItem.objects.waiting_for_copy():
            try:
                copied += self._copy(item)
            except StoreFailed:
                break
        return copied

    def _copy(self, item: MediaItem) -> bool:
        """Copies the file to the store. False when it cannot be copied now; raises StoreFailed when the store is
        down, so the caller decides whether to go on."""
        if not item.can_be_copied:
            logger.info("Kept %s without a copy: %d bytes is more than a bot may download", item, item.size_bytes)
            return False
        key = storage_key(item.message_id, item.sent_at, item.media_type, self._zone)
        try:
            data = self._files.download(item.telegram_file_id)
        except DownloadFailed as error:
            self._failed(item, error)
            return False
        try:
            self._store.put(key, data, item.media_type)
        except StoreFailed as error:
            self._failed(item, error)
            raise
        item.storage_key = key
        item.save(update_fields=("storage_key", "updated_at"))
        return True

    def _failed(self, item: MediaItem, error: Exception) -> None:
        logger.warning("No copy of %s yet: %s", item, error)
        item.copy_attempts += 1
        item.save(update_fields=("copy_attempts", "updated_at"))


def erase_media(item: MediaItem, store: MediaStore) -> None:
    """Deletes a kept file for good: its copy first, so a failed delete never leaves a copy nobody can
    find. Raises StoreFailed and keeps the row when the copy could not be deleted."""
    if item.storage_key:
        store.delete(item.storage_key)
    item.delete()
