import mimetypes
from calendar import monthrange
from datetime import date, datetime
from enum import StrEnum
from zoneinfo import ZoneInfo


class MediaKind(StrEnum):
    """A photo, video or PDF the family keeps for good (docs/PLAN.md 1.6)."""

    PHOTO = "photo"
    # An image sent "as a file": the full original. Telegram sends it back only as a file, never as a photo.
    IMAGE_FILE = "image_file"
    VIDEO = "video"
    ROUND_VIDEO = "round_video"
    # A school letter, a ticket, an insurance policy: kept so it can be found and sent again, never a memory.
    PDF = "pdf"

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    MediaKind.PHOTO: "Photo",
    MediaKind.IMAGE_FILE: "Image file",
    MediaKind.VIDEO: "Video",
    MediaKind.ROUND_VIDEO: "Round video",
    MediaKind.PDF: "PDF",
}

# What may come back as a memory or with a joke: a round video has no caption to go with it, and a PDF is no memory.
MEMORY_KINDS = frozenset({MediaKind.PHOTO, MediaKind.IMAGE_FILE, MediaKind.VIDEO})


def storage_key(message_id: int, sent_at: datetime, media_type: str, zone: ZoneInfo) -> str:
    """Where a kept file's copy lives in the bucket: year and month folders, and a name that starts with the family's
    local time, so files sort by time and a downloaded one still says when it was sent. The message id makes it
    unique: one message holds one file."""
    local = sent_at.astimezone(zone)
    extension = mimetypes.guess_extension(media_type) or ""
    return f"{local:%Y/%m/%Y-%m-%d_%H-%M}_{message_id}{extension}"


# Half a year is a memory already, and brings the first ones a year sooner (Viktor, 2026-12-17).
_HALF_YEAR_MONTHS = 6


def memory_days(today: date, since: date) -> dict[date, str]:
    """The days whose photos are memories today, from `since` (the first kept one) on, each with how long ago."""
    days = {_months_back(today, _HALF_YEAR_MONTHS): "half a year ago"}
    years = 1
    while (day := _months_back(today, 12 * years)) >= since:
        days[day] = "1 year ago" if years == 1 else f"{years} years ago"
        years += 1
    return {day: ago for day, ago in days.items() if day >= since}


def _months_back(today: date, months: int) -> date:
    # A day the month lacks (August 31 back to February) becomes its last day.
    year, month = divmod(today.year * 12 + today.month - 1 - months, 12)
    return date(year, month + 1, min(today.day, monthrange(year, month + 1)[1]))
