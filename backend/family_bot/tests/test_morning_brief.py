from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase, TestCase

from family_bot.ai.ports import ProviderUnavailable, Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.brief import BriefText
from family_bot.domain.media import MediaKind, memory_days
from family_bot.messaging.ports import OutgoingMedia
from family_bot.models import Event, MediaItem, Memory, Reminder
from family_bot.services import Album, MorningBrief, ReminderSender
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

    def test_a_reminder_asked_for_today_is_in_todays_plans(self) -> None:
        # Prod, 2026-12-20: "съездить в церковь" was a custom reminder, and the brief said the day was empty.
        Event.objects.create(chat_id=CHAT, title="Репетиция", starts_on=date(2026, 12, 11), starts_at=time(17, 0))
        Reminder.objects.create(
            chat_id=CHAT, kind=Reminder.Kind.CUSTOM, text="Съездить в церковь", due_at=NOW.replace(hour=10)
        )
        Reminder.objects.create(
            chat_id=CHAT, kind=Reminder.Kind.CUSTOM, text="Купить ёлку", due_at=NOW + timedelta(days=1)
        )
        self.model.fail_with = ProviderUnavailable("down")

        self._tick()
        self.now = NOW.replace(hour=8)
        self._tick()

        self.assertEqual(
            self.messenger.sent, [(CHAT, "☀️ Сегодня:\n- 10:00 Съездить в церковь\n- 17:00 Репетиция", None)]
        )


def _kept(message_id: int, sent_at: datetime) -> MediaItem:
    return MediaItem.objects.create(
        chat_id=CHAT,
        message_id=message_id,
        kind=MediaKind.PHOTO,
        sent_at=sent_at,
        telegram_file_id=f"file_{message_id}",
        media_type="image/jpeg",
        caption="Лиза на выпускном",
    )


class PhotoFromThisDayTests(TestCase):
    """Now and then the brief brings a kept photo from this day half a year or years ago, as a copy after it."""

    def setUp(self) -> None:
        self.model = FakeTextModel(BriefText(text="☀️ Сегодня −3°."), TokenUsage(3000, 200))
        self.messenger = FakeMessenger()
        router = ModelRouter({Task.WRITE_BRIEF: self.model}, {Task.WRITE_BRIEF: Decimal("3")}, lambda: NOW)
        album = Album(self.messenger, CHAT, TORONTO)
        self.brief = MorningBrief(router, CHAT, TORONTO, album=album, clock=lambda: NOW)
        self.sender = ReminderSender(router, self.messenger, CHAT, TORONTO, self.brief, clock=lambda: NOW)
        Memory.objects.create(kind=Memory.Kind.BRIEF_ITEM, text="Погода")
        Reminder.objects.create(chat_id=CHAT, kind=Reminder.Kind.BRIEF, due_at=NOW)
        # 22:30 in Toronto is already the next day in UTC; it is still a photo of December 11.
        self.year_ago = _kept(1, datetime(2025, 12, 11, 22, 30, tzinfo=TORONTO))
        self.day_after = _kept(2, datetime(2025, 12, 12, 9, 0, tzinfo=TORONTO))

    def _brief_picks(self, photo_id: int) -> None:
        self.model.answer = BriefText(
            text="☀️ Сегодня −3°.", memory_photo=photo_id, memory_caption="Год назад: выпускной"
        )
        self.sender.send_due()

    def test_the_photo_it_picks_comes_right_after_the_brief_with_its_line(self) -> None:
        self._brief_picks(self.year_ago.pk)

        # Only that section: a family member's or a memory's id can be the same number.
        photos = self.model.requests[0].user.split("## Kept photos from this day")[1]
        self.assertIn(f"- 1 year ago, id {self.year_ago.pk}:", photos)
        self.assertNotIn(f"id {self.day_after.pk}:", photos)
        self.assertEqual(self.messenger.sent, [(CHAT, "☀️ Сегодня −3°.", None)])
        shared = OutgoingMedia("file_1", MediaKind.PHOTO, caption="Год назад: выпускной")
        self.assertEqual(self.messenger.media, [(CHAT, [shared], 1)])

    def test_a_photo_not_from_this_day_is_never_shared(self) -> None:
        self._brief_picks(self.day_after.pk)

        self.assertEqual(len(self.messenger.sent), 1)
        self.assertEqual(self.messenger.media, [])


class MemoryDaysTests(SimpleTestCase):
    def test_half_a_year_and_whole_years_back_to_the_first_kept_photo_on_days_the_month_has(self) -> None:
        days = memory_days(date(2028, 2, 29), since=date(2026, 1, 1))

        self.assertEqual(
            days,
            {
                date(2027, 8, 29): "half a year ago",
                date(2027, 2, 28): "1 year ago",
                date(2026, 2, 28): "2 years ago",
            },
        )
