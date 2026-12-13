from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import TestCase

from family_bot.ai.ports import ProviderUnavailable, Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.brief import BriefText
from family_bot.models import Event, Memory, Reminder
from family_bot.services import MorningBrief, ReminderSender
from family_bot.tests.fakes import FakeMessenger, FakeTextModel

CHAT = -1001
TORONTO = ZoneInfo("America/Toronto")
# Friday 06:00, before the default 08:00 brief.
NOW = datetime(2026, 12, 11, 6, 0, tzinfo=TORONTO)


class MorningBriefTests(TestCase):
    """The brief's time and items are data from the chat; these guard booking it once a day and never losing it."""

    def setUp(self) -> None:
        self.model = FakeTextModel(BriefText(text="☀️ Сегодня репетиция в 17:00, −3°."), TokenUsage(3000, 200))
        self.messenger = FakeMessenger()
        self.now = NOW
        router = ModelRouter({Task.WRITE_BRIEF: self.model}, {Task.WRITE_BRIEF: Decimal("3")}, lambda: self.now)
        self.brief = MorningBrief(router, CHAT, TORONTO, clock=lambda: self.now)
        self.sender = ReminderSender(router, self.messenger, CHAT, TORONTO, self.brief, clock=lambda: self.now)
        Memory.objects.create(kind=Memory.Kind.BRIEF_ITEM, text="Погода: температура и что надеть")

    def _tick(self) -> None:
        """What the bot does every 30 seconds."""
        self.brief.book()
        self.sender.send_due()

    def _pending(self) -> list[datetime]:
        briefs = Reminder.objects.filter(kind=Reminder.Kind.BRIEF, status=Reminder.Status.PENDING)
        return [due.astimezone(TORONTO) for due in briefs.values_list("due_at", flat=True)]

    def test_the_brief_comes_once_a_day_at_its_time(self) -> None:
        self._tick()
        self.assertEqual(self._pending(), [datetime(2026, 12, 11, 8, 0, tzinfo=TORONTO)])

        self.now = NOW.replace(hour=8)
        self._tick()
        self.now += timedelta(seconds=30)
        self._tick()

        self.assertEqual(self.messenger.sent, [(CHAT, "☀️ Сегодня репетиция в 17:00, −3°.", None)])
        self.assertEqual(self._pending(), [datetime(2026, 12, 12, 8, 0, tzinfo=TORONTO)])

    def test_a_new_time_moves_the_next_brief_but_never_sends_a_second_one_that_day(self) -> None:
        self._tick()
        Memory.objects.create(kind=Memory.Kind.BRIEF_TIME, text="07:30")
        self._tick()
        self.assertEqual(self._pending(), [datetime(2026, 12, 11, 7, 30, tzinfo=TORONTO)])

        self.now = NOW.replace(hour=7, minute=30)
        self._tick()
        Memory.objects.filter(kind=Memory.Kind.BRIEF_TIME).update(text="09:00")
        self._tick()

        self.assertEqual(len(self.messenger.sent), 1)
        self.assertEqual(self._pending(), [datetime(2026, 12, 12, 9, 0, tzinfo=TORONTO)])

    def test_a_time_changed_back_books_the_same_brief_again(self) -> None:
        self._tick()
        Memory.objects.create(kind=Memory.Kind.BRIEF_TIME, text="09:00")
        self._tick()
        Memory.objects.filter(kind=Memory.Kind.BRIEF_TIME).delete()
        self._tick()

        self.assertEqual(self._pending(), [datetime(2026, 12, 11, 8, 0, tzinfo=TORONTO)])

    def test_a_time_already_past_today_starts_tomorrow(self) -> None:
        self.now = NOW.replace(hour=7, minute=45)
        self._tick()
        Memory.objects.create(kind=Memory.Kind.BRIEF_TIME, text="07:30")
        self._tick()

        self.assertEqual(self._pending(), [datetime(2026, 12, 12, 7, 30, tzinfo=TORONTO)])

    def test_a_brief_with_no_items_is_not_sent(self) -> None:
        self._tick()
        Memory.objects.filter(kind=Memory.Kind.BRIEF_ITEM).delete()

        self.now = NOW.replace(hour=8)
        self._tick()

        self.assertEqual(self.messenger.sent, [])
        self.assertEqual(self.model.calls, 0)

    def test_when_the_ai_fails_todays_plans_go_out_plain(self) -> None:
        Event.objects.create(
            chat_id=CHAT,
            title="Репетиция",
            starts_on=date(2026, 12, 4),
            starts_at=time(17, 0),
            recurrence="FREQ=WEEKLY;BYDAY=FR",
        )
        Event.objects.create(chat_id=CHAT, title="Стоматолог", starts_on=date(2026, 12, 12), starts_at=time(10, 0))
        self.model.fail_with = ProviderUnavailable("down")

        self._tick()
        self.now = NOW.replace(hour=8)
        self._tick()

        self.assertEqual(self.messenger.sent, [(CHAT, "☀️ Сегодня:\n- 17:00 Репетиция", None)])
