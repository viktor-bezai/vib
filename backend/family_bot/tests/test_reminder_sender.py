from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import TestCase

from family_bot.ai.ports import ProviderUnavailable, Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.reminders import ReminderText
from family_bot.models import ChatMessage, Event, FamilyMember, Reminder
from family_bot.services import MorningBrief, ReminderSender
from family_bot.tests.fakes import FakeMessenger, FakeTextModel

CHAT = -1001
TORONTO = ZoneInfo("America/Toronto")
# Friday 16:00, one hour before the Friday 17:00 rehearsal.
NOW = datetime(2026, 12, 11, 16, 0, tzinfo=TORONTO)


class ReminderSenderTests(TestCase):
    def setUp(self) -> None:
        self.kid = FamilyMember.objects.create(telegram_username="kid", telegram_user_id=2, display_name="Саша")
        self.model = FakeTextModel(
            ReminderText(text="⏰ Саша, через час репетиция!"), TokenUsage(input_tokens=3000, output_tokens=60)
        )
        self.messenger = FakeMessenger()
        self.now = NOW
        router = ModelRouter({Task.WRITE_REMINDER: self.model}, {Task.WRITE_REMINDER: Decimal("2")}, lambda: self.now)
        brief = MorningBrief(router, CHAT, TORONTO, clock=lambda: self.now)
        self.sender = ReminderSender(router, self.messenger, CHAT, TORONTO, brief, clock=lambda: self.now)

    def _weekly_rehearsal(self) -> Event:
        event = Event.objects.create(
            chat_id=CHAT,
            title="Репетиция",
            starts_on=date(2026, 12, 4),
            starts_at=time(17, 0),
            recurrence="FREQ=WEEKLY;BYDAY=FR",
            remind_before=[60],
        )
        event.people.add(self.kid)
        Reminder.objects.book_for_event(event, NOW - timedelta(days=1), TORONTO)
        return event

    def test_a_due_reminder_is_sent_once_with_a_tag_and_kept_in_the_chat(self) -> None:
        self._weekly_rehearsal()

        self.sender.send_due()
        self.now += timedelta(seconds=30)
        self.sender.send_due()

        self.assertEqual(self.messenger.sent, [(CHAT, "⏰ Саша, через час репетиция! @kid", None)])
        self.assertTrue(ChatMessage.objects.filter(from_bot=True, text__startswith="⏰ Саша").exists())

    def test_a_repeating_plan_books_its_next_reminder_after_sending(self) -> None:
        self._weekly_rehearsal()

        self.sender.send_due()

        pending = Reminder.objects.get(status=Reminder.Status.PENDING)
        self.assertEqual(pending.due_at, datetime(2026, 12, 18, 16, 0, tzinfo=TORONTO))

    def test_a_reminder_left_sending_by_a_crash_is_failed_and_never_resent(self) -> None:
        self._weekly_rehearsal()
        Reminder.objects.filter(due_at=NOW).update(status=Reminder.Status.SENDING)

        self.now = NOW + timedelta(hours=1)
        self.sender.send_due()

        self.assertEqual(self.messenger.sent, [])
        self.assertEqual(Reminder.objects.get(due_at=NOW).status, Reminder.Status.FAILED)

    def test_a_reminder_missed_by_a_long_outage_is_skipped_not_sent_late(self) -> None:
        reminder = Reminder.objects.create(
            kind=Reminder.Kind.CUSTOM, chat_id=CHAT, text="Забрать посылку", due_at=NOW - timedelta(hours=2)
        )

        self.sender.send_due()

        self.assertEqual(self.messenger.sent, [])
        self.assertEqual(self.model.calls, 0)
        reminder.refresh_from_db()
        self.assertEqual(reminder.status, Reminder.Status.SKIPPED)

    def test_when_the_ai_fails_the_saved_text_still_goes_out(self) -> None:
        reminder = Reminder.objects.create(kind=Reminder.Kind.CUSTOM, chat_id=CHAT, text="Забрать посылку", due_at=NOW)
        reminder.people.add(self.kid)
        self.model.fail_with = ProviderUnavailable("overloaded")

        self.sender.send_due()

        self.assertEqual(self.messenger.sent, [(CHAT, "⏰ Забрать посылку @kid", None)])

    def test_a_retry_after_telegram_refused_reuses_the_words_without_a_second_ai_call(self) -> None:
        self._weekly_rehearsal()
        self.messenger.refuse_sends = 1

        self.sender.send_due()
        self.now += timedelta(seconds=30)
        self.sender.send_due()

        self.assertEqual(self.model.calls, 1)
        self.assertEqual(self.messenger.sent, [(CHAT, "⏰ Саша, через час репетиция! @kid", None)])
