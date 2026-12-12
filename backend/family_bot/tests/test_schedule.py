from datetime import date, datetime, time, timedelta
from itertools import islice
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase

from family_bot.domain.schedule import event_reminder_dues, occurrences, yearly_recurrence

TORONTO = ZoneInfo("America/Toronto")


class EventReminderDuesTests(SimpleTestCase):
    def test_each_offset_gets_its_own_next_time_on_a_weekly_plan(self) -> None:
        # Fridays at 17:00; it is Friday 16:30: today's "the evening before" and "1 hour before" have passed.
        now = datetime(2026, 12, 11, 16, 30, tzinfo=TORONTO)
        offsets = [timedelta(minutes=10), timedelta(hours=1), timedelta(hours=22)]

        dues = event_reminder_dues(date(2026, 12, 4), time(17, 0), "FREQ=WEEKLY;BYDAY=FR", offsets, now, TORONTO)

        self.assertEqual(
            dues,
            [
                datetime(2026, 12, 11, 16, 50, tzinfo=TORONTO),
                datetime(2026, 12, 17, 19, 0, tzinfo=TORONTO),
                datetime(2026, 12, 18, 16, 0, tzinfo=TORONTO),
            ],
        )


class YearlyRecurrenceTests(SimpleTestCase):
    def test_a_leap_day_birthday_comes_every_year(self) -> None:
        birthday = date(2028, 2, 29)

        days = list(islice(occurrences(birthday, yearly_recurrence(birthday), date(2028, 3, 1)), 2))

        self.assertEqual(days, [date(2029, 2, 28), date(2030, 2, 28)])
