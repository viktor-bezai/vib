from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import TestCase

from family_bot.ai.ports import Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.jokes import JokeAnswer, JokePolicy
from family_bot.models import ChatMessage, FamilyMember, Joke
from family_bot.services import JokeTeller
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

    def _burst(self, *authors: FamilyMember) -> list[ChatMessage]:
        return [
            ChatMessage.objects.create(
                chat_id=CHAT,
                message_id=number,
                author=author,
                author_telegram_id=author.telegram_user_id,
                text="...",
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
