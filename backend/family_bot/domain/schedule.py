"""Time rules for events: local times, repeats and when their reminders are due."""

from collections.abc import Iterator, Sequence
from datetime import date, datetime, time, timedelta
from itertools import islice
from zoneinfo import ZoneInfo

from dateutil.rrule import rrulestr

# Guardrails on what the AI may book for one event; the family chooses the times inside them.
MAX_EVENT_REMINDERS = 3
MAX_REMIND_BEFORE = timedelta(days=7)
# A plan with no time starts at 00:00, so a reminder on its own day ("утром в день события") is a negative
# offset: that many minutes after 00:00, up to the end of the day.
MAX_SAME_DAY_AFTER = timedelta(hours=23, minutes=59)
_MINUTE = timedelta(minutes=1)


def allowed_remind_before(has_time: bool) -> range:
    """The remind_before offsets, in minutes, an event may have."""
    lowest = 0 if has_time else -(MAX_SAME_DAY_AFTER // _MINUTE)
    return range(lowest, MAX_REMIND_BEFORE // _MINUTE + 1)


# Enough starts to find the next due time of any offset up to MAX_REMIND_BEFORE, even for a daily plan.
_STARTS_TO_SCAN = 16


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


def event_reminder_dues(
    first_day: date, at: time | None, recurrence: str, before: Sequence[timedelta], now: datetime, zone: ZoneInfo
) -> list[datetime]:
    """The next due time of each reminder offset, counted back from a start (00:00 for a plan with no time).

    An offset whose time has passed for every coming start is left out, so a plan that is over books nothing.
    """
    today = now.astimezone(zone).date()
    days = islice(occurrences(first_day, recurrence, today), _STARTS_TO_SCAN)
    starts = [local_moment(day, at or time(), zone) for day in days]
    dues = []
    for offset in dict.fromkeys(before):
        due = next((start - offset for start in starts if start - offset > now), None)
        if due is not None:
            dues.append(due)
    return sorted(dues)


def next_start(first_day: date, at: time | None, recurrence: str, after: datetime, zone: ZoneInfo) -> datetime | None:
    """The first start of the event at or after `after` (00:00 for a plan with no time), or None if it is over."""
    for day in islice(occurrences(first_day, recurrence, after.astimezone(zone).date()), 2):
        start = local_moment(day, at or time(), zone)
        if start >= after:
            return start
    return None
