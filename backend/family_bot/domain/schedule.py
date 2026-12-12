"""Time rules for events: local times, repeats and when the 1-hour reminder is due."""

from collections.abc import Iterator, Sequence
from datetime import date, datetime, time, timedelta
from itertools import islice
from zoneinfo import ZoneInfo

from dateutil.rrule import rrulestr

EVENT_SOON_LEAD = timedelta(hours=1)


def local_moment(day: date, at: time, zone: ZoneInfo) -> datetime:
    """A family-local day and time as an aware datetime."""
    return datetime.combine(day, at, tzinfo=zone)


MAX_INTERVAL = 12
_WEEKDAYS = {"MO", "TU", "WE", "TH", "FR", "SA", "SU"}
_FREQUENCIES = {"day": "DAILY", "week": "WEEKLY", "month": "MONTHLY", "year": "YEARLY"}


def build_recurrence(every: str, interval: int, weekdays: Sequence[str], until: date | None) -> str:
    """An RRULE from a few plain parts. Raises ValueError for parts that make no sense together."""
    if not 1 <= interval <= MAX_INTERVAL:
        raise ValueError(f"the interval must be 1 to {MAX_INTERVAL}")
    if weekdays and every != "week":
        raise ValueError("weekdays are only for weekly plans")
    if not set(weekdays) <= _WEEKDAYS:
        raise ValueError("weekdays must be MO, TU, WE, TH, FR, SA or SU")
    parts = [f"FREQ={_FREQUENCIES[every]}"]
    if interval > 1:
        parts.append(f"INTERVAL={interval}")
    if weekdays:
        parts.append("BYDAY=" + ",".join(dict.fromkeys(weekdays)))
    if until:
        parts.append(f"UNTIL={until:%Y%m%d}T235959")
    return ";".join(parts)


def yearly_recurrence(day: date) -> str:
    """Every year on this date. A Feb 29 birthday falls on Feb 28 in other years instead of every 4 years."""
    if (day.month, day.day) == (2, 29):
        return "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=-1"
    return "FREQ=YEARLY"


def occurrences(first_day: date, recurrence: str, start: date) -> Iterator[date]:
    """The days an event happens, from `start` on. An empty recurrence means it happens once.

    Only rules from build_recurrence or yearly_recurrence come here: dateutil scans to year 9999 for a rule that never
    matches, and those parts cannot make one.
    """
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
