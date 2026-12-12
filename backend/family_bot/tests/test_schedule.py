from datetime import date, datetime, time
from itertools import islice
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase

from family_bot.domain.schedule import event_soon_due, occurrences, yearly_recurrence

TORONTO = ZoneInfo("America/Toronto")


class EventSoonDueTests(SimpleTestCase):
    def test_a_weekly_event_already_started_today_is_next_reminded_a_week_later(self) -> None:
        # Fridays at 17:00; it is Friday 16:30, past the 16:00 reminder.
        now = datetime(2026, 12, 11, 16, 30, tzinfo=TORONTO)

        due = event_soon_due(date(2026, 12, 4), time(17, 0), "FREQ=WEEKLY;BYDAY=FR", now, TORONTO)

        self.assertEqual(due, datetime(2026, 12, 18, 16, 0, tzinfo=TORONTO))


class YearlyRecurrenceTests(SimpleTestCase):
    def test_a_leap_day_birthday_comes_every_year(self) -> None:
        birthday = date(2028, 2, 29)

        days = list(islice(occurrences(birthday, yearly_recurrence(birthday), date(2028, 3, 1)), 2))

        self.assertEqual(days, [date(2029, 2, 28), date(2030, 2, 28)])
