import asyncio
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase, TestCase

from family_bot.ai.ports import Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.answers import AnswerReply, MediaSearch
from family_bot.domain.media import MediaKind
from family_bot.messaging.ports import OutgoingMedia
from family_bot.messaging.telegram.messenger import TelegramMessenger
from family_bot.models import ChatMessage, FamilyMember, MediaItem
from family_bot.services import Album, Assistant
from family_bot.tests.fakes import FakeMessenger, FakeTextModel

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

        self.assertCountEqual(found, [graduation, noted])
        self.assertNotIn(seen, found)  # "выпускника" is another word, not a form of "выпускной".

    def test_days_are_the_familys_days(self) -> None:
        # 22:30 in Toronto on May 31 is already June 1 in UTC; it still belongs to May.
        late_may = _kept(1, datetime(2026, 5, 31, 22, 30, tzinfo=TORONTO))
        _kept(2, datetime(2026, 6, 1, 9, 0, tzinfo=TORONTO))

        found = self.album.find(_search(sent_from=date(2026, 5, 1), sent_to=date(2026, 5, 31)))

        self.assertEqual(found, [late_may])


class AskingForPhotosTests(TestCase):
    """The model says what to look for, sees what was found, and picks what to send."""

    def setUp(self) -> None:
        dad = FamilyMember.objects.create(telegram_username="dad", telegram_user_id=1, display_name="Витя")
        self.question = ChatMessage.objects.create(
            chat_id=CHAT, message_id=50, author=dad, text="бот, покажи фото с выпускного", sent_at=NOW
        )
        self.photo = _kept(10, datetime(2026, 6, 20, 18, 0, tzinfo=TORONTO), caption="Лиза на выпускном")
        self.model = FakeTextModel(AnswerReply(reply="Держи"), TokenUsage(3000, 80))
        self.messenger = FakeMessenger()
        router = ModelRouter({Task.ANSWER_QUESTION: self.model}, {Task.ANSWER_QUESTION: Decimal("2")}, lambda: NOW)
        album = Album(self.messenger, CHAT, TORONTO)
        self.assistant = Assistant(router, self.messenger, CHAT, TORONTO, album=album, clock=lambda: NOW)

    def test_the_found_photos_it_picks_are_sent_and_a_made_up_id_is_not(self) -> None:
        self.model.then = [
            AnswerReply(reply="ищу", media_search=_search("выпускной")),
            AnswerReply(reply="Вот выпускной Лизы", send_media=[self.photo.pk, 9999]),
        ]

        self.assistant.answer(self.question)

        self.assertIn("Лиза на выпускном", self.model.requests[1].user)
        self.assertEqual(self.messenger.sent, [(CHAT, "Вот выпускной Лизы", 50)])
        self.assertEqual(self.messenger.media, [(CHAT, [OutgoingMedia("file_10", MediaKind.PHOTO)], 50)])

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
        self.assertIn("holds a kept photo", self.model.requests[0].user)


class _RecordingBot:
    """Telegram's Bot, recording which method got what."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, list[str]]] = []

    def __getattr__(self, method: str):
        async def call(**kwargs) -> None:
            media = kwargs.get("media")
            ids = [item.media for item in media] if media else [kwargs.get(method.removeprefix("send_"))]
            self.calls.append((method, ids))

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
        ]

        asyncio.run(asyncio.to_thread(TelegramMessenger(bot).send_media, CHAT, media))

        self.assertEqual(
            bot.calls,
            [("send_media_group", ["p1", "v1"]), ("send_document", ["f1"]), ("send_video_note", ["r1"])],
        )
