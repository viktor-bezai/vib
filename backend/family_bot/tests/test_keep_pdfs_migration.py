from datetime import UTC, datetime
from importlib import import_module

from django.apps import apps
from django.test import TestCase

from family_bot.models import ChatMessage, MediaItem

SENT = datetime(2026, 12, 21, 14, 23, tzinfo=UTC)
keep_recent_pdfs = import_module("family_bot.migrations.0028_keep_pdfs").keep_recent_pdfs


class KeepRecentPdfsTests(TestCase):
    """The PDFs sent before PDFs were kept (an insurance policy, 2026-12-21) are kept from the chat history."""

    def _message(self, message_id: int, file_kind: str, **fields) -> None:
        ChatMessage.objects.create(
            chat_id=-1001,
            message_id=message_id,
            file_id=f"file_{message_id}",
            file_kind=file_kind,
            sent_at=SENT,
            **fields,
        )

    def test_only_the_familys_pdfs_are_kept_once_with_their_text(self) -> None:
        self._message(1, "pdf", text="страховка на Ауди", file_text="Полис Audi Q5")
        self._message(2, "voice", file_text="купи молока")
        self._message(3, "pdf", from_bot=True)

        keep_recent_pdfs(apps, None)
        keep_recent_pdfs(apps, None)

        item = MediaItem.objects.get()
        self.assertEqual(
            (item.message_id, item.kind, item.caption, item.description, item.media_type, item.storage_key),
            (1, "pdf", "страховка на Ауди", "Полис Audi Q5", "application/pdf", ""),
        )
        self.assertEqual(list(MediaItem.objects.waiting_for_copy()), [item])
