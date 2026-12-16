"""Reads a calendar invite (an .ics file) as text, in code: its events are already structured, so no AI is paid."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from icalendar import Calendar, Event

# A school's invite may hold a long note under each event; the date and title are what matter.
_DETAILS_MAX = 300


def calendar_text(data: bytes, zone: ZoneInfo) -> str:
    """Each event on its own line, times in the family's zone. Empty when the file holds no event it can read.

    Raises ValueError when the file is not a calendar.
    """
    calendar = Calendar.from_ical(data)
    cancelled = str(calendar.get("METHOD", "")).upper() == "CANCEL"
    lines = [line for event in calendar.walk("VEVENT") if (line := _event_line(event, zone, cancelled))]
    if not lines:
        return ""
    name = calendar.calendar_name
    return "\n".join([f"Calendar invite{f' ({name})' if name else ''}:", *lines])


def _event_line(event: Event, zone: ZoneInfo, calendar_cancelled: bool) -> str:
    try:
        when = _when(event.start, event.end, zone)
    except ValueError:
        # An event with no start, or a broken one, cannot become a plan.
        return ""
    cancelled = calendar_cancelled or str(event.get("STATUS", "")).upper() == "CANCELLED"
    parts = [f"- {'CANCELLED: ' if cancelled else ''}{when}: {event.summary or 'no title'}"]
    if event.location:
        parts.append(f"at {event.location}")
    if event.rrules:
        parts.append(f"repeats {'; '.join(rule.to_ical().decode() for rule in event.rrules)}")
    if event.description:
        details = " ".join(str(event.description).split())
        parts.append(f"details: {details if len(details) <= _DETAILS_MAX else details[: _DETAILS_MAX - 1] + '…'}")
    return ", ".join(parts)


def _when(start: date | datetime, end: date | datetime, zone: ZoneInfo) -> str:
    if not isinstance(start, datetime):
        # An all-day event ends the day after its last day.
        last = end - timedelta(days=1) if end > start else start
        return f"{_day(start)} (all day)" if last == start else f"{_day(start)} to {_day(last)} (all day)"
    local_start, local_end = _local(start, zone), _local(end, zone)
    if local_end <= local_start:
        return f"{_day(local_start)} {local_start:%H:%M}"
    if local_end.date() == local_start.date():
        return f"{_day(local_start)} {local_start:%H:%M}-{local_end:%H:%M}"
    return f"{_day(local_start)} {local_start:%H:%M} to {_day(local_end)} {local_end:%H:%M}"


def _local(moment: datetime, zone: ZoneInfo) -> datetime:
    # A time with no zone ("floating") means local time wherever the reader is: here, the family's.
    return moment.replace(tzinfo=zone) if moment.tzinfo is None else moment.astimezone(zone)


def _day(day: date) -> str:
    return f"{day:%Y-%m-%d %a}"
