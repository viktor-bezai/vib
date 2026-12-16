from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

PDF_MEDIA_TYPE = "application/pdf"
CALENDAR_MEDIA_TYPE = "text/calendar"
# Telegram photos always arrive as JPEG; other files are read only in these types.
_PICTURE_MEDIA_TYPES = frozenset({"image/jpeg", "image/png", "image/gif", "image/webp"})
READABLE_MEDIA_TYPES = _PICTURE_MEDIA_TYPES | {PDF_MEDIA_TYPE, CALENDAR_MEDIA_TYPE}
# Voice messages are mostly OGG Opus (MP3 or M4A are allowed), round video messages MP4: all are listened to.
VIDEO_NOTE_MEDIA_TYPE = "video/mp4"
RECORDING_MEDIA_TYPES = frozenset({"audio/ogg", "audio/mpeg", "audio/mp4", VIDEO_NOTE_MEDIA_TYPE})


class FileKind(StrEnum):
    """What the bot can read in a file. Each kind has its own limits (services/file_reader.py)."""

    PICTURE = "picture"
    PDF = "pdf"
    VOICE = "voice"
    CALENDAR = "calendar"

    @property
    def label(self) -> str:
        return _KIND_LABELS[self]


_KIND_LABELS = {
    FileKind.PICTURE: "Picture",
    FileKind.PDF: "PDF",
    FileKind.VOICE: "Voice message",
    FileKind.CALENDAR: "Calendar invite",
}


@dataclass(frozen=True)
class IncomingFile:
    """A file in a message the bot can read: a photo, an image sent as a file, a PDF, a calendar invite, or a voice
    or round video message. A recording has its length, which decides whether it is heard and what it costs.
    """

    file_id: str
    media_type: str
    size_bytes: int | None
    duration_seconds: int | None = None

    @property
    def kind(self) -> FileKind:
        if self.media_type == PDF_MEDIA_TYPE:
            return FileKind.PDF
        if self.media_type == CALENDAR_MEDIA_TYPE:
            return FileKind.CALENDAR
        return FileKind.VOICE if self.media_type in RECORDING_MEDIA_TYPES else FileKind.PICTURE


class FileReading(BaseModel):
    """What the model read in a file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str = Field(
        description="Everything useful in the file as plain text: all its text, dates, times, names, places "
        "and amounts, every row of a table; for a photo without text, what it shows in one or two sentences."
    )
