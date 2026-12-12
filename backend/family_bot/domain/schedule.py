"""Time rules for events: local times, repeats and when the 1-hour reminder is due."""

from collections.abc import Iterator
from datetime import date, datetime, time, timedelta
from itertools import islice
from zoneinfo import ZoneInfo

from dateutil.rrule import rrulestr

EVENT_SOON_LEAD = timedelta(hours=1)


def local_moment(day: date, at: time, zone: ZoneInfo) -> datetime:
    """A family-local day and time as an aware datetime."""
    return datetime.combine(day, at, tzinfo=zone)


def is_valid_recurrence(recurrence: str) -> bool:
    try:
        rrulestr(recurrence, dtstart=datetime(2000, 1, 1))
    except ValueError:
        return False
    return True


def occurrences(first_day: date, recurrence: str, start: date) -> Iterator[date]:
    """The days an event happens, from `start` on. An empty recurrence means it happens once."""
    if not recurrence:
        if first_day >= start:
            yield first_day
        return
    rule = rrulestr(recurrence, dtstart=datetime.combine(first_day, time()))
    for moment in rule.xafter(datetime.combine(start, time()), inc=True):
        yield moment.date()


def event_soon_due(first_day: date, at: time, recurrence: str, now: datetime, zone: ZoneInfo) -> datetime | None:
    """When the 1-hour reminder for the next start is due, or None if the event will not happen again."""
    today = now.astimezone(zone).date()
    # Only today's start can be too close; the one after it never is.
    for day in islice(occurrences(first_day, recurrence, today), 2):
        due = local_moment(day, at, zone) - EVENT_SOON_LEAD
        if due > now:
            return due
    return None
