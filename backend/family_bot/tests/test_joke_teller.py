from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import TestCase

from family_bot.ai.ports import Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.jokes import JokeAnswer, JokePolicy
from family_bot.domain.media import MediaKind
from family_bot.messaging.ports import OutgoingMedia
from family_bot.models import ChatMessage, FamilyMember, Joke, MediaItem
from family_bot.services import Album, JokeTeller
from family_bot.tests.fakes import FakeMessenger, FakeTextModel

CHAT = -1001
TORONTO = ZoneInfo("America/Toronto")
NOW = datetime(2026, 12, 10, 20, 0, tzinfo=TORONTO)
POLICY = JokePolicy(max_per_day=1, min_gap_hours=6, min_messages=3, min_authors=2)


class JokeTellerTests(TestCase):
    def setUp(self) -> None:
        self.mom = FamilyMember.objects.create(telegram_username="mom", telegram_user_id=1, display_name="Аня")
        self.kid = FamilyMember.objects.create(telegram_username="kid", telegram_user_id=2, display_name="Саша")
        self.model = FakeTextModel(
            JokeAnswer(joke="Сенсация: план сработал.", reply_to=3), TokenUsage(input_tokens=5000, output_tokens=900)
        )
        self.messenger = FakeMessenger()
        router = ModelRouter({Task.JOKE: self.model}, {Task.JOKE: Decimal("7")}, clock=lambda: NOW)
        self.teller = JokeTeller(router, self.messenger, CHAT, TORONTO, POLICY, clock=lambda: NOW)

    def _burst(self, *authors: FamilyMember, text: str = "...") -> list[ChatMessage]:
        return [
            ChatMessage.objects.create(
                chat_id=CHAT,
                message_id=number,
                author=author,
                author_telegram_id=author.telegram_user_id,
                text=text,
                sent_at=NOW - timedelta(minutes=5 - number),
            )
            for number, author in enumerate(authors, start=1)
        ]

    def test_a_joke_goes_out_as_a_reply_and_is_kept(self) -> None:
        joke = self.teller.consider(self._burst(self.mom, self.kid, self.mom))

        self.assertEqual(self.messenger.sent, [(CHAT, "Сенсация: план сработал.", 3)])
        self.assertEqual(Joke.objects.get(), joke)

    def test_a_short_exchange_costs_no_ai_call(self) -> None:
        self.teller.consider(self._burst(self.mom, self.mom, self.mom))

        self.assertEqual(self.model.calls, 0)

    def test_one_joke_a_day_even_after_the_gap(self) -> None:
        Joke.objects.create(
            chat_id=CHAT, text="...", reply_to_message_id=1, sent_message_id=9, sent_at=NOW - timedelta(hours=12)
        )

        self.teller.consider(self._burst(self.mom, self.kid, self.mom))

        self.assertEqual(self.model.calls, 0)
        self.assertEqual(self.messenger.sent, [])


def _kept(message_id: int, sent_at: datetime, caption: str) -> MediaItem:
    return MediaItem.objects.create(
        chat_id=CHAT,
        message_id=message_id,
        kind=MediaKind.PHOTO,
        sent_at=sent_at,
        telegram_file_id=f"file_{message_id}",
        media_type="image/jpeg",
        caption=caption,
    )


class JokeWithAnOldPhotoTests(TestCase):
    """Now and then a joke brings up an old kept photo that fits, under the same limits as any joke."""

    def setUp(self) -> None:
        self.mom = FamilyMember.objects.create(telegram_username="mom", telegram_user_id=1, display_name="Аня")
        self.kid = FamilyMember.objects.create(telegram_username="kid", telegram_user_id=2, display_name="Саша")
        self.old = _kept(100, NOW - timedelta(days=200), "Опять дача, опять шашлыки")
        self.fresh = _kept(101, NOW - timedelta(days=1), "Дача вчера")
        self.brought_up = _kept(102, NOW - timedelta(days=300), "Первые шашлыки на даче")
        Joke.objects.create(
            chat_id=CHAT,
            text="...",
            reply_to_message_id=1,
            sent_message_id=9,
            sent_at=NOW - timedelta(days=2),
            media=self.brought_up,
        )
        self.model = FakeTextModel(JokeAnswer(joke="Как в мае.", reply_to=3, photo=self.old.pk), TokenUsage(5000, 900))
        self.messenger = FakeMessenger()
        router = ModelRouter({Task.JOKE: self.model}, {Task.JOKE: Decimal("7")}, clock=lambda: NOW)
        album = Album(self.messenger, CHAT, TORONTO)
        self.teller = JokeTeller(router, self.messenger, CHAT, TORONTO, POLICY, album=album, clock=lambda: NOW)

    def _consider(self) -> Joke | None:
        return self.teller.consider(self._burst())

    def _burst(self) -> list[ChatMessage]:
        authors = (self.mom, self.kid, self.mom)
        return [
            ChatMessage.objects.create(
                chat_id=CHAT,
                message_id=number,
                author=author,
                author_telegram_id=author.telegram_user_id,
                text="в субботу на дачу, шашлыки за мной",
                sent_at=NOW - timedelta(minutes=5 - number),
            )
            for number, author in enumerate(authors, start=1)
        ]

    def test_the_photo_comes_with_the_joke_as_its_caption(self) -> None:
        joke = self._consider()

        # Only that section: a family member's id can be the same number.
        photos = self.model.requests[0].user.split("## Kept photos that may fit")[1]
        self.assertIn(f"id {self.old.pk}:", photos)
        # Still fresh in the chat, or brought up this week already.
        self.assertNotIn(f"id {self.fresh.pk}:", photos)
        self.assertNotIn(f"id {self.brought_up.pk}:", photos)
        self.assertEqual(self.messenger.media, [(CHAT, [OutgoingMedia("file_100", MediaKind.PHOTO, "Как в мае.")], 3)])
        self.assertEqual(self.messenger.sent, [])
        self.assertEqual(joke.media, self.old)

    def test_a_photo_it_was_not_shown_is_not_sent_and_the_joke_goes_alone(self) -> None:
        self.model.answer = JokeAnswer(joke="Как в мае.", reply_to=3, photo=self.fresh.pk)

        self._consider()

        self.assertEqual(self.messenger.media, [])
        self.assertEqual(self.messenger.sent, [(CHAT, "Как в мае.", 3)])
