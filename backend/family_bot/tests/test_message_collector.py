from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import TestCase

from family_bot.ai.ports import ProviderUnavailable, Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain import IncomingFile, IncomingMessage
from family_bot.domain.files import FileReading
from family_bot.models import AIUsage, ChatMessage, FamilyMember
from family_bot.services import FileReader, MessageCollector
from family_bot.services.chat_lines import message_line
from family_bot.tests.fakes import FakeFiles, FakeSpeechModel, FakeTextModel

FAMILY_CHAT = -1001
SENT = datetime(2026, 12, 11, 18, 0, tzinfo=UTC)
ZONE = ZoneInfo("America/Toronto")
# A school's invite: a weekly class in UTC, a two-day closure, and a cancelled meeting.
SCHOOL_INVITE = b"""BEGIN:VCALENDAR\r
VERSION:2.0\r
X-WR-CALNAME:Westdale PS\r
BEGIN:VEVENT\r
UID:1\r
SUMMARY:Swim class\r
DTSTART:20261216T220000Z\r
DTEND:20261216T230000Z\r
RRULE:FREQ=WEEKLY;BYDAY=WE\r
LOCATION:Canada Games Pool\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:2\r
SUMMARY:School closed\r
DTSTART;VALUE=DATE:20261221\r
DTEND;VALUE=DATE:20261223\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:3\r
SUMMARY:Parent meeting\r
DTSTART;TZID=America/Toronto:20261217T180000\r
STATUS:CANCELLED\r
END:VEVENT\r
END:VCALENDAR\r
"""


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

    def test_a_forward_shows_the_ai_who_wrote_it(self) -> None:
        FamilyMember.objects.create(telegram_username="kid_example", telegram_user_id=42, display_name="Дочь")

        saved = self.collector.record(_message("Завтра жду всех в 9:00", forwarded_from="Westdale PS"))

        self.assertIn("Дочь, forwarded from Westdale PS] Завтра жду всех в 9:00", message_line(saved, ZONE))


class FileTests(TestCase):
    """A picture, a PDF, a calendar invite or a voice message is read once, on arrival; what was read is what the rest of the bot sees."""

    def setUp(self) -> None:
        self.model = FakeTextModel(FileReading(text="Пн 16:30 плавание"), TokenUsage(1600, 200))
        self.speech = FakeSpeechModel("Бот, напомни завтра в восемь забрать Лизу с плавания")
        router = ModelRouter(
            {Task.READ_FILE: self.model},
            {Task.READ_FILE: Decimal("1"), Task.TRANSCRIBE: Decimal("1")},
            lambda: SENT,
            speech_models={Task.TRANSCRIBE: self.speech},
        )
        self.files = FakeFiles()
        reader = FileReader(router=router, files=self.files, zone=ZONE)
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

    def test_a_calendar_invite_is_read_in_code_in_the_familys_time(self) -> None:
        self.files.data = SCHOOL_INVITE
        file = IncomingFile(file_id="ics_1", media_type="text/calendar", size_bytes=len(SCHOOL_INVITE))

        saved = self.collector.record(_message("", file=file))

        self.assertEqual(
            saved.file_text.splitlines(),
            [
                "Calendar invite (Westdale PS):",
                "- 2026-12-16 Wed 17:00-18:00: Swim class, at Canada Games Pool, repeats FREQ=WEEKLY;BYDAY=WE",
                "- 2026-12-21 Mon to 2026-12-22 Tue (all day): School closed",
                "- CANCELLED: 2026-12-17 Thu 18:00: Parent meeting",
            ],
        )
        self.assertEqual((saved.file_kind, self.model.calls), ("calendar", 0))

    def test_a_broken_calendar_invite_is_kept_unread(self) -> None:
        self.files.data = b"not a calendar"
        file = IncomingFile(file_id="ics_1", media_type="text/calendar", size_bytes=14)

        saved = self.collector.record(_message("", file=file))

        self.assertEqual((saved.file_id, saved.file_text), ("ics_1", ""))

    def test_a_voice_message_is_heard_and_billed_by_the_minute(self) -> None:
        file = IncomingFile(file_id="voice_1", media_type="audio/ogg", size_bytes=40_000, duration_seconds=120)

        saved = self.collector.record(_message("", file=file))

        self.assertEqual(saved.file_text, "Бот, напомни завтра в восемь забрать Лизу с плавания")
        self.assertEqual(saved.file_kind, "voice")
        self.assertEqual(self.speech.requests[0].audio.data, b"picture")
        # Two minutes at $0.0045 a minute; no text model is asked.
        self.assertEqual(AIUsage.objects.get(task=Task.TRANSCRIBE).cost_usd, Decimal("0.009"))
        self.assertEqual(self.model.calls, 0)

    def test_a_recording_longer_than_the_kept_text_is_kept_unheard_without_a_download(self) -> None:
        file = IncomingFile(file_id="voice_1", media_type="audio/ogg", size_bytes=500_000, duration_seconds=16 * 60)

        saved = self.collector.record(_message("", file=file))

        self.assertEqual((saved.file_id, saved.file_text), ("voice_1", ""))
        self.assertEqual((self.files.downloads, len(self.speech.requests)), (0, 0))
