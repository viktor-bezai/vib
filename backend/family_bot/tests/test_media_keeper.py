from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase

from family_bot.ai.ports import Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain import IncomingFile, IncomingMessage
from family_bot.domain.files import FileReading
from family_bot.models import MediaItem
from family_bot.services import FileReader, MediaKeeper, MessageCollector, erase_media
from family_bot.storage.ports import StoreFailed
from family_bot.tests.fakes import FakeFiles, FakeSpeechModel, FakeStore, FakeTextModel

FAMILY_CHAT = -1001
SENT = datetime(2026, 12, 11, 18, 0, tzinfo=UTC)
ZONE = ZoneInfo("America/Toronto")
PHOTO = IncomingFile(file_id="photo_1", media_type="image/jpeg", size_bytes=200_000, unique_id="AQAD1")
OTHER_PHOTO = replace(PHOTO, file_id="photo_2", unique_id="AQAD2")


class MediaKeeperTests(TestCase):
    """Every photo and video in the family chat is kept for good, with a copy in the bucket."""

    def setUp(self) -> None:
        model = FakeTextModel(FileReading(text="Лиза и Аня на пляже"), TokenUsage(1600, 60))
        router = ModelRouter(
            {Task.READ_FILE: model},
            {Task.READ_FILE: Decimal("1"), Task.TRANSCRIBE: Decimal("1")},
            lambda: SENT,
            speech_models={Task.TRANSCRIBE: FakeSpeechModel("купи молока")},
        )
        self.files = FakeFiles()
        reader = FileReader(router=router, files=self.files, zone=ZONE)
        self.collector = MessageCollector(family_chat_id=FAMILY_CHAT, file_reader=reader, clock=lambda: SENT)
        self.store = FakeStore()
        self.keeper = MediaKeeper(files=self.files, store=self.store, zone=ZONE)

    def _send(self, file: IncomingFile, caption: str = "море!", **changes) -> None:
        fields = {"message_id": 7, "author_id": 42, "author_username": "dad", "sent_at": SENT, **changes}
        message = IncomingMessage(chat_id=FAMILY_CHAT, text=caption, file=file, **fields)
        self.keeper.keep(message, self.collector.record(message))

    def test_a_photo_is_kept_with_a_copy_and_what_the_ai_saw(self) -> None:
        self._send(PHOTO)

        item = MediaItem.objects.get()
        self.assertEqual((item.kind, item.caption, item.description), ("photo", "море!", "Лиза и Аня на пляже"))
        self.assertEqual(item.storage_key, "2026/12/2026-12-11_13-00_7.jpg")
        self.assertEqual(self.store.files[item.storage_key], (b"picture", "image/jpeg"))

    def test_a_kept_photo_forwarded_back_to_the_chat_is_not_kept_twice(self) -> None:
        self._send(PHOTO)
        # Forwarded, or the bot's own copy shared again: a new file_id, the same file.
        forwarded = IncomingFile(
            file_id="photo_1_again", media_type="image/jpeg", size_bytes=200_000, unique_id="AQAD1"
        )

        self._send(forwarded, caption="помните?", message_id=8)

        self.assertEqual(list(MediaItem.objects.values_list("message_id", flat=True)), [7])
        self.assertEqual(self.store.puts, 1)

    def test_new_years_eve_is_filed_in_december_in_the_familys_time(self) -> None:
        self._send(PHOTO, sent_at=datetime(2027, 1, 1, 3, 30, tzinfo=UTC))

        self.assertEqual(MediaItem.objects.get().storage_key, "2026/12/2026-12-31_22-30_7.jpg")

    def test_a_pdf_is_kept_with_a_copy_and_its_text_to_find_it_by(self) -> None:
        self._send(IncomingFile("pdf_1", "application/pdf", 40_000, unique_id="AgAD1"), caption="страховка на Ауди")

        item = MediaItem.objects.get()
        self.assertEqual(
            (item.kind, item.caption, item.description), ("pdf", "страховка на Ауди", "Лиза и Аня на пляже")
        )
        self.assertEqual(self.store.files[item.storage_key], (b"picture", "application/pdf"))
        self.assertTrue(item.storage_key.endswith("_7.pdf"))

    def test_voice_messages_and_odd_files_are_not_kept(self) -> None:
        self._send(IncomingFile("voice_1", "audio/ogg", 1000, duration_seconds=5), message_id=8)
        # A "video" whose app calls it a web page would open as one from its link.
        self._send(IncomingFile("odd_1", "text/html", 1000, is_video=True), message_id=9)

        self.assertFalse(MediaItem.objects.exists())

    def test_a_video_too_big_to_download_keeps_only_its_telegram_id(self) -> None:
        preview = IncomingFile(file_id="thumb_1", media_type="image/jpeg", size_bytes=5000)
        video = IncomingFile("video_1", "video/mp4", 50_000_000, duration_seconds=90, is_video=True, preview=preview)

        self._send(video)
        self.assertEqual(self.keeper.copy_missing(), 0)

        item = MediaItem.objects.get()
        self.assertEqual((item.kind, item.telegram_file_id, item.storage_key), ("video", "video_1", ""))
        self.assertEqual(item.description, "Лиза и Аня на пляже")
        # Only the preview was downloaded, to read it.
        self.assertEqual(self.files.downloaded, ["thumb_1"])

    def test_a_failed_copy_is_made_at_night(self) -> None:
        self.store.down = True
        self._send(PHOTO)
        self.assertEqual(MediaItem.objects.get().storage_key, "")

        self.store.down = False
        self.assertEqual(self.keeper.copy_missing(), 1)
        self.assertEqual(MediaItem.objects.get().storage_key, "2026/12/2026-12-11_13-00_7.jpg")

    def test_a_night_run_stops_at_the_first_failure_so_a_down_store_cannot_hold_the_bot(self) -> None:
        self.store.down = True
        self._send(PHOTO)
        self._send(OTHER_PHOTO, message_id=8)

        self.assertEqual(self.keeper.copy_missing(), 0)
        attempts = list(MediaItem.objects.order_by("message_id").values_list("copy_attempts", flat=True))
        self.assertEqual(attempts, [2, 1])

    def test_a_file_telegram_no_longer_gives_does_not_hold_back_newer_ones(self) -> None:
        self.store.down = True
        self._send(IncomingFile(file_id="gone_1", media_type="image/jpeg", size_bytes=1000))
        self._send(OTHER_PHOTO, message_id=8)
        self.store.down = False
        self.files.missing = {"gone_1"}

        self.assertEqual(self.keeper.copy_missing(), 1)
        self.assertEqual(MediaItem.objects.get(message_id=8).storage_key, "2026/12/2026-12-11_13-00_8.jpg")

    def test_a_caption_edit_updates_the_caption_without_copying_again(self) -> None:
        self._send(PHOTO)
        self._send(PHOTO, caption="море, день третий", edited_at=SENT)

        self.assertEqual(MediaItem.objects.get().caption, "море, день третий")
        self.assertEqual(self.store.puts, 1)

    def test_erasing_keeps_the_row_until_the_copy_is_gone(self) -> None:
        self._send(PHOTO)
        item = MediaItem.objects.get()

        self.store.down = True
        with self.assertRaises(StoreFailed):
            erase_media(item, self.store)
        self.assertTrue(MediaItem.objects.exists())

        self.store.down = False
        erase_media(item, self.store)
        self.assertFalse(MediaItem.objects.exists())
        self.assertEqual(self.store.files, {})


class MediaAdminTests(TestCase):
    def test_staff_who_may_only_look_cannot_delete_for_good(self) -> None:
        viewer = get_user_model().objects.create_user(email="viewer@example.com", password=None, is_staff=True)
        viewer.user_permissions.add(Permission.objects.get(codename="view_mediaitem"))
        self.client.force_login(viewer)
        # Django shows the actions only when the list has rows.
        MediaItem.objects.create(
            chat_id=FAMILY_CHAT, message_id=7, kind="photo", sent_at=SENT, telegram_file_id="p", media_type="image/jpeg"
        )

        page = self.client.get("/admin/family_bot/mediaitem/")

        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, "delete_for_good")
