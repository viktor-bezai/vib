"""The morning brief: when it is due and what the model writes."""

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

from family_bot.domain.schedule import local_moment

# Only a start: the family changes it in the chat ("присылай сводку в 7:30"), saved as a brief_time memory.
DEFAULT_BRIEF_TIME = time(8, 0)


def parse_brief_time(text: str) -> time:
    """A brief time as the AI writes it, "7:30" or "07:30". Raises ValueError for anything else."""
    hours, minutes = text.strip().split(":")
    if not (hours.isascii() and hours.isdigit() and minutes.isascii() and minutes.isdigit() and len(minutes) == 2):
        raise ValueError(f"not HH:MM: {text!r}")
    return time(int(hours), int(minutes))


def brief_send_at(saved_times: Iterable[str]) -> time:
    """The brief's time from the saved brief_time texts (the handler keeps at most one), or the default.

    A bad text (typed in the admin) is skipped: it must never stop the reminder tick that books the brief.
    """
    for text in saved_times:
        try:
            return parse_brief_time(text)
        except ValueError:
            continue
    return DEFAULT_BRIEF_TIME


class BriefText(BaseModel):
    """The words of one morning brief, as the model writes them."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str = Field(description="The brief, in Russian, ready to send.")
    memory_photo: int | None = Field(
        default=None,
        description='Id of one photo from "Kept photos from this day" to share right after the brief, or null. '
        "Null on most days: only one worth smiling at, and never when the family asked for no such photos.",
    )
    memory_caption: str | None = Field(
        default=None,
        description='With a photo: one short line in Russian under it, how long ago and what it was ("Год назад: '
        '..."); a light joke is fine. Null with no photo.',
    )


def next_brief_at(send_at: time, now: datetime, zone: ZoneInfo, last_sent_on: date | None) -> datetime:
    """The next time the brief is due: today if its time is still ahead and none went out today, else tomorrow.

    The check on `last_sent_on` keeps a later time set after today's brief ("теперь в 9:00") from sending a second.
    """
    today = now.astimezone(zone).date()
    due = local_moment(today, send_at, zone)
    if due <= now or last_sent_on == today:
        due = local_moment(today + timedelta(days=1), send_at, zone)
    return due
