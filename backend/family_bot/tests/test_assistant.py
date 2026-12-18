from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import TestCase

from family_bot.ai.ports import BudgetExceeded, ProviderUnavailable, Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.answers import AnswerReply
from family_bot.models import ChatMessage, Event, FamilyMember
from family_bot.services import Assistant, BurstAnalyzer, ConfirmationWriter
from family_bot.services.assistant import FAILED_REPLY, NO_BUDGET_REPLY
from family_bot.tests.fakes import FakeMessenger, FakeTextModel

CHAT = -1001
TORONTO = ZoneInfo("America/Toronto")
NOW = datetime(2026, 12, 10, 20, 0, tzinfo=TORONTO)


class AssistantTests(TestCase):
    def setUp(self) -> None:
        self.kid = FamilyMember.objects.create(telegram_username="kid", telegram_user_id=2, display_name="Саша")
        self.question = ChatMessage.objects.create(
            chat_id=CHAT, message_id=7, author=self.kid, author_telegram_id=2, text="@bot когда репетиция?", sent_at=NOW
        )
        self.model = FakeTextModel(
            AnswerReply(reply="В пятницу в 17:00."), TokenUsage(input_tokens=3000, output_tokens=80)
        )
        self.messenger = FakeMessenger()
        router = ModelRouter({Task.ANSWER_QUESTION: self.model}, {Task.ANSWER_QUESTION: Decimal("2")}, lambda: NOW)
        self.assistant = Assistant(router, self.messenger, CHAT, TORONTO, clock=lambda: NOW)

    def test_a_question_gets_an_answer_as_a_reply(self) -> None:
        self.assistant.answer(self.question)

        self.assertEqual(self.messenger.sent, [(CHAT, "В пятницу в 17:00.", 7)])

    def test_a_repeating_plan_from_months_ago_is_still_known_and_a_past_one_is_not(self) -> None:
        Event.objects.create(chat_id=CHAT, title="Бассейн", starts_on=date(2026, 9, 1), recurrence="FREQ=WEEKLY")
        Event.objects.create(chat_id=CHAT, title="Ярмарка", starts_on=date(2026, 12, 1))

        self.assistant.answer(self.question)

        prompt = self.model.requests[0].user
        self.assertIn("Бассейн", prompt)
        self.assertNotIn("Ярмарка", prompt)

    def test_the_answer_knows_what_the_wired_features_can_do_and_never_promises_reminders(self) -> None:
        router = ModelRouter({Task.ANSWER_QUESTION: self.model}, {Task.ANSWER_QUESTION: Decimal("2")}, lambda: NOW)
        analyzer = BurstAnalyzer(router, self.messenger, CHAT, TORONTO, ConfirmationWriter(router, CHAT, TORONTO))
        assistant = Assistant(router, self.messenger, CHAT, TORONTO, features=(analyzer,), clock=lambda: NOW)

        assistant.answer(self.question)

        can_do = self.model.requests[0].context.split("\n\n")[0]
        self.assertIn("What you can do", can_do)
        self.assertIn("remember plans from the chat", can_do)
        # Reminders are saved, but until something sends them the bot must not offer them.
        self.assertNotIn("remind", can_do.lower())

    def test_something_to_save_gets_no_answer_here(self) -> None:
        self.model.answer = AnswerReply(reply=None)

        self.assistant.answer(self.question)

        self.assertEqual(self.messenger.sent, [])

    def test_a_follow_up_sees_what_the_bot_answered_before(self) -> None:
        self.assistant.answer(self.question)
        follow_up = ChatMessage.objects.create(
            chat_id=CHAT, message_id=9, author=self.kid, author_telegram_id=2, text="@bot а во сколько?", sent_at=NOW
        )

        self.assistant.answer(follow_up)

        self.assertIn("В пятницу в 17:00.", self.model.requests[1].user)

    def test_only_a_sent_answer_marks_the_question_answered(self) -> None:
        self.model.fail_with = BudgetExceeded("answers spent $3 of $3")
        self.assistant.answer(self.question)
        self.question.refresh_from_db()
        self.assertIsNone(self.question.answered_at)

        self.model.fail_with = None
        self.assistant.answer(self.question)
        self.question.refresh_from_db()
        self.assertIsNotNone(self.question.answered_at)
        # Kept as the answer to this question, so the save confirmation later does not repeat it.
        self.assertEqual(ChatMessage.objects.bot_answer_to(CHAT, 7).text, "В пятницу в 17:00.")

    def test_a_reply_shows_the_ai_what_it_replies_to(self) -> None:
        self.assistant.answer(self.question, replying_to="Репетиция в пятницу в 17:00")

        self.assertIn("Репетиция в пятницу в 17:00", self.model.requests[0].user)

    def test_out_of_budget_says_so_instead_of_staying_silent(self) -> None:
        self.model.fail_with = BudgetExceeded("answers spent $2 of $2")

        self.assistant.answer(self.question)

        self.assertEqual(self.messenger.sent, [(CHAT, NO_BUDGET_REPLY, 7)])

    def test_an_outage_is_reported_once_not_on_every_question(self) -> None:
        self.model.fail_with = ProviderUnavailable("overloaded")

        self.assistant.answer(self.question)
        self.assistant.answer(self.question)

        self.assertEqual(self.messenger.sent, [(CHAT, FAILED_REPLY, 7)])
