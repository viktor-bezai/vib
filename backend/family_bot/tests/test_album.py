import asyncio
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase, TestCase

from family_bot.ai.ports import Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.answers import AnswerReply, MediaDelivery, MediaSearch
from family_bot.domain.media import MediaKind
from family_bot.messaging.ports import OutgoingMedia, PointTarget
from family_bot.messaging.telegram.messenger import TelegramMessenger
from family_bot.models import ChatMessage, FamilyMember, MediaItem
from family_bot.services import Album, Assistant, SearchResult
from family_bot.services.assistant import ERASE_FAILED_REPLY, ERASE_NOT_ALLOWED_REPLY
from family_bot.tests.fakes import FakeMessenger, FakeStore, FakeTextModel

CHAT = -1001
TORONTO = ZoneInfo("America/Toronto")
NOW = datetime(2026, 12, 10, 20, 0, tzinfo=TORONTO)


def _kept(message_id: int, sent_at: datetime, kind: str = "photo", **text) -> MediaItem:
    return MediaItem.objects.create(
        chat_id=CHAT,
        message_id=message_id,
        kind=kind,
        sent_at=sent_at,
        telegram_file_id=f"file_{message_id}",
        media_type="image/jpeg",
        **text,
    )


def _search(*words: str, sent_from: date | None = None, sent_to: date | None = None) -> MediaSearch:
    return MediaSearch(words=list(words), sent_from=sent_from, sent_to=sent_to)


class AlbumSearchTests(TestCase):
    def setUp(self) -> None:
        self.album = Album(FakeMessenger(), CHAT, TORONTO)

    def test_a_word_finds_its_other_russian_forms_in_captions_notes_and_descriptions(self) -> None:
        graduation = _kept(1, datetime(2026, 6, 20, 18, 0, tzinfo=TORONTO), caption="Лиза на выпускном")
        noted = _kept(2, datetime(2026, 6, 20, 19, 0, tzinfo=TORONTO), notes="это выпускной, Ялта")
        seen = _kept(
            3, datetime(2026, 7, 1, 12, 0, tzinfo=TORONTO), description="Девочка в платье с дипломом выпускника"
        )
        _kept(4, datetime(2026, 7, 2, 12, 0, tzinfo=TORONTO), description="Собака на пляже")

        found = self.album.find(_search("выпускной"))

        self.assertCountEqual(found.matched, [graduation, noted])
        self.assertNotIn(seen, found.items)  # "выпускника" is another word, not a form of "выпускной".

    def test_days_are_the_familys_days(self) -> None:
        # 22:30 in Toronto on May 31 is already June 1 in UTC; it still belongs to May.
        late_may = _kept(1, datetime(2026, 5, 31, 22, 30, tzinfo=TORONTO))
        _kept(2, datetime(2026, 6, 1, 9, 0, tzinfo=TORONTO))

        found = self.album.find(_search(sent_from=date(2026, 5, 1), sent_to=date(2026, 5, 31)))

        self.assertEqual(found.items, [late_may])

    def test_named_days_still_find_their_photos_when_no_word_matches(self) -> None:
        # "фото с лета" often comes with the word "лето", which no caption says.
        summer = date(2026, 6, 1), date(2026, 8, 31)
        beach = _kept(1, datetime(2026, 7, 23, 12, 0, tzinfo=TORONTO), description="Девочка на пляже у моря")
        _kept(2, datetime(2026, 12, 15, 12, 0, tzinfo=TORONTO), description="Ёлка в гостиной")

        found = self.album.find(_search("лето", sent_from=summer[0], sent_to=summer[1]))

        self.assertEqual(found, SearchResult(matched=[], same_days=[beach]))

    def test_a_kept_pdf_is_found_by_its_text(self) -> None:
        policy = _kept(1, datetime(2026, 12, 21, 9, 23, tzinfo=TORONTO), kind="pdf", description="Полис OAP 1, Audi Q5")

        self.assertEqual(self.album.find(_search("audi")).items, [policy])

    def test_a_pdf_is_never_a_memory_or_a_joke_photo(self) -> None:
        year_ago = datetime(2025, 12, 10, 9, 0, tzinfo=TORONTO)
        photo = _kept(1, year_ago, description="Страховка на машину, фото полиса")
        _kept(2, year_ago, kind="pdf", description="Страховка на машину")

        self.assertEqual([memory.item for memory in self.album.from_this_day(NOW.date())], [photo])
        self.assertEqual(self.album.fitting(["опять эта страховка"], NOW, leave_out=set()), [photo])


