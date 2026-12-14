from datetime import UTC, datetime, timedelta
from decimal import Decimal

from django.test import TestCase

from family_bot.ai.ports import ProviderUnavailable, Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain import IncomingFile, IncomingMessage
from family_bot.domain.files import FileReading
from family_bot.models import ChatMessage, FamilyMember
from family_bot.services import FileReader, MessageCollector
from family_bot.tests.fakes import FakeFiles, FakeTextModel

FAMILY_CHAT = -1001
SENT = datetime(2026, 12, 11, 18, 0, tzinfo=UTC)


def _message(text: str = "Полина, завтра репетиция", chat_id: int = FAMILY_CHAT, **changes) -> IncomingMessage:
    fields = {"message_id": 7, "author_id": 42, "author_username": "Kid_Example", "sent_at": SENT, **changes}
    return IncomingMessage(chat_id=chat_id, text=text, **fields)


class MessageCollectorTests(TestCase):
    def setUp(self) -> None:
        self.collector = MessageCollector(family_chat_id=FAMILY_CHAT, clock=lambda: SENT)

    def test_another_chat_leaves_no_trace(self) -> None:
        self.assertIsNone(self.collector.record(_message(chat_id=-1009)))
        self.assertFalse(ChatMessage.objects.exists())

    def test_an_edit_is_analyzed_again(self) -> None:
        saved = self.collector.record(_message("репетиция в 6"))
        ChatMessage.objects.filter(pk=saved.pk).update(analyzed_at=SENT)

        self.collector.record(_message("репетиция в 7", edited_at=SENT))

        saved.refresh_from_db()
        self.assertEqual(saved.text, "репетиция в 7")
        self.assertIsNone(saved.analyzed_at)

    def test_the_same_message_twice_is_not_analyzed_again(self) -> None:
        saved = self.collector.record(_message())
        ChatMessage.objects.filter(pk=saved.pk).update(analyzed_at=SENT)

        self.collector.record(_message())

        saved.refresh_from_db()
        self.assertIsNotNone(saved.analyzed_at)

    def test_a_late_edit_of_a_deleted_message_is_not_saved_again(self) -> None:
        late_edit = _message(sent_at=SENT - timedelta(days=8), edited_at=SENT)

        self.assertIsNone(self.collector.record(late_edit))
        self.assertFalse(ChatMessage.objects.exists())

    def test_learns_a_members_telegram_id_from_their_username(self) -> None:
        kid = FamilyMember.objects.create(telegram_username="kid_example", display_name="Дочь")

        saved = self.collector.record(_message())

        kid.refresh_from_db()
        self.assertEqual(saved.author, kid)
        self.assertEqual(kid.telegram_user_id, 42)


class FileTests(TestCase):
    """A picture or a PDF is read once, on arrival; what was read is what the rest of the bot sees."""

    def setUp(self) -> None:
        self.model = FakeTextModel(FileReading(text="Пн 16:30 плавание"), TokenUsage(1600, 200))
        router = ModelRouter({Task.READ_FILE: self.model}, {Task.READ_FILE: Decimal("1")}, lambda: SENT)
        self.files = FakeFiles()
        reader = FileReader(router=router, files=self.files)
        self.collector = MessageCollector(family_chat_id=FAMILY_CHAT, file_reader=reader, clock=lambda: SENT)

    def _picture(self, file_id: str = "file_1", caption: str = "расписание", **changes) -> IncomingMessage:
        file = IncomingFile(file_id=file_id, media_type="image/jpeg", size_bytes=1000)
        return _message(caption, file=file, **changes)

    def test_a_caption_edit_keeps_what_was_read_without_reading_again(self) -> None:
        saved = self.collector.record(self._picture())
        self.collector.record(self._picture(caption="расписание Лизы", edited_at=SENT))

        saved.refresh_from_db()
        self.assertEqual((saved.text, saved.file_text), ("расписание Лизы", "Пн 16:30 плавание"))
        self.assertEqual(self.model.calls, 1)
        self.assertEqual(self.model.requests[0].attachments[0].data, b"picture")

    def test_a_new_picture_is_read_and_analyzed_again(self) -> None:
        saved = self.collector.record(self._picture())
        ChatMessage.objects.filter(pk=saved.pk).update(analyzed_at=SENT)
        self.model.answer = FileReading(text="Ср 17:00 рисование")

        self.collector.record(self._picture(file_id="file_2", edited_at=SENT))

        saved.refresh_from_db()
        self.assertEqual(saved.file_text, "Ср 17:00 рисование")
        self.assertIsNone(saved.analyzed_at)

    def test_a_failed_read_is_tried_again_on_the_next_edit(self) -> None:
        self.model.fail_with = ProviderUnavailable("busy")
        saved = self.collector.record(self._picture())
        self.model.fail_with = None

        self.collector.record(self._picture(caption="расписание Лизы", edited_at=SENT))

        saved.refresh_from_db()
        self.assertEqual(saved.file_text, "Пн 16:30 плавание")

    def test_a_picture_too_big_for_the_ai_is_kept_unread_without_a_download(self) -> None:
        file = IncomingFile(file_id="file_1", media_type="image/png", size_bytes=20_000_000)

        saved = self.collector.record(_message("", file=file))

        self.assertEqual((saved.file_id, saved.file_text), ("file_1", ""))
        self.assertEqual((self.files.downloads, self.model.calls), (0, 0))

    def test_a_pdf_too_big_for_a_picture_is_read_and_keeps_more_text(self) -> None:
        self.model.answer = FileReading(text="Концерт 17 декабря в 18:30. " * 1000)
        file = IncomingFile(file_id="file_1", media_type="application/pdf", size_bytes=5_000_000)

        saved = self.collector.record(_message("письмо из школы", file=file))

        self.assertEqual(len(saved.file_text), 12_000)
        self.assertEqual(self.model.requests[0].attachments[0].media_type, "application/pdf")