class AskingForPhotosTests(TestCase):
    """The model says what to look for, sees what was found, and picks what to send."""

    def setUp(self) -> None:
        dad = FamilyMember.objects.create(telegram_username="dad", telegram_user_id=1, display_name="Витя")
        self.question = ChatMessage.objects.create(
            chat_id=CHAT,
            message_id=50,
            author=dad,
            author_telegram_id=1,
            text="бот, покажи фото с выпускного",
            sent_at=NOW,
        )
        self.photo = _kept(10, datetime(2026, 6, 20, 18, 0, tzinfo=TORONTO), caption="Лиза на выпускном")
        self.model = FakeTextModel(AnswerReply(reply="Держи"), TokenUsage(3000, 80))
        self.messenger = FakeMessenger()
        self.router = ModelRouter({Task.ANSWER_QUESTION: self.model}, {Task.ANSWER_QUESTION: Decimal("2")}, lambda: NOW)
        album = Album(self.messenger, CHAT, TORONTO)
        self.assistant = Assistant(self.router, self.messenger, CHAT, TORONTO, album=album, clock=lambda: NOW)

    def _found(self, delivery: MediaDelivery = MediaDelivery.POINT, reply: str = "Вот выпускной Лизы") -> None:
        self.model.then = [
            AnswerReply(reply="ищу", media_search=_search("выпускной")),
            AnswerReply(reply=reply, send_media=[self.photo.pk, 9999], media_delivery=delivery),
        ]

    def test_it_points_to_the_photo_in_the_chat_and_never_to_a_made_up_id(self) -> None:
        self._found()

        self.assistant.answer(self.question)

        self.assertIn("Лиза на выпускном", self.model.requests[1].user)
        self.assertEqual(self.messenger.pointed, [("Вот выпускной Лизы", [10], 50)])
        self.assertEqual(self.messenger.media, [])

    def test_a_photo_deleted_from_the_chat_comes_as_a_copy(self) -> None:
        self.messenger.deleted = {10}
        self._found()

        self.assistant.answer(self.question)

        self.assertEqual(self.messenger.media, [(CHAT, [OutgoingMedia("file_10", MediaKind.PHOTO)], 50)])

    def test_asked_outright_for_a_copy_it_sends_one(self) -> None:
        self._found(MediaDelivery.SEND, reply="Держи копию")

        self.assistant.answer(self.question)

        self.assertEqual(self.messenger.sent, [(CHAT, "Держи копию", 50)])
        self.assertEqual(self.messenger.media, [(CHAT, [OutgoingMedia("file_10", MediaKind.PHOTO)], 50)])
        self.assertEqual(self.messenger.pointed, [])

    def test_it_searches_once_per_question(self) -> None:
        self.model.answer = AnswerReply(reply="ещё поищу", media_search=_search("выпускной"))

        self.assistant.answer(self.question)

        self.assertEqual(self.model.calls, 2)
        self.assertEqual(self.messenger.media, [])

    def test_a_reply_to_a_kept_photo_leaves_a_note_after_the_chat_is_gone(self) -> None:
        # The photo's chat message was deleted long ago; the kept photo still knows its message id.
        self.question.text, self.question.reply_to_message_id = "бот, это Лиза с бабушкой в Ялте", 10
        self.question.save()
        self.model.answer = AnswerReply(reply="Запомнил", media_note="Лиза с бабушкой в Ялте")

        self.assistant.answer(self.question)

        self.photo.refresh_from_db()
        self.assertEqual(self.photo.notes, "Лиза с бабушкой в Ялте")
        self.assertIn("holds a kept file", self.model.requests[0].user)

    def _asks_to_delete(self, asker_id: int, store: FakeStore) -> None:
        """The asker replies "удали" to the kept photo, and the model (rightly or not) asks to erase it."""
        self.photo.storage_key = "2026/06/2026-06-20_18-00_10.jpg"
        self.photo.save()
        store.files[self.photo.storage_key] = (b"picture", "image/jpeg")
        self.question.text, self.question.reply_to_message_id = "бот, удали это фото", 10
        self.question.author_telegram_id = asker_id
        self.question.save()
        self.model.answer = AnswerReply(reply="Удалил", erase_media=True)
        album = Album(self.messenger, CHAT, TORONTO, store=store, owner_user_id=1)
        Assistant(self.router, self.messenger, CHAT, TORONTO, album=album, clock=lambda: NOW).answer(self.question)

    def test_only_the_owner_can_delete_a_kept_photo_by_asking(self) -> None:
        FamilyMember.objects.create(telegram_username="liza", telegram_user_id=2, display_name="Лиза")
        store = FakeStore()

        self._asks_to_delete(2, store)

        self.assertTrue(MediaItem.objects.filter(pk=self.photo.pk).exists())
        # The model said "Удалил" by mistake; the family hears the truth.
        self.assertEqual(self.messenger.sent[-1], (CHAT, ERASE_NOT_ALLOWED_REPLY, 50))
        self.assertIn("Only Витя may delete it", self.model.requests[0].user)

        self._asks_to_delete(1, store)

        self.assertFalse(MediaItem.objects.filter(pk=self.photo.pk).exists())
        self.assertEqual(store.files, {})

    def test_a_bucket_that_refuses_keeps_the_photo_and_the_answer_says_so(self) -> None:
        store = FakeStore()
        store.down = True

        self._asks_to_delete(1, store)

        self.assertTrue(MediaItem.objects.filter(pk=self.photo.pk).exists())
        self.assertEqual(self.messenger.sent, [(CHAT, ERASE_FAILED_REPLY, 50)])

    def test_an_answer_that_failed_to_go_out_and_is_tried_again_notes_once(self) -> None:
        self.question.reply_to_message_id = 10
        self.question.save()
        self.model.answer = AnswerReply(reply="Запомнил", media_note="Лиза с бабушкой в Ялте")
        self.messenger.refuse_sends = 1

        self.assistant.answer(self.question)
        self.assistant.answer(self.question)

        self.photo.refresh_from_db()
        self.assertEqual(self.photo.notes, "Лиза с бабушкой в Ялте")
        self.assertEqual(self.messenger.sent, [(CHAT, "Запомнил", 50)])


class _RecordingBot:
    """Telegram's Bot, recording which method got what."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, list[str]]] = []

        self.texts: list[str] = []
        # Replies to these come back as plain messages, as Telegram does for a deleted target.
        self.deleted: set[int] = set()

    def __getattr__(self, method: str):
        async def call(**kwargs) -> SimpleNamespace:
            media = kwargs.get("media")
            ids = [item.media for item in media] if media else [kwargs.get(method.removeprefix("send_"))]
            self.calls.append((method, ids))
            self.texts.append(kwargs.get("text") or "")
            reply = kwargs.get("reply_parameters")
            replied = reply is not None and reply.message_id not in self.deleted
            sent = SimpleNamespace(message_id=900, reply_to_message=object() if replied else None)
            return [sent] * len(media) if media else sent

        return call


class SendingMediaTests(SimpleTestCase):
    def test_telegram_gets_albums_it_accepts(self) -> None:
        # Photos and videos share an album, files go alone or with files, a round video always alone.
        bot = _RecordingBot()
        media = [
            OutgoingMedia("p1", MediaKind.PHOTO),
            OutgoingMedia("f1", MediaKind.IMAGE_FILE),
            OutgoingMedia("v1", MediaKind.VIDEO),
            OutgoingMedia("r1", MediaKind.ROUND_VIDEO),
            OutgoingMedia("d1", MediaKind.PDF),
        ]

        asyncio.run(asyncio.to_thread(TelegramMessenger(bot).send_media, CHAT, media))

        self.assertEqual(
            bot.calls,
            [("send_media_group", ["p1", "v1"]), ("send_media_group", ["f1", "d1"]), ("send_video_note", ["r1"])],
        )

    def _point(self, bot: _RecordingBot, chat_id: int, *message_ids: int):
        targets = [PointTarget(message_id, f"20.06.2026 18:0{message_id}") for message_id in message_ids]
        return asyncio.run(asyncio.to_thread(TelegramMessenger(bot).point, chat_id, "Вот <выпускной>", targets, 50))

    def test_one_photo_is_pointed_to_by_a_reply_and_a_deleted_one_is_noticed(self) -> None:
        bot = _RecordingBot()
        bot.deleted = {7}

        self.assertEqual(self._point(bot, CHAT, 6).unreachable, ())
        self.assertEqual(self._point(bot, CHAT, 7).unreachable, (7,))

    def test_several_photos_get_links_only_members_can_open(self) -> None:
        bot = _RecordingBot()

        pointed = self._point(bot, -1001234567890, 5, 6)

        self.assertEqual(pointed.unreachable, ())
        self.assertIn('Вот &lt;выпускной&gt;\n<a href="https://t.me/c/1234567890/5">', bot.texts[0])

    def test_a_chat_without_links_gets_copies_instead(self) -> None:
        bot = _RecordingBot()

        pointed = self._point(bot, 42, 5, 6)  # A private chat: its messages have no links.

        self.assertEqual((pointed.message_id, pointed.unreachable, bot.calls), (None, (5, 6), []))
